"""Run from the repository root: python -m scripts.phase1 [--verify-only]."""
import argparse
import os
from datetime import date
from decimal import Decimal
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import sql

from scripts import phase1_fixture as source

ROOT = Path(__file__).resolve().parents[1]
COLUMNS = {
    "claims": "claim_id batch_id submitted_on first_decision current_status allowed estimated_allowed patient_responsibility",
    "payments": "payment_id batch_id claim_id posted_on amount",
    "payment_quarantine": "payment_id batch_id claim_id posted_on amount failure_reason",
    "denials": "denial_id batch_id claim_id reason review_deadline review_status",
}


def connect():
    load_dotenv(ROOT / ".env")
    return psycopg.connect(host="127.0.0.1", port=os.getenv("POSTGRES_PORT", "5433"),
                           dbname=os.getenv("POSTGRES_DB", "revintel"),
                           user=os.getenv("POSTGRES_USER", "revintel"),
                           password=os.environ["POSTGRES_PASSWORD"], connect_timeout=5)


def immutable(table, row):
    """Operational fields are seeded once and maintained locally thereafter."""
    return tuple(value for field, value in zip(COLUMNS[table].split(), row, strict=True)
                 if field not in {"current_status", "review_status"})


def insert_or_compare(conn, table, row):
    """Only an identical source payload may replay under the same ID."""
    fields = COLUMNS[table].split()
    for field, value in zip(fields, row, strict=True):
        if field in {"allowed", "estimated_allowed", "patient_responsibility", "amount"} and value is not None:
            if not isinstance(value, Decimal) or not value.is_finite() or value != value.quantize(Decimal(".01")):
                raise ValueError(f"Invalid USD precision: {field} on {row[0]}")
    columns = sql.SQL(", ").join(map(sql.Identifier, fields))
    target = sql.Identifier(table)
    statement = sql.SQL("INSERT INTO {} ({}) VALUES ({}) ON CONFLICT ({}) DO NOTHING").format(
        target, columns, sql.SQL(", ").join(sql.Placeholder() for _ in row), sql.Identifier(fields[0])
    )
    if conn.execute(statement, row).rowcount == 0:
        lookup = sql.SQL("SELECT {} FROM {} WHERE {} = %s").format(columns, target, sql.Identifier(fields[0]))
        stored = conn.execute(lookup, (row[0],)).fetchone()
        if immutable(table, stored) != immutable(table, row):
            raise ValueError(f"Conflicting duplicate: {table} {row[0]}")


def load(conn, claims=None, denials=None, payments=None):
    claims = source.CLAIMS if claims is None else claims
    denials = source.DENIALS if denials is None else denials
    payments = source.PAYMENTS if payments is None else payments
    with conn.transaction():
        # Serialize Phase 1 writers, including first-time DDL and cross-table routing.
        conn.execute("SELECT pg_advisory_xact_lock(80512941)")
        conn.execute((ROOT / "db/phase1.sql").read_text())
        for row in claims:
            insert_or_compare(conn, "claims", row)
        for row in denials:
            insert_or_compare(conn, "denials", row)
        for row in payments:
            payment_id, _, claim_id, _, _ = row
            known = conn.execute("SELECT 1 FROM claims WHERE claim_id = %s", (claim_id,)).fetchone()
            target = "payments" if known else "payment_quarantine"
            other = "payment_quarantine" if known else "payments"
            lookup = sql.SQL("SELECT 1 FROM {} WHERE payment_id = %s").format(sql.Identifier(other))
            if conn.execute(lookup, (payment_id,)).fetchone():
                raise ValueError(f"Conflicting duplicate: payment disposition changed for {payment_id}")
            insert_or_compare(conn, target, row if known else (*row, "Unknown claim ID"))


def snapshot(conn, batch=source.BATCH):
    params = {"batch": batch}
    query = (ROOT / "db/march_claims.sql").read_text()
    rows = conn.execute(query, params).fetchall()
    # Denominator is decided claims, never all submissions.
    metrics = conn.execute("""
        SELECT count(*), count(*) FILTER (WHERE first_decision <> 'Pending'),
               count(*) FILTER (WHERE first_decision = 'Denied'),
               count(*) FILTER (WHERE first_decision = 'Pending'),
               100.0 * count(*) FILTER (WHERE first_decision = 'Denied')
                   / nullif(count(*) FILTER (WHERE first_decision <> 'Pending'), 0)
        FROM claims WHERE batch_id = %(batch)s
        AND submitted_on BETWEEN DATE '2026-03-01' AND DATE '2026-03-31'
    """, params).fetchone()
    batch_totals = []
    for table in ("payments", "payment_quarantine"):
        query = sql.SQL("SELECT count(*), coalesce(sum(amount),0) FROM {} WHERE batch_id = %s")
        batch_totals.append(conn.execute(query.format(sql.Identifier(table)), (batch,)).fetchone())
    return rows, metrics, batch_totals


def financials(conn):
    query = (ROOT / "db/march_financials.sql").read_text()
    return {key: tuple(values) for key, *values in conn.execute(query, {"batch": source.BATCH})}


# Confirmed, estimated, patient, payer due, paid, positive shortfall (exact USD).
EXPECTED_FINANCIALS = {
    "C01": (8000, None, 500, 7500, 6500, 1000),
    "C02": (1000, None, 100, 900, 900, 0),
    "C03": (None, 600, 0, None, 0, None),
    "C04": (None, None, None, None, 0, None),
    "C05": (500, None, 50, 450, 450, 0),
}


def verify(conn):
    """Independent acceptance controls, deliberately not derived from input rows."""
    rows, metrics, totals = snapshot(conn)
    amounts = financials(conn)
    cohort = amounts.pop(None)
    if amounts != EXPECTED_FINANCIALS:
        raise ValueError(f"Claim reconciliation mismatch: {amounts}")
    if cohort != (9500, 600, 650, 8850, 7850, 1000):
        raise ValueError(f"Financial total mismatch: {cohort}")
    if metrics != (5, 4, 1, 1, 25) or totals != [(5, 7850), (1, 75)]:
        raise ValueError(f"Batch reconciliation mismatch: {metrics}, {totals}")
    # Pin both disposition and signed amounts independently of fixture order.
    posted = date(2026, 3, 20)
    batch = source.BATCH
    expected_records = {
        "claims": source.CLAIMS,
        "denials": source.DENIALS,
        "payments": [
            ("P01", batch, "C01", posted, 4000),
            ("P02", batch, "C01", posted, 2500),
            ("P03", batch, "C02", posted, 900),
            ("P04", batch, "C05", posted, 500),
            ("P05", batch, "C05", date(2026, 3, 21), -50),
        ],
        "payment_quarantine": [("P06", batch, "C99", posted, 75, "Unknown claim ID")],
    }
    for table, records in expected_records.items():
        columns = sql.SQL(", ").join(map(sql.Identifier, COLUMNS[table].split()))
        query = sql.SQL("SELECT {} FROM {} WHERE batch_id = %s ORDER BY 1").format(
            columns, sql.Identifier(table)
        )
        stored = conn.execute(query, (batch,)).fetchall()
        if [immutable(table, r) for r in stored] != sorted(immutable(table, r) for r in records):
            raise ValueError(f"Source reconciliation mismatch: {table}")
    verify_routes(conn, rows)
    return rows, metrics, totals


def verify_routes(conn, rows):
    decisions = {"C01": ("Approved", 2), "C02": ("Approved", 1), "C03": ("Denied", 0),
                 "C04": ("Pending", 0), "C05": ("Approved", 2)}
    if sorted(key for key, *_ in rows) != sorted(decisions):
        raise ValueError("Claim reconciliation mismatch: missing, extra or repeated claims")
    open_claims = {claim for claim, in conn.execute(
        "SELECT claim_id FROM denials WHERE review_status = 'Open'")}
    for claim, first, current, count, paid, gap, route in rows:
        *_, expected_paid, shortfall = EXPECTED_FINANCIALS[claim]
        expected_gap = shortfall if current == "Approved" else None
        if claim in open_claims:
            expected_route = "Denial review"
        elif current == "Pending":
            expected_route = "Pending"
        elif expected_gap is None:
            expected_route = "Review"
        else:
            expected_route = "Underpayment" if expected_gap else "Balanced"
        if ((first, count) != decisions[claim] or
                (paid, gap, route) != (expected_paid, expected_gap, expected_route)):
            raise ValueError(f"Claim reconciliation mismatch: {claim}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    with connect() as conn, conn.transaction():
        if not args.verify_only:
            load(conn)
        rows, metrics, totals = verify(conn)
        components = financials(conn)[None]
    for row in rows:
        print(*row, sep=" | ")
    print("March confirmed / estimated / patient / payer due / net paid / underpayment (USD):", *components)
    print("Claims / decided / denied / pending / denial %:", *metrics)
    print("Accepted and quarantined (count, signed USD):", totals)


if __name__ == "__main__":
    main()
