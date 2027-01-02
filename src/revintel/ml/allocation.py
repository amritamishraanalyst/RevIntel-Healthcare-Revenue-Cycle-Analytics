"""Daily draft review. Each seed has its own daily budget."""
from collections import defaultdict

import numpy as np

from .metrics import counts
from .followup import labels

POLICIES = ("global", "minimum", "proportional", "hybrid")
SLOTS = (5, 10, 20)


def allocate(rows, scores, k, policy="global"):
    if policy not in POLICIES or k < 1 or len(rows) != len(scores) or not np.isfinite(scores).all():
        raise ValueError("Invalid ranking")
    if len({(r.seed, r.key) for r in rows}) != len(rows):
        raise ValueError("Duplicate claim")
    days = defaultdict(list)
    for i, r in enumerate(rows):
        days[r.seed, r.day].append(i)
    flags = np.zeros(len(rows), dtype=bool)
    for day in days.values():
        ranked = sorted(day, key=lambda i: (-scores[i], rows[i].key))
        groups = defaultdict(list)
        for i in ranked:
            groups[rows[i].unit].append(i)
        limit = min(k, len(day))
        if policy == "minimum":
            # If fewer slots than groups, compare the groups' leading candidates.
            chosen = {items[0] for items in list(groups.values())[:limit]}
        elif policy in ("proportional", "hybrid"):
            slots = limit if policy == "proportional" else limit // 2
            shares = {g: divmod(slots*len(items), len(day)) for g, items in groups.items()}
            extra = slots - sum(q for q, _ in shares.values())
            winners = set(sorted(groups, key=lambda g: (-shares[g][1], g))[:extra])
            chosen = {i for g, items in groups.items() for i in items[:shares[g][0]+(g in winners)]}
        else:
            chosen = set()
        for i in ranked:
            if len(chosen) == limit:
                break
            chosen.add(i)
        flags[list(chosen)] = True
    return flags


def coverage(rows, flags):
    y = labels(rows)
    units = np.array([r.unit for r in rows])
    report = counts(y, flags)
    report["units"] = {u: counts(y[units == u], flags[units == u]) for u in sorted(set(units))}
    report["worst"] = min((g["recall"] for g in report["units"].values()
                           if g["recall"] is not None), default=None)
    return report


def choose_policy(tables):
    floor = tables["global"]["tp"] * 95
    possible = [p for p, t in tables.items() if t["tp"]*100 >= floor]
    return min(possible, key=lambda p: (-tables[p]["worst"], -tables[p]["tp"], p))
