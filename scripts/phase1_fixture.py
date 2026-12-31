"""Synthetic source snapshot, not expected results. Amounts are exact USD."""
from datetime import date
from decimal import Decimal as D

BATCH = "march-2026-acceptance"
SUBMITTED = date(2026, 3, 2)
POSTED = date(2026, 3, 20)

CLAIMS = (
    ("C01", BATCH, SUBMITTED, "Approved", "Approved", D("8000"), None, D("500")),
    ("C02", BATCH, SUBMITTED, "Approved", "Approved", D("1000"), None, D("100")),
    ("C03", BATCH, SUBMITTED, "Denied", "Denied", None, D("600"), D("0")),
    ("C04", BATCH, SUBMITTED, "Pending", "Pending", None, None, None),
    ("C05", BATCH, SUBMITTED, "Approved", "Approved", D("500"), None, D("50")),
)
DENIALS = (
    ("D01", BATCH, "C03", "Missing authorization", date(2026, 4, 3), "Open"),
)
PAYMENTS = (
    ("P01", BATCH, "C01", POSTED, D("4000")),
    ("P02", BATCH, "C01", POSTED, D("2500")),
    ("P03", BATCH, "C02", POSTED, D("900")),
    ("P04", BATCH, "C05", POSTED, D("500")),
    ("P05", BATCH, "C05", date(2026, 3, 21), D("-50")),
    ("P06", BATCH, "C99", POSTED, D("75")),
)
