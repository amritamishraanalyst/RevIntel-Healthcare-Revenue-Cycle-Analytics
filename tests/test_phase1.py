"""All writes, including deliberately corrupted records, stay in a rollback-only schema."""
from datetime import date
from decimal import Decimal
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from scripts import phase1, phase1_fixture as source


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


@pytest.mark.parametrize("index", [0, 5], ids=["accepted", "quarantined"])
def test_conflict_rolls_back_prior_insert(db, index):
    phase1.load(db)
    row = source.PAYMENTS[index]
    with pytest.raises(ValueError, match="Conflicting duplicate"):
        phase1.load(db, payments=[("NEW", *source.PAYMENTS[0][1:]), (*row[:-1], Decimal("42"))])
    assert db.execute("SELECT count(*) FROM payments WHERE payment_id='NEW'").fetchone() == (0,)
    phase1.verify(db)


def test_conflict_cannot_move_quarantine_id_to_cash(db):
    phase1.load(db)
    with pytest.raises(ValueError, match="disposition changed"):
        phase1.load(db, payments=[("P06", *source.PAYMENTS[0][1:])])
    phase1.verify(db)


@pytest.mark.parametrize("amount", [Decimal("0.001"), Decimal("NaN"), 1.25])
def test_invalid_precision_aborts_batch(db, amount):
    phase1.load(db, claims=[], denials=[], payments=[])
    with pytest.raises(ValueError, match="Invalid USD precision"):
        phase1.load(db, payments=[*source.PAYMENTS[:1], ("X", *source.PAYMENTS[0][1:-1], amount)])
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
    assert phase1.snapshot(db)[0][0][4:6] == (6500, 1000)
    assert len(phase1.snapshot(db)[0]) == 5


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
    claim = source.CLAIMS[0]
    with pytest.raises(ValueError, match="Conflicting duplicate: claims C01"):
        phase1.load(db, claims=[(*claim[:-1], Decimal("499.99"))])
    phase1.verify(db)
