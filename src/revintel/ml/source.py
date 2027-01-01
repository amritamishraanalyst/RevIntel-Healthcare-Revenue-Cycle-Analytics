"""Claim-grain features for a batch of drafts. Outcomes are read separately."""
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import numpy as np


@dataclass(frozen=True)
class Window:
    start: date
    end: date
    freeze: date
    size: int
    positives: int


TRAIN = Window(date(2024, 1, 1), date(2024, 12, 31), date(2025, 2, 28), 25019, 2670)
VALID = Window(date(2025, 3, 1), date(2025, 6, 30), date(2025, 8, 31), 7841, 839)
TEST = Window(date(2025, 9, 1), date(2025, 10, 31), date(2025, 12, 31), 4032, 434)


@dataclass
class Batch:
    ids: np.ndarray
    patients: np.ndarray
    days: np.ndarray
    x: list[dict]
    y: np.ndarray
    decided: np.ndarray


FEATURES = """
WITH items AS (
    SELECT claim, sum(charge) AS charges, sum(units) AS units,
           array_agg(procedure_id ORDER BY procedure_id) AS codes
    FROM lines l JOIN claims c ON c.id=l.claim
    WHERE c.submitted BETWEEN %(start)s AND %(end)s GROUP BY claim
)
SELECT c.id,c.patient,c.submitted,c.service,p.label,d.label,c.billed,
       i.charges,i.units,i.codes
FROM claims c
JOIN contracts k ON k.id=c.contract AND c.service BETWEEN k.starts AND k.ends
JOIN payers p ON p.id=k.payer
JOIN providers v ON v.id=c.provider JOIN departments d ON d.id=v.department
LEFT JOIN items i ON i.claim=c.id
WHERE c.submitted BETWEEN %(start)s AND %(end)s ORDER BY c.submitted,c.id
"""


def features(day, service, payer, department, billed, charges, units, codes):
    if not codes or not units or service > day or not payer or not department:
        raise ValueError("Missing or inconsistent draft evidence")
    if not isinstance(billed, Decimal) or billed != charges or billed != billed.quantize(Decimal(".01")):
        raise ValueError("Header and line charges must reconcile to cents")
    return dict(payer=payer, department=department, month=str(day.month),
                weekday=str(day.weekday()), lag=(day-service).days, lines=len(codes),
                units=units, cents=int(billed*100),
                **{f"procedure_{k}": n for k, n in Counter(codes).items()})


def read(conn, window):
    rows = conn.execute(FEATURES, {"start": window.start, "end": window.end}).fetchall()
    labels = conn.execute("""
        SELECT id,initial='denied',decided FROM claims
        WHERE submitted BETWEEN %s AND %s AND decided<=%s AND initial IN ('denied','approved')
        ORDER BY submitted,id
    """, (window.start, window.end, window.freeze)).fetchall()
    ids = [r[0] for r in rows]
    if len(set(ids)) != window.size or ids != [r[0] for r in labels] or len(ids) != window.size:
        raise ValueError("Missing, duplicate or immature claims at label freeze")
    y = np.array([int(r[1]) for r in labels])
    if y.sum() != window.positives:
        raise ValueError("Initial decision control failed")
    return Batch(np.array(ids), np.array([r[1] for r in rows]), np.array([r[2] for r in rows]),
                 [features(*r[2:]) for r in rows], y, np.array([r[2] for r in labels]))
