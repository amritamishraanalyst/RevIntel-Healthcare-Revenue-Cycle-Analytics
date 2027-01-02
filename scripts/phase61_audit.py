"""Check frozen score exports independently in a rollback-only PostgreSQL session."""
import csv
import json
from decimal import Decimal

from scripts.phase1 import ROOT, connect

QUERY_FILE = ROOT/"analytics/sql/phase61_audit.sql"
OUTPUT = ROOT/"data"/"processed"


def audit(conn, rows, report):
    conn.execute("""
        CREATE TEMP TABLE predictions(
            model text, seed int, id int, day date, unit text, decided date NOT NULL,
            y int CHECK(y IN (0,1)), score numeric CHECK(score BETWEEN 0 AND 1),
            PRIMARY KEY(seed,id), CHECK(decided BETWEEN day AND '2028-12-31'),
            CHECK(day BETWEEN '2028-01-01' AND '2028-08-31'), CHECK(seed IN (7101,7102))
        ) ON COMMIT DROP
    """)
    query = QUERY_FILE.read_text(encoding="utf8")
    checked = 0
    for model, result in report["results"].items():
        conn.execute("TRUNCATE pg_temp.predictions")
        with conn.cursor().copy("COPY pg_temp.predictions FROM STDIN") as stream:
            for r in rows:
                stream.write_row((model, r["seed"], r["claim"], r["day"], r["unit"],
                                  r["decided"], r["denied"], r[model]))
        n, hits, loss, correct, days = conn.execute("""
            SELECT count(*),sum(y),avg((score-y)^2),
                   count(*) FILTER (WHERE (score >= %s)=(y=1)),count(DISTINCT (seed,day))
            FROM pg_temp.predictions
        """, (Decimal(str(result["cutoff"])),)).fetchone()
        if ((n, hits, days) != (report["n"], report["positives"], 488)
                or abs(float(loss)-result["brier"]) > 1e-12
                or correct/n != result["classification"]["accuracy"]):
            raise ValueError(f"Prediction discrepancy for {model}")
        for name, k, policy, dept, reviewed, tp, positives in conn.execute(query):
            stats = result["policies"][policy][str(k)]["units"][dept]
            if name != model or (reviewed, tp or 0, positives) != (
                    stats["reviewed"], stats["tp"], stats["tp"]+stats["fn"]):
                raise ValueError((model, k, policy, dept))
            checked += 1
    if checked != len(report["results"])*60:
        raise ValueError("Incomplete cross-check")
    return checked


if __name__ == "__main__":
    report = json.loads((OUTPUT/"phase61.json").read_text(encoding="utf8"))
    with (OUTPUT/"phase61-scores.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    with connect() as conn, conn.transaction(force_rollback=True):
        print(audit(conn, rows, report), "department allocations matched")
