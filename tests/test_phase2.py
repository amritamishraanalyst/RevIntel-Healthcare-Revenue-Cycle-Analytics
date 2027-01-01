"""Integration tests run inside isolated rollback-only schemas on PostgreSQL 16."""
import time
from collections import Counter
from datetime import timedelta
from decimal import Decimal as D
from random import Random
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from scripts.phase1 import connect
from src.revintel.data_generation.population import START, cents, generate
from src.revintel.etl.pipeline import ingest


@pytest.fixture
def warehouse():
    with connect() as conn:
        conn.autocommit = True
        with conn.transaction(force_rollback=True):
            schema = "phase2_test_" + uuid4().hex
            conn.execute(sql.SQL("SET LOCAL search_path TO {}, pg_temp").format(sql.Identifier(schema)))
            yield conn, schema


def test_reproducible():
    assert generate(42, 200) == generate(42, 200)
    assert generate(42, 200).tables != generate(43, 200).tables
    assert cents(D("1.005")) == D("1.01")


def test_manifest_replay_and_order(warehouse):
    conn, schema = warehouse
    delivery = generate(42, 500)
    original = ingest(conn, delivery, schema)
    assert original["inputs"] == 2394
    assert original["accepted"] == 2386
    assert original["terms"] == dict(billed="724688.60", confirmed="389460.02",
                                     estimated="45695.82", patient="55533.51", payer="333926.51")
    assert (original["net"], original["reversals"], original["difference"]) == (
        "320594.43", "-6427.90", "0.00")
    rng = Random(19)
    for permute in (list.reverse, rng.shuffle):
        for records in delivery.tables.values():
            permute(records)
        permute(delivery.controls)
        assert ingest(conn, delivery, schema) == original
    assert conn.execute("SELECT count(*) FROM batches").fetchone() == (1,)
    assert conn.execute("SELECT count(*) FROM attempts WHERE status='accepted'").fetchone() == (3,)
    assert Counter(conn.execute("SELECT id,claim,posted,amount,reason FROM quarantine WHERE batch=1")) == Counter(
        delivery.rejects)
    assert dict(conn.execute("SELECT reason,count(*) FROM quarantine GROUP BY reason")) == {
        "conflict": 2, "duplicate": 2, "missing field": 1, "invalid amount": 1,
        "chronology": 1, "unknown claim": 1}
    assert conn.execute("SELECT sum(amount) FROM quarantine").fetchone() == (250,)


@pytest.mark.parametrize("fault", [
    "duplicate", "precision", "contract", "line", "appeal", "denial", "payment", "orphan",
    "unplanned", "float", "state", "review", "claim control",
])
def test_bad_batch_is_atomic_and_retryable(warehouse, fault):
    conn, schema = warehouse
    delivery = generate(42, 200)
    data = delivery.tables
    if fault == "duplicate":
        data["claims"].append(next(iter(data["claims"])))
    elif fault == "precision":
        data["procedures"].append((200, 1, D("10.001")))
    elif fault == "contract":
        data["contracts"] = [(i, p, start, start, pct) for i, p, start, end, pct in data["contracts"]]
    elif fault == "line":
        data["lines"] = [(i, c, code, qty+1, price, fee) for i, c, code, qty, price, fee in data["lines"]]
    elif fault == "appeal":
        data["appeals"] = [(i, d, START, resolved, status)
                           for i, d, filed, resolved, status in data["appeals"]]
    elif fault == "denial":
        data["denials"] = [(i, c, day - timedelta(days=1), reason) for i, c, day, reason in data["denials"]]
    elif fault == "payment":
        data["payments"] = [(i, c, day, amount + D(".01") if i > 0 else amount)
                            for i, c, day, amount in data["payments"]]
    elif fault == "orphan":
        data["lines"].append((9999, 9999, 1, 1, D(1), D(1)))
    elif fault == "unplanned":
        data["payments"].append((-99, 1, START, D("1.005")))
    elif fault == "float":
        data["payments"].append((-99, 1, START, 0.5))
    elif fault == "state":
        data["denials"].clear()
        data["appeals"].clear()
    elif fault == "review":
        data["actions"].clear()
    else:
        delivery.controls = [(*values, reversal - D(".01")) for *values, reversal in delivery.controls]
    with pytest.raises((ValueError, psycopg.IntegrityError)):
        ingest(conn, delivery, schema)
    assert conn.execute("SELECT status FROM attempts").fetchall() == [("failed",)]
    for table in ("claims", "payments", "quarantine", "batches", "payers"):
        assert conn.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)
    assert ingest(conn, generate(42, 200), schema)["entities"]["claims"] == 200


def test_conflicting_replay_and_offsetting_changes(warehouse):
    conn, schema = warehouse
    delivery = generate(42, 200)
    original = ingest(conn, delivery, schema)
    changed = generate(42, 200)
    one, two, *_ = sorted(i for i, _, _, a in changed.tables["payments"] if i > 0 and a > 0)
    offsets = {one: D(".01"), two: D("-.01")}
    changed.tables["payments"] = [(i, c, day, a+offsets.get(i, 0))
                                  for i, c, day, a in changed.tables["payments"]]
    with pytest.raises(ValueError, match="source mismatch: payments"):
        ingest(conn, changed, schema)
    with pytest.raises(ValueError, match="seed mismatch"):
        ingest(conn, generate(43, 200), schema)
    assert ingest(conn, delivery, schema) == original


def test_multiple_children_do_not_multiply_cash(warehouse):
    conn, schema = warehouse
    delivery = generate(42, 1500)
    ingest(conn, delivery, schema)
    claim, multiplied, actual = conn.execute("""
        WITH line_counts AS (SELECT claim,count(*) n FROM lines GROUP BY claim),
             reasons AS (SELECT claim,count(*) n FROM denials GROUP BY claim),
             cash AS (SELECT claim,count(*) n,sum(amount) paid FROM payments GROUP BY claim)
        SELECT claim, (SELECT sum(amount) FROM lines JOIN denials USING(claim)
                       JOIN payments USING(claim) WHERE claim=cash.claim), paid
        FROM cash JOIN line_counts l USING(claim) JOIN reasons r USING(claim)
        WHERE cash.n>1 AND l.n>1 AND r.n>1 AND paid>0 LIMIT 1
    """).fetchone()
    expected = sum(a for i, c, day, a in delivery.tables["payments"] if i > 0 and c == claim)
    assert multiplied > actual == expected


def test_offsetting_installments_on_first_import(warehouse):
    conn, schema = warehouse
    delivery = generate(42, 500)
    positive = Counter(c for _, c, _, amount in delivery.expected_payments if amount > 0)
    claim = next(c for c, n in positive.items() if n == 2)
    offsets = iter([D(".01"), D("-.01")])
    delivery.tables["payments"] = [
        (i, c, day, amount + next(offsets) if c == claim and i > 0 and amount > 0 else amount)
        for i, c, day, amount in delivery.tables["payments"]]
    with pytest.raises(ValueError, match="payment register"):
        ingest(conn, delivery, schema)


def test_fractional_cents_never_rounded_into_cash(warehouse):
    conn, schema = warehouse
    delivery = generate(13, 80)
    fault = (-100, 1, START, D("1.005"))
    delivery.tables["payments"].append(fault)
    delivery.counts["payments"] += 1
    delivery.rejects.append((*fault, "invalid amount"))
    result = ingest(conn, delivery, schema)
    assert result["excluded"] == "251.005"
    assert D(result["difference"]) == 0


def test_interrupted_owner_reconciliation(warehouse):
    conn, schema = warehouse
    delivery = generate(42, 200)
    expected = ingest(conn, delivery, schema)
    with connect() as worker:
        pid, started = worker.execute("""
            SELECT pid,backend_start FROM pg_stat_activity WHERE pid=pg_backend_pid()
        """).fetchone()
        conn.execute("""
            INSERT INTO attempts(seed,owner_pid,owner_started)
            VALUES (42,%s,%s), (42,%s,%s), (42,NULL,NULL)
        """, (pid, started, pid, started-timedelta(days=1)))
        assert ingest(conn, delivery, schema) == expected
        assert conn.execute("SELECT status FROM attempts ORDER BY id").fetchall() == [
            ("accepted",), ("running",), ("interrupted",), ("running",), ("accepted",)]
    # PostgreSQL may still be closing the backend immediately after client close.
    for _ in range(100):
        conn.execute("SELECT pg_stat_clear_snapshot()")
        if not conn.execute("SELECT 1 FROM pg_stat_activity WHERE pid=%s", (pid,)).fetchone():
            break
        time.sleep(.02)
    assert ingest(conn, delivery, schema) == expected
    assert conn.execute("""
        SELECT status,finished IS NULL FROM attempts ORDER BY id
    """).fetchall() == [
        ("accepted", False), ("interrupted", False), ("interrupted", False),
        ("running", True), ("accepted", False), ("accepted", False)]
    assert conn.execute("SELECT count(*) FROM batches").fetchone() == (1,)
