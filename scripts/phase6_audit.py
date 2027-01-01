"""Independently verify exported predictions in PostgreSQL without retraining."""
import csv
from decimal import Decimal
import json

import numpy as np

from scripts.phase1 import connect, ROOT


QUERY = """
WITH scores AS (
    SELECT * FROM unnest(%s::integer[],%s::numeric[],%s::date[]) s(id,score,draft_day)
), ranked AS (
    SELECT submitted, (initial='denied')::int y, score,
           row_number() OVER (PARTITION BY submitted ORDER BY score DESC,id) pos
    FROM phase2_s42_n50000.claims JOIN scores USING(id)
    WHERE submitted=draft_day AND submitted BETWEEN '2025-09-01' AND '2025-10-31' AND decided<='2025-12-31'
)
SELECT submitted,count(*),sum(y),sum((y-score)^2),
       sum(y) FILTER (WHERE pos<=5),sum(y) FILTER (WHERE pos<=10),
       sum(y) FILTER (WHERE pos<=20),coalesce(sum(y) FILTER (WHERE score>=%s),0),
       count(*) FILTER (WHERE score>=%s)
FROM ranked GROUP BY submitted ORDER BY submitted
"""


def audit(conn, report, rows):
    if len(rows) != 4032 or len({int(r["claim"]) for r in rows}) != 4032:
        raise ValueError("Duplicate or missing prediction")
    hits = {}
    for name in ("naive", "rule", "logistic", "forest"):
        metrics = report["test"][name]
        cutoff = Decimal(str(metrics["cutoff"]))
        params = ([int(r["claim"]) for r in rows], [Decimal(r[name]) for r in rows],
                  [r["submitted"] for r in rows], cutoff, cutoff)
        data = conn.execute(QUERY, params).fetchall()
        n, positives, loss, five, ten, twenty, tp, flagged = [
            sum(column) for column in list(zip(*data))[1:]]
        classification = metrics["classification"]
        for k in (5, 10, 20):
            if sum(min(k, r[1]) for r in data) != metrics["capacity"][str(k)]["reviewed"]:
                raise ValueError(f"Daily capacity disagreement for {name}")
        if (len(data) != 61 or (n, positives) != (4032, 434)
                or abs(float(loss/n) - metrics["brier"]) > 1e-12
                or [five, ten, twenty] != [metrics["capacity"][k]["tp"] for k in ("5", "10", "20")]
                or (tp, flagged) != (classification["tp"], classification["reviewed"])):
            raise ValueError(f"SQL disagreement for {name}")
        hits[name] = np.array([r[5] for r in data])
    delta = hits[report["winner"]] - hits["rule"]
    draws = np.random.default_rng(127).choice(delta, size=(10000, len(delta))).sum(axis=1)
    return int(delta.sum()), np.quantile(draws, [.025, .975]).tolist()


if __name__ == "__main__":
    directory = ROOT / "data" / "processed"
    report = json.loads((directory / "phase6.json").read_text(encoding="utf8"))
    with (directory / "phase6_scores.csv").open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    with connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        difference, interval = audit(conn, report, rows)
    print("SQL matched. Extra denials at 10/day vs charge rule and paired daily 95% interval:",
          difference, interval)
