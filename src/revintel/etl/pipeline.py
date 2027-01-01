"""Transactional bulk acceptance of a single immutable synthetic snapshot per schema."""
from decimal import Decimal
from pathlib import Path

from psycopg import sql
from psycopg.types.json import Jsonb

DB = Path(__file__).resolve().parents[3] / "db"
TABLES = ("payers", "departments", "patients", "providers", "procedures", "contracts",
          "claims", "lines", "denials", "appeals", "actions", "payments")


def statement(name):
    return (DB / name).read_text(encoding="utf8")


def copy_rows(conn, target, records):
    with conn.cursor().copy(sql.SQL("COPY {} FROM STDIN").format(sql.Identifier(target))) as stream:
        for record in records:
            for value in record:
                if isinstance(value, float):
                    raise ValueError("floating point input")
                if isinstance(value, Decimal) and target not in {"st_payments", "expected"}:
                    if not value.is_finite() or value != value.quantize(Decimal(".01")):
                        raise ValueError("invalid cents")
            stream.write_row(record)


def compare(conn, name, left, right):
    # Query fragments are private constants, never source values.
    query = f"({left} EXCEPT ALL {right}) UNION ALL ({right} EXCEPT ALL {left}) LIMIT 1"
    if conn.execute(query).fetchone():
        raise ValueError(f"source mismatch: {name}")


def accept(conn, delivery):
    conn.execute("SELECT pg_advisory_xact_lock(80512942)")
    previous = conn.execute("SELECT seed FROM batches").fetchone()
    if previous and previous != (delivery.seed,):
        raise ValueError("seed mismatch")
    if not previous:
        conn.execute("INSERT INTO batches(id,seed) VALUES(1,%s)", (delivery.seed,))
    if set(delivery.tables) != set(TABLES):
        raise ValueError("unexpected table manifest")
    for name in TABLES:
        conn.execute(f"CREATE TEMP TABLE st_{name} ON COMMIT DROP AS TABLE {name} WITH NO DATA")
        copy_rows(conn, "st_" + name, delivery.tables[name])
        if name != "payments":
            if not previous:
                conn.execute(f"INSERT INTO {name} TABLE st_{name}")
            compare(conn, name, f"TABLE {name}", f"TABLE st_{name}")

    conn.execute("""CREATE TEMP TABLE controls (
        id int PRIMARY KEY, billed numeric, fees numeric, confirmed numeric, estimate numeric,
        patient_due numeric, n int, net numeric, reversals numeric) ON COMMIT DROP""")
    copy_rows(conn, "controls", delivery.controls)
    conn.execute(statement("phase2_route.sql"))
    accepted = "SELECT id, claim, posted, amount FROM routed WHERE reason IS NULL"
    rejected = "SELECT * FROM routed WHERE reason IS NOT NULL"
    conn.execute("CREATE TEMP TABLE expected ON COMMIT DROP AS TABLE routed WITH NO DATA")
    copy_rows(conn, "expected", delivery.rejects)
    compare(conn, "fault manifest", rejected, "TABLE expected")
    if not previous:
        conn.execute("INSERT INTO payments " + accepted)
        conn.execute("INSERT INTO quarantine(id,claim,posted,amount,reason) " + rejected)
    compare(conn, "payments", accepted, "TABLE payments")
    # A pair of offsets on one claim can preserve every claim and batch sum.
    conn.execute("CREATE TEMP TABLE remittances ON COMMIT DROP AS TABLE payments WITH NO DATA")
    copy_rows(conn, "remittances", delivery.expected_payments)
    compare(conn, "payment register", "TABLE payments", "TABLE remittances")
    compare(conn, "quarantine", rejected, "SELECT id,claim,posted,amount,reason FROM quarantine")
    error = conn.execute(statement("phase2_check.sql")).fetchone()
    if error:
        raise ValueError(error[0])
    result = reconcile(conn, delivery)
    # A nested test transaction releases a savepoint without firing ON COMMIT.
    temporary = ["st_" + name for name in TABLES] + ["routed", "controls", "expected", "remittances"]
    conn.execute("DROP TABLE " + ", ".join("pg_temp." + name for name in temporary))
    return result


def reconcile(conn, delivery):
    counts = {table: conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in TABLES}
    rejected, excluded = conn.execute("SELECT count(*), sum(amount) FROM quarantine").fetchone()
    if dict(counts, payments=counts["payments"] + rejected) != delivery.counts:
        raise ValueError("entity count mismatch")
    inputs = sum(delivery.counts.values())
    raw = sum((amount or Decimal(0) for _, _, _, amount in delivery.tables["payments"]), Decimal(0))
    posted, reversed_total, net = conn.execute("""
        SELECT sum(greatest(amount,0)), sum(least(amount,0)), sum(amount) FROM payments
    """).fetchone()
    net = net or Decimal(0)
    if inputs != sum(counts.values()) + rejected or raw != net + excluded:
        raise ValueError("batch imbalance")
    terms = conn.execute("""
        SELECT sum(billed),sum(confirmed),sum(estimate),sum(patient_due),
               sum(confirmed-patient_due) FROM claims
    """).fetchone()
    # Compute the batch independently from the Python control register.
    def total(values):
        known = [value for value in values if value is not None]
        return sum(known, Decimal(0)) if known else None

    _, charges, _, allowed, estimates, patients, transactions, cash, debits = zip(*delivery.controls)
    expected = (total(charges), total(allowed), total(estimates), total(patients),
                total(a - p for a, p in zip(allowed, patients) if a is not None))
    if terms != expected or (counts["payments"], net, reversed_total or 0) != (
            sum(transactions), total(cash), total(debits)):
        raise ValueError("batch component mismatch")
    return dict(input_entities=delivery.counts, inputs=inputs, accepted=sum(counts.values()), entities=counts, rejected=rejected,
                raw=str(raw), excluded=str(excluded), positive=str(posted or 0),
                reversals=str(reversed_total or 0), net=str(net), difference=str(raw-net-excluded),
                terms=dict(zip(("billed", "confirmed", "estimated", "patient", "payer"), map(str, terms))))


def ingest(conn, delivery, schema="phase2"):
    """Use an idle autocommit connection so a failed attempt can be recorded separately."""
    if not conn.autocommit or not schema.startswith("phase2") or len(schema.encode()) > 63:
        raise ValueError("use autocommit and a dedicated phase2 schema")
    namespace = sql.Identifier(schema)
    path = sql.SQL("SET LOCAL search_path TO {}, pg_temp").format(namespace)
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(80512942)")
        conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(namespace))
        conn.execute(path)
        conn.execute(statement("phase2.sql"))
        # A loader can disconnect between the audit commit and the business commit.
        # A reused PID is not the same session. Keep unverifiable legacy rows open.
        conn.execute("SELECT pg_stat_clear_snapshot()")
        conn.execute("""
            UPDATE attempts a
            SET status='interrupted', finished=clock_timestamp(),
                details=jsonb_build_object('reason','owner session ended')
            WHERE a.status='running' AND a.finished IS NULL
              AND a.owner_pid IS NOT NULL AND a.owner_started IS NOT NULL
              AND NOT EXISTS (
                  SELECT FROM pg_catalog.pg_stat_activity s
                  WHERE s.pid=a.owner_pid
                    AND (s.backend_start IS NULL OR s.backend_start=a.owner_started)
              )
        """)
        attempt = conn.execute("""
            INSERT INTO attempts(seed,owner_pid,owner_started)
            SELECT %s,pid,backend_start FROM pg_catalog.pg_stat_activity
            WHERE pid=pg_backend_pid() RETURNING id
        """, (delivery.seed,)).fetchone()[0]
    audit = sql.SQL("UPDATE {}.attempts SET status=%s, details=%s, finished=clock_timestamp() "
                    "WHERE id=%s").format(namespace)
    try:
        with conn.transaction():
            conn.execute(path)
            result = accept(conn, delivery)
            conn.execute(audit, ("accepted", Jsonb(result), attempt))
    except Exception as exc:
        conn.execute(audit, ("failed", Jsonb({"error": type(exc).__name__}), attempt))
        raise
    return result
