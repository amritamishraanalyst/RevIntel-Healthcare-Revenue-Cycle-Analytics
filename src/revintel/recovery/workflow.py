"""Phase 5 transaction boundaries, replay checks and independent controls."""
from datetime import date
from decimal import Decimal
from pathlib import Path

from psycopg import sql

from scripts import phase1

SQL = Path(__file__).resolve().parents[3] / "analytics" / "sql"
EXPECTED = (50000, 50000, 9435, 3424, 6011, Decimal("1627203.91"), Decimal("1196934.37"),
            Decimal("394949.64"), Decimal("35319.90"), Decimal("3990366.44"), Decimal("36362335.10"))


def reconcile(conn):
    result = conn.execute("""
        SELECT count(*),count(DISTINCT claim_id),
               count(*) FILTER (WHERE status='denied' OR outstanding>0),
               count(*) FILTER (WHERE status='denied'),
               count(*) FILTER (WHERE status='approved' AND outstanding>0),
               sum(outstanding),sum(outstanding) FILTER (WHERE balance_class='awaiting first payment'),
               sum(potential_underpayment),sum(outstanding) FILTER (WHERE balance_class='balance with reversal'),
               sum(estimate),sum(net) FROM pg_temp.baseline
    """).fetchone()
    if result != EXPECTED:
        raise ValueError(f"December snapshot mismatch: {result}")
    return result


def install(conn, target="phase5", reporting="phase3", source="phase2_s42_n50000"):
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(505050)")
        conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(target)))
        old_path = conn.execute("SHOW search_path").fetchone()[0]
        conn.execute(sql.SQL("SET LOCAL search_path TO {}, {}, {}, pg_temp").format(
            *map(sql.Identifier, (target, reporting, source))))
        conn.execute("CREATE TEMP TABLE baseline ON COMMIT DROP AS SELECT * FROM claim_detail")
        controls = reconcile(conn)
        for name in ("recovery", "chronology", "worklist", "strategies"):
            conn.execute((SQL / (name + ".sql")).read_text(encoding="utf8"))
        conn.execute("DROP TABLE pg_temp.baseline, pg_temp.intake")
        conn.execute("SELECT set_config('search_path', %s, true)", (old_path,))
        return controls


def march_order(conn, target="phase5"):
    """Call in the March schema only. No March data enters December cases."""
    rows, _, _ = phase1.verify(conn)
    deadline = conn.execute("SELECT review_deadline FROM denials WHERE claim_id='C03'").fetchone()[0]
    if deadline != date(2026, 4, 3):
        raise ValueError("Unexpected fixture deadline")
    amounts = phase1.financials(conn)
    eligible = [(key, deadline if key == "C03" else None, amounts[key][5] or amounts[key][1])
                for key, *_, route in rows if route in ("Denial review", "Underpayment")]
    if len(eligible) != 2:
        raise ValueError("March fixture must have two active cases")
    return conn.execute(sql.SQL("""
        SELECT id,amount FROM (VALUES (%s::text,%s::date,%s::numeric),(%s,%s,%s)) c(id,due,amount)
        ORDER BY {}.priority_code(due,DATE '2026-03-31'), amount DESC, id
    """).format(sql.Identifier(target)), (*eligible[0], *eligible[1])).fetchall()


def _append(conn, target, table, columns, values):
    """Serialize by case. Identical replays are no-ops even after a later transition."""
    with conn.transaction():
        schema = sql.Identifier(target)
        lock = sql.SQL("SELECT 1 FROM {}.cases WHERE claim_id=%s FOR UPDATE").format(schema)
        if not conn.execute(lock, (values[1],)).fetchone():
            raise ValueError("Unknown case")
        fields = sql.SQL(",").join(map(sql.Identifier, columns))
        existing = conn.execute(sql.SQL("SELECT {} FROM {}.{} WHERE {}=%s").format(
            fields, schema, sql.Identifier(table), sql.Identifier(columns[0])), (values[0],)).fetchone()
        if existing is not None:
            if existing != values:
                raise ValueError("Conflicting replay")
            return False
        conn.execute(sql.SQL("INSERT INTO {}.{} ({}) VALUES ({})").format(
            schema, sql.Identifier(table), fields, sql.SQL(",").join([sql.Placeholder()] * len(values))), values)
        return True


def action(conn, event, claim, day, actor, owner, stage, note, *, target="phase5"):
    return _append(conn, target, "actions",
                   ("event_id", "claim_id", "happened", "actor", "owner_name", "stage", "note"),
                   (event, claim, day, actor, owner, stage, note))


def receipt(conn, payment, claim, intervention, posted, amount, link, confirmation=None,
            reverses=None, *, target="phase5"):
    if not isinstance(amount, Decimal) or not amount.is_finite():
        raise ValueError("Use finite Decimal USD")
    return _append(conn, target, "receipts",
                   ("payment_id", "claim_id", "intervention", "posted", "amount", "link_ref",
                    "confirmation_ref", "reverses"),
                   (payment, claim, intervention, posted, amount, link, confirmation, reverses))
