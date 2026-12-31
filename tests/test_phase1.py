"""All writes, including deliberately corrupted records, stay in a rollback-only schema."""
import random
from collections import namedtuple
from datetime import date
from decimal import Decimal
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from scripts import phase1, phase1_fixture as source


Payment = namedtuple("Payment", phase1.COLUMNS["payments"])
Claim = namedtuple("Claim", phase1.COLUMNS["claims"])
PAYMENTS = {p.payment_id: p for p in map(Payment._make, source.PAYMENTS)}
CLAIMS = {c.claim_id: c for c in map(Claim._make, source.CLAIMS)}


@pytest.fixture
def db():
    with phase1.connect() as conn, conn.transaction(force_rollback=True):
        schema = sql.Identifier("phase1_test_" + uuid4().hex)
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        conn.execute(sql.SQL("SET LOCAL search_path TO {}").format(schema))
        yield conn


def test_ingest_and_replay(db):
    phase1.load(db)
    before = phase1.verify(db)
    rows, _, _ = before
    assert rows == [
        ("C01", "Approved", "Approved", 2, 6500, 1000, "Underpayment"),
        ("C02", "Approved", "Approved", 1, 900, 0, "Balanced"),
        ("C03", "Denied", "Denied", 0, 0, None, "Denial review"),
        ("C04", "Pending", "Pending", 0, 0, None, "Pending"),
        ("C05", "Approved", "Approved", 2, 450, 0, "Balanced"),
    ]
    assert db.execute("SELECT * FROM payment_quarantine").fetchall() == [
        ("P06", "march-2026-acceptance", "C99", date(2026, 3, 20), Decimal("75"), "Unknown claim ID")
    ]
    assert db.execute("SELECT claim_id, reason, review_deadline, review_status FROM denials").fetchall() == [
        ("C03", "Missing authorization", date(2026, 4, 3), "Open")
    ]
    assert db.execute("SELECT payment_id, claim_id, amount FROM payments ORDER BY payment_id").fetchall() == [
        ("P01", "C01", 4000), ("P02", "C01", 2500), ("P03", "C02", 900),
        ("P04", "C05", 500), ("P05", "C05", -50),
    ]
    assert db.execute("SELECT allowed, estimated_allowed, patient_responsibility FROM claims "
                      "WHERE claim_id IN ('C03','C04') ORDER BY claim_id").fetchall() == [
        (None, 600, 0), (None, None, None)
    ]
    phase1.load(db)
    assert phase1.verify(db) == before
    assert db.execute("SELECT count(*) FROM denials").fetchone() == (1,)


def test_offsetting_discrepancies(db):
    phase1.load(db)
    db.execute("UPDATE payments SET amount = amount + 0.01 WHERE payment_id = 'P01'")
    db.execute("UPDATE payments SET amount = amount - 0.01 WHERE payment_id = 'P03'")
    assert db.execute("SELECT sum(amount) FROM payments").fetchone() == (7850,)
    with pytest.raises(ValueError, match="Claim reconciliation mismatch"):
        phase1.verify(db)


def test_rejected_total_discrepancy(db):
    phase1.load(db)
    db.execute("UPDATE payment_quarantine SET amount = amount + 0.01")
    with pytest.raises(ValueError, match="Batch reconciliation mismatch"):
        phase1.verify(db)


@pytest.mark.parametrize("payment_id", ["P01", "P06"], ids=["accepted", "quarantined"])
def test_conflict_rolls_back_prior_insert(db, payment_id):
    phase1.load(db)
    row = PAYMENTS[payment_id]
    with pytest.raises(ValueError, match="Conflicting duplicate"):
        phase1.load(db, payments=[PAYMENTS["P01"]._replace(payment_id="NEW"),
                                  row._replace(amount=Decimal("42"))])
    assert db.execute("SELECT count(*) FROM payments WHERE payment_id='NEW'").fetchone() == (0,)
    phase1.verify(db)


def test_conflict_cannot_move_quarantine_id_to_cash(db):
    phase1.load(db)
    with pytest.raises(ValueError, match="disposition changed"):
        phase1.load(db, payments=[PAYMENTS["P01"]._replace(payment_id="P06")])
    phase1.verify(db)


@pytest.mark.parametrize("amount", [Decimal("0.001"), Decimal("NaN"), 1.25])
def test_invalid_precision_aborts_batch(db, amount):
    phase1.load(db, claims=[], denials=[], payments=[])
    with pytest.raises(ValueError, match="Invalid USD precision"):
        phase1.load(db, payments=[PAYMENTS["P01"], PAYMENTS["P01"]._replace(payment_id="X", amount=amount)])
    assert db.execute("SELECT count(*) FROM claims").fetchone() == (0,)
    assert db.execute("SELECT count(*) FROM payments").fetchone() == (0,)


@pytest.mark.parametrize(("statement", "error"), [
    ("UPDATE payments SET claim_id='C99'", psycopg.errors.ForeignKeyViolation),
    ("UPDATE denials SET claim_id='C99'", psycopg.errors.ForeignKeyViolation),
    ("UPDATE payments SET amount=0", psycopg.errors.CheckViolation),
    ("UPDATE claims SET allowed=-1", psycopg.errors.CheckViolation),
    ("UPDATE claims SET first_decision='Unknown'", psycopg.errors.CheckViolation),
    ("INSERT INTO payments SELECT * FROM payments", psycopg.errors.UniqueViolation),
])
def test_database_constraints(db, statement, error):
    phase1.load(db)
    with pytest.raises(error), db.transaction():
        db.execute(statement)
    phase1.verify(db)


def test_denominator_and_current_status_are_independent(db):
    phase1.load(db)
    db.execute("UPDATE claims SET current_status='Approved' WHERE claim_id='C03'")
    assert phase1.snapshot(db)[1] == (5, 4, 1, 1, 25)
    db.execute("UPDATE claims SET first_decision='Pending'")
    assert phase1.snapshot(db)[1] == (5, 0, 0, 5, None)


def test_snapshot_cutoff_and_denial_fanout(db):
    phase1.load(db)
    db.execute("INSERT INTO payments VALUES ('LATE','april','C01','2026-04-01',1000)")
    db.execute("INSERT INTO denials SELECT 'D02',batch_id,claim_id,reason,review_deadline,review_status FROM denials")
    rows, _, _ = phase1.snapshot(db)
    assert len(rows) == 5
    assert ("C01", "Approved", "Approved", 2, 6500, 1000, "Underpayment") in rows


def test_offsetting_errors_within_one_claim(db):
    phase1.load(db)
    db.execute("UPDATE payments SET amount = amount + 1 WHERE payment_id = 'P01'")
    db.execute("UPDATE payments SET amount = amount - 1 WHERE payment_id = 'P02'")
    with pytest.raises(ValueError, match="Source reconciliation mismatch: payments"):
        phase1.verify(db)


def test_exact_duplicates_in_one_delivery(db):
    phase1.load(db, payments=source.PAYMENTS * 2)
    phase1.verify(db)


def test_claim_conflict_cannot_replace_financial_terms(db):
    phase1.load(db)
    claim = CLAIMS["C01"]
    with pytest.raises(ValueError, match="Conflicting duplicate: claims C01"):
        phase1.load(db, claims=[claim._replace(patient_responsibility=Decimal("499.99"))])
    phase1.verify(db)


@pytest.mark.parametrize("offset_c02", [False, True])
def test_changed_source_terms_despite_unchanged_gaps(db, monkeypatch, offset_c02):
    altered = CLAIMS.copy()
    altered["C01"] = altered["C01"]._replace(
        allowed=Decimal("8100"), patient_responsibility=Decimal("600"))
    if offset_c02:
        altered["C02"] = altered["C02"]._replace(
            allowed=Decimal("900"), patient_responsibility=Decimal("0"))
    monkeypatch.setattr(source, "CLAIMS", tuple(altered.values()))
    phase1.load(db)
    rows, _, _ = phase1.snapshot(db)
    assert ("C01", "Approved", "Approved", 2, 6500, 1000, "Underpayment") in rows
    expected = (9500, 600, 650) if offset_c02 else (9600, 600, 750)
    assert phase1.financials(db)[None] == (*expected, 8850, 7850, 1000)
    with pytest.raises(ValueError, match="Claim reconciliation mismatch"):
        phase1.verify(db)


def test_input_order_independence(db, monkeypatch):
    rng = random.Random(42)

    def capture(order):
        with db.transaction(force_rollback=True):
            with monkeypatch.context() as fixture:
                for name in ("CLAIMS", "DENIALS", "PAYMENTS"):
                    fixture.setattr(source, name, tuple(order(getattr(source, name))))
                phase1.load(db)
                result = phase1.verify(db)
            amounts = phase1.financials(db)
            stored = {}
            for table in phase1.COLUMNS:
                query = sql.SQL("SELECT * FROM {} ORDER BY 1").format(sql.Identifier(table))
                stored[table] = db.execute(query).fetchall()
            phase1.load(db)
            assert phase1.verify(db) == result
            return stored, result, amounts

    original = capture(tuple)
    assert capture(reversed) == original
    assert capture(lambda rows: rng.sample(rows, len(rows))) == original


@pytest.mark.parametrize(("claim", "status", "review", "route"), [
    ("C03", "Denied", "Closed", "Review"),
    ("C03", "Approved", "Open", "Denial review"),
    ("C03", "Approved", "Closed", "Review"),
    ("C01", "Pending", "Closed", "Pending"),
])
def test_operational_changes_survive_replay(db, claim, status, review, route):
    phase1.load(db)
    db.execute("UPDATE denials SET review_status=%s WHERE denial_id='D01'", (review,))
    db.execute("UPDATE claims SET current_status=%s WHERE claim_id=%s", (status, claim))
    phase1.load(db)
    rows, metrics, _ = phase1.verify(db)
    assert metrics == (5, 4, 1, 1, 25)
    assert (claim, status, route) in [(key, current, result)
                                     for key, _, current, _, _, _, result in rows]
    assert db.execute("SELECT review_status FROM denials WHERE denial_id='D01'").fetchone() == (review,)
    with pytest.raises(ValueError, match="Conflicting duplicate: claims C01"):
        phase1.load(db, claims=[CLAIMS["C01"]._replace(
            allowed=Decimal("8100"), patient_responsibility=Decimal("600"))])
    phase1.verify(db)


def test_aggregate_control_independent_of_claim_rows(db, monkeypatch):
    phase1.load(db)
    amounts = phase1.financials(db)
    assert amounts[None] == (9500, 600, 650, 8850, 7850, 1000)
    amounts[None] = (9600, 600, 750, 8850, 7850, 1000)
    monkeypatch.setattr(phase1, "financials", lambda conn: amounts.copy())
    with pytest.raises(ValueError, match="Financial total mismatch"):
        phase1.verify(db)


def test_missing_report_claim(db):
    phase1.load(db)
    rows, _, _ = phase1.snapshot(db)
    with pytest.raises(ValueError, match="missing"):
        phase1.verify_routes(db, [row for row in rows if row[0] != "C04"])


def test_closed_denial_still_protects_source_reason(db):
    phase1.load(db)
    db.execute("UPDATE denials SET review_status='Closed', reason='Changed' WHERE denial_id='D01'")
    with pytest.raises(ValueError, match="Conflicting duplicate: denials D01"):
        phase1.load(db)
