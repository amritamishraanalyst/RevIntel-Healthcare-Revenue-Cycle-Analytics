"""Local recovery operations. All IDs, users and remittances must be synthetic."""
import argparse
from datetime import date
from decimal import Decimal

from scripts.phase1 import connect
from src.revintel.recovery import workflow


def positive(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("Expected a positive integer")
    return number


def display(cursor):
    print(" | ".join(c.name for c in cursor.description))
    for row in cursor:
        print(" | ".join("NULL" if item is None else str(item) for item in row))


def demo(conn):
    """Trace an intervention, partial collection and void without retaining demo data."""
    with conn.transaction(force_rollback=True):
        claim = conn.execute("""
            SELECT claim_id FROM phase5.cases c WHERE potential>=20
              AND NOT EXISTS (SELECT FROM phase5.actions a WHERE a.claim_id=c.claim_id)
            ORDER BY claim_id LIMIT 1 FOR UPDATE OF c
        """).fetchone()
        if not claim:
            raise ValueError("No unused supported case available")
        key = claim[0]
        for stage, actor, note in [
            ("assigned", "lead", "Assign variance"),
            ("reviewed", "team-A", "Request correction against final remittance"),
        ]:
            workflow.action(conn, "demo-" + stage, key, date(2026, 1, 1), actor, "team-A", stage, note)
        workflow.receipt(conn, "demo-paid", key, "demo-reviewed", date(2026, 1, 3),
                         Decimal("20.00"), "demo-link", "demo-confirmation")
        workflow.receipt(conn, "demo-void", key, "demo-reviewed", date(2026, 1, 4),
                         Decimal("-20.00"), "demo-clawback", reverses="demo-paid")
        display(conn.execute("""
            SELECT d.day,w.claim_id,w.review_status,w.exposure,w.potential,
                   w.reviewed_amount,w.linked_cash,w.confirmed_recovery
            FROM (VALUES (DATE '2026-01-01'),(DATE '2026-01-03'),(DATE '2026-01-04')) d(day)
            CROSS JOIN LATERAL phase5.worklist_on(d.day) w
            WHERE w.claim_id=%s ORDER BY d.day
        """, (key,)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("install")
    commands.add_parser("march")
    commands.add_parser("demo")
    queue = commands.add_parser("queue")
    queue.add_argument("--date", type=date.fromisoformat, default=date.today())
    queue.add_argument("--capacity", type=positive, default=100)
    compare = commands.add_parser("compare")
    compare.add_argument("--capacity", type=positive, default=100)
    compare.add_argument("--days", type=positive, default=30)
    history = commands.add_parser("history")
    history.add_argument("claim", type=int)
    event = commands.add_parser("action")
    event.add_argument("event")
    event.add_argument("claim", type=int)
    event.add_argument("day", type=date.fromisoformat)
    event.add_argument("actor")
    event.add_argument("owner")
    event.add_argument("stage", choices=["assigned", "reviewed", "closed"])
    event.add_argument("note")
    cash = commands.add_parser("receipt")
    cash.add_argument("payment")
    cash.add_argument("claim", type=int)
    cash.add_argument("intervention")
    cash.add_argument("posted", type=date.fromisoformat)
    cash.add_argument("amount", type=Decimal)
    cash.add_argument("link")
    cash.add_argument("--confirmation")
    cash.add_argument("--reverses")
    args = vars(parser.parse_args())
    command = args.pop("command")
    with connect() as conn:
        if command == "install":
            print("December controls", workflow.install(conn))
        elif command == "march":
            print("March order", workflow.march_order(conn))
        elif command == "demo":
            demo(conn)
        elif command == "queue":
            display(conn.execute("""
                SELECT queue_rank,claim_id,payer,department,category,reason,exposure,potential,
                       priority,explanation,next_action,owner_name,review_status
                FROM phase5.daily_queue(%(date)s,%(capacity)s) ORDER BY queue_rank
            """, args))
        elif command == "compare":
            display(conn.execute("SELECT * FROM phase5.compare(%(capacity)s,%(days)s)", args))
        elif command == "history":
            for query in (
                "SELECT * FROM phase5.worklist WHERE claim_id=%(claim)s",
                "SELECT * FROM phase5.adjudications WHERE claim_id=%(claim)s ORDER BY event_date,event",
                "SELECT * FROM phase5.actions WHERE claim_id=%(claim)s ORDER BY happened,sequence_id",
                "SELECT * FROM phase5.signed_outcomes WHERE claim_id=%(claim)s ORDER BY posted,payment_id",
            ):
                display(conn.execute(query, args))
        else:
            operation = workflow.action if command == "action" else workflow.receipt
            print("Recorded" if operation(conn, **args) else "Identical replay")


if __name__ == "__main__":
    main()
