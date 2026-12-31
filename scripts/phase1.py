"""Run from the repository root: python -m scripts.phase1 [--verify-only]."""
import argparse
import os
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


def insert_or_compare(conn, table, row):
    """A matching source ID is a replay only if its complete payload matches."""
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
        if conn.execute(lookup, (row[0],)).fetchone() != row:
            raise ValueError(f"Conflicting duplicate: {table} {row[0]}")


def load(conn, claims=source.CLAIMS, denials=source.DENIALS, payments=source.PAYMENTS):
    with conn.transaction():
        # Serialize Phase 1 writers, including first-time DDL and cross-table routing.
        conn.execute("SELECT pg_advisory_xact_lock(80512941)")
        conn.execute((ROOT / "db/phase1.sql").read_text())
        for row in claims:
            insert_or_compare(conn, "claims", row)
        for row in denials:
            insert_or_compare(conn, "denials", row)
        for row in payments:
            known = conn.execute("SELECT 1 FROM claims WHERE claim_id = %s", (row[2],)).fetchone()
            target = "payments" if known else "payment_quarantine"
            other = "payment_quarantine" if known else "payments"
            lookup = sql.SQL("SELECT 1 FROM {} WHERE payment_id = %s").format(sql.Identifier(other))
            if conn.execute(lookup, (row[0],)).fetchone():
                raise ValueError(f"Conflicting duplicate: payment disposition changed for {row[0]}")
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


def verify(conn):
    """Independent acceptance controls, deliberately not derived from input rows."""
    rows, metrics, totals = snapshot(conn)
    expected = [
        ("C01", "Approved", "Approved", 2, 6500, 1000, "Underpayment"),
        ("C02", "Approved", "Approved", 1, 900, 0, "Balanced"),
        ("C03", "Denied", "Denied", 0, 0, None, "Denial review"),
        ("C04", "Pending", "Pending", 0, 0, None, "Pending"),
        ("C05", "Approved", "Approved", 2, 450, 0, "Balanced"),
    ]
    if rows != expected:
        raise ValueError(f"Claim reconciliation mismatch: {rows}")
    if metrics != (5, 4, 1, 1, 25) or totals != [(5, 7850), (1, 75)]:
        raise ValueError(f"Batch reconciliation mismatch: {metrics}, {totals}")
    # Totals alone cannot reveal two offsetting errors on the same claim.
    expected_records = {
        "claims": source.CLAIMS,
        "denials": source.DENIALS,
        "payments": source.PAYMENTS[:-1],
        "payment_quarantine": [(*source.PAYMENTS[-1], "Unknown claim ID")],
    }
    for table, records in expected_records.items():
        columns = sql.SQL(", ").join(map(sql.Identifier, COLUMNS[table].split()))
        query = sql.SQL("SELECT {} FROM {} WHERE batch_id = %s ORDER BY 1").format(
            columns, sql.Identifier(table)
        )
        if conn.execute(query, (source.BATCH,)).fetchall() != sorted(records):
            raise ValueError(f"Source reconciliation mismatch: {table}")
    return rows, metrics, totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    with connect() as conn, conn.transaction():
        if not args.verify_only:
            load(conn)
        rows, metrics, totals = verify(conn)
    for row in rows:
        print(*row, sep=" | ")
    print("Claims / decided / denied / pending / denial %:", *metrics)
    print("Accepted and quarantined (count, signed USD):", totals)


if __name__ == "__main__":
    main()
