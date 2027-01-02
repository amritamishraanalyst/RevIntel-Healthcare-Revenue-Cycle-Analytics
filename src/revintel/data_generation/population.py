"""One fictional facility, calendar 2024-25 submission cohort. No identifying attributes."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP
from random import Random

START = date(2024, 1, 1)
END = date(2025, 12, 31)
# Label, volume weight, contract percent, denial points, typical posting lag.
PLANS = [
    ("Cedar", 42, 62, 6, 15), ("Elm", 28, 55, 10, 24),
    ("Birch", 19, 70, 8, 18), ("Oak", 11, 48, 13, 32),
]
# Administrative service categories, relative volumes, base charges and risk adjustments.
UNITS = [
    ("Outpatient", 38, 260, 0), ("Imaging", 23, 840, 3),
    ("Emergency", 18, 1450, 2), ("Surgery", 9, 5200, 6), ("Therapy", 12, 190, 1),
]
REASONS = ("Authorization", "Eligibility", "Documentation", "Coding")


@dataclass
class Delivery:
    seed: int
    tables: dict
    controls: list
    rejects: list
    expected_payments: tuple
    counts: dict


def usd(cents):
    return D(cents).scaleb(-2)


def cents(value):
    return value.quantize(D(".01"), rounding=ROUND_HALF_UP)


def denial_history(rows, rng, key, decision, cutoff=END):
    """Return the new approval date only for a completed successful appeal."""
    reasons = rng.sample(REASONS, 2 if rng.random() < .18 else 1)
    for j, reason in enumerate(reasons):
        rows["denials"].append((key * 10 + j, key, decision, reason))
    review = decision + timedelta(days=rng.randint(1, 6))
    filed = review + timedelta(days=rng.randint(1, 12))
    if review <= cutoff:
        rows["actions"].append((key * 10, key, review, "review"))
    if filed <= cutoff and rng.random() < .67:
        resolved = filed + timedelta(days=rng.randint(8, 42))
        outcome = "pending" if resolved > cutoff else rng.choices(
            ["overturned", "upheld"], [55, 45])[0]
        rows["appeals"].append((key, key * 10, filed, resolved
                                if outcome != "pending" else None, outcome))
        rows["actions"].append((key * 10 + 1, key, filed, "appeal"))
        if outcome == "overturned":
            return resolved

    return None


def payment_schedule(rng, due, eligible, lag, cutoff=END):
    cash = []
    remittance = due * rng.choices([100, 95, 80], [90, 7, 3])[0] / 100
    remittance = cents(remittance)
    posted = eligible + timedelta(days=max(1, int(rng.gammavariate(3, lag / 3))))
    split = rng.random() < .22
    part = cents(remittance / 2) if split else remittance
    cash.append((posted, part))
    if split:
        cash.append((posted + timedelta(days=7), remittance - part))
    if rng.random() < .04:
        cash.extend([(posted + timedelta(days=10), -part),
                     (posted + timedelta(days=17), part)])
    return [(day, amount) for day, amount in cash if day <= cutoff]


def generate(seed=42, size=50000, *, first_year=2024):
    """Keep the reporting default. Other calendars are for in-memory ML panels only."""
    start = date(first_year, 1, 1)
    cutoff = date(first_year+1, 12, 31)
    if size < 1:
        raise ValueError("positive size required")
    rng = Random(seed)
    rows = defaultdict(list)
    controls = []
    rows["payers"] = [(i, plan[0]) for i, plan in enumerate(PLANS)]
    rows["departments"] = [(i, unit[0]) for i, unit in enumerate(UNITS)]
    rows["patients"] = [(i, rng.choices(range(4), [p[1] for p in PLANS])[0])
                        for i in range(max(1, size * 3 // 5))]
    for dept, (_, _, base, _) in enumerate(UNITS):
        rows["providers"].extend((dept * 10 + j, dept) for j in range(6))
        rows["procedures"].extend((dept * 10 + j, dept, usd(base * pct))
                                  for j, pct in enumerate((100, 145, 45, 22)))
    prices = {code: price for code, _, price in rows["procedures"]}
    for plan, (_, _, rate, _, _) in enumerate(PLANS):
        for year in (first_year, first_year+1):
            rows["contracts"].append((year * 10 + plan, plan, date(year, 1, 1),
                                      date(year, 12, 31), rate + (year - first_year) * 2))

    days = [start + timedelta(days=i) for i in range((cutoff - start).days + 1)]
    weights = [(6 if day.weekday() < 5 else 2) * (12 if day.month in (1, 11, 12) else 10)
               for day in days]
    for key, submitted in enumerate(rng.choices(days, weights, k=size), 1):
        patient, payer = rng.choice(rows["patients"])
        _, _, rate, risk, lag = PLANS[payer]
        dept = rng.choices(range(5), [u[1] for u in UNITS])[0]
        provider = dept * 10 + rng.choices(range(6), [7, 6, 5, 4, 3, 2])[0]
        service = max(start, submitted - timedelta(days=rng.choices([1, 2, 4, 7], [4, 4, 2, 1])[0]))
        contract = service.year * 10 + payer
        percent = rate + 2 * (service.year - first_year)
        billed = allowed = D(0)
        n = rng.choices([1, 2, 3], [54, 33, 13])[0]
        for j in range(n):
            code = dept * 10 + (rng.choices([0, 1], [7, 3])[0] if not j else j + 1)
            units = rng.choices([1, 2, 3], [90, 8, 2])[0]
            charge = prices[code] * units
            fee = cents(charge * percent / 100)
            rows["lines"].append((key * 10 + j, key, code, units, charge, fee))
            billed += charge
            allowed += fee

        decision = submitted + timedelta(days=max(2, int(rng.gammavariate(3, lag / 6))))
        denied = rng.randrange(100) < risk + UNITS[dept][3] + n - 1 + (submitted.month == 1) * 3
        first = "pending" if decision > cutoff else "denied" if denied else "approved"
        current = first
        eligible = decision
        if first == "denied":
            overturned = denial_history(rows, rng, key, decision, cutoff)
            if overturned:
                current = "approved"
                eligible = overturned

        patient_due = confirmed = None
        cash = []
        if current == "approved":
            confirmed = allowed
            patient_due = cents(allowed * rng.choices([0, 10, 20, 30], [2, 3, 4, 1])[0] / 100)
            due = confirmed - patient_due
            cash = payment_schedule(rng, due, eligible, lag, cutoff)
        rows["claims"].append((key, patient, provider, contract, service, submitted,
                               decision if first != "pending" else None, first, current,
                               billed, confirmed, allowed if current == "denied" else None, patient_due))
        for j, (day, amount) in enumerate(cash):
            rows["payments"].append((key * 10 + j, key, day, amount))
        net = sum((a for _, a in cash), D(0))
        reversals = sum((a for _, a in cash if a < 0), D(0))
        controls.append((key, billed, allowed, confirmed, allowed if current == "denied" else None,
                         patient_due, len(cash), net, reversals))

    # Separate fault population. Reject every ambiguous occurrence without selecting a winner.
    faults = [
        ((-1, None, cutoff, D("10")), "missing field"),
        ((-2, size + 1, cutoff, D("20")), "unknown claim"),
        ((-3, 1, start - timedelta(days=1), D("30")), "chronology"),
        ((-4, 1, cutoff, D("0")), "invalid amount"),
        ((-5, 1, cutoff, D("40")), "duplicate"),
        ((-5, 1, cutoff, D("40")), "duplicate"),
        ((-6, 1, cutoff, D("50")), "conflict"),
        ((-6, 1, cutoff, D("60")), "conflict"),
    ]
    expected_payments = tuple(rows["payments"])
    rows["payments"].extend(record for record, _ in faults)
    for table in ("denials", "appeals", "actions"):
        rows.setdefault(table, [])
    return Delivery(seed, dict(rows), controls, [(*record, reason) for record, reason in faults],
                    expected_payments, {name: len(records) for name, records in rows.items()})
