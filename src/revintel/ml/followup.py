"""Independent in-memory panels. Only draft fields and time-eligible histories."""
from collections import Counter
from dataclasses import dataclass
from datetime import date
from heapq import heappop, heappush
from itertools import groupby

import numpy as np

from ..data_generation.population import generate
from .source import features

DEV = 6101
FINAL = (7101, 7102)
# Last fit day, first/last assessment day and label freeze.
WINDOWS = (
    (date(2026, 6, 30), date(2026, 10, 1), date(2026, 12, 31), date(2027, 3, 31)),
    (date(2026, 12, 31), date(2027, 4, 1), date(2027, 6, 30), date(2027, 9, 30)),
)


@dataclass
class Draft:
    seed: int
    key: int
    day: date
    patient: int
    provider: int
    x: dict
    extra: dict
    decided: date | None
    initial: str

    @property
    def unit(self):
        return self.x["department"]


def history(rows):
    """Rows sorted by day. Apply earlier decisions only, never same-day labels."""
    pending, submissions = [], Counter()
    n, denied = Counter(), Counter()
    for day, block in groupby(rows, lambda r: r.day):
        while pending and pending[0][0] < day:
            _, _, keys, positive = heappop(pending)
            for k in keys:
                n[k] += 1
                denied[k] += positive
        prior = (denied["all"] + 1) / (n["all"] + 2) if n["all"] >= 50 else None
        group = list(block)
        for r in group:
            keys = (("payer", r.x["payer"]), ("unit", r.unit), ("provider", r.provider))
            r.extra["prior_visits"] = submissions[r.patient]
            for k in keys:
                if prior is not None and n[k] >= 30:
                    r.extra["past_" + k[0]] = (denied[k] - n[k]*prior) / (n[k]+100)
            if r.decided and r.initial in ("denied", "approved"):
                heappush(pending, (r.decided, r.key, (*keys, "all"), int(r.initial == "denied")))
        submissions.update(r.patient for r in group)


def panel(seed, first_year, size=50000):
    data = generate(seed, size, first_year=first_year).tables
    payer = dict(data["payers"])
    plans = {k: payer[p] for k, p, *_ in data["contracts"]}
    units = dict(data["departments"])
    departments = {k: units[u] for k, u in data["providers"]}
    lines = {}
    for _, key, code, qty, charge, _ in data["lines"]:
        lines.setdefault(key, []).append((code, qty, charge))
    rows = []
    for key, patient, provider, contract, service, day, decided, initial, _, billed, *_ in data["claims"]:
        codes, quantities, charges = zip(*lines[key])
        x = features(day, service, plans[contract], departments[provider], billed,
                     sum(charges), sum(quantities), codes)
        extra = dict(bundle="/".join(map(str, sorted(codes))),
                     charge_range=int((max(charges)-min(charges))*100),
                     max_units=max(quantities), pair=x["payer"] + "/" + x["department"])
        rows.append(Draft(seed, key, day, patient, provider, x, extra, decided, initial))
    rows.sort(key=lambda r: (r.day, r.key))
    history(rows)
    return rows


def mature(rows, start, end, freeze):
    cohort = [r for r in rows if start <= r.day <= end]
    if not cohort or any(r.decided is None or not r.day <= r.decided <= freeze
                         or r.initial not in ("approved", "denied") for r in cohort):
        raise ValueError("Incomplete follow-up")
    if len({(r.seed, r.key) for r in cohort}) != len(cohort):
        raise ValueError("Duplicate claim")
    return cohort


def labels(rows):
    return np.array([int(r.initial == "denied") for r in rows])


def design(rows, mode):
    if mode == "draft":
        return [r.x for r in rows]
    if mode == "compact":
        return [{k: v for k, v in r.x.items() if not k.startswith("procedure_")} for r in rows]
    if mode not in ("history", "complexity", "all"):
        raise ValueError(mode)
    return [{**r.x, **{k: v for k, v in r.extra.items() if mode == "all" or
                       (mode == "history") == k.startswith(("past_", "prior_"))}} for r in rows]
