"""Small fixtures only. No generation or tuning against locked final seeds."""
from copy import deepcopy
from datetime import date, timedelta
import json

import numpy as np
import pytest

from threadpoolctl import threadpool_limits

from scripts.phase61 import ROOT, verify
from src.revintel.ml.followup import (DEV, FINAL, WINDOWS, Draft, design, history,
                                       mature, panel)
from src.revintel.ml.allocation import POLICIES, allocate, choose_policy
from src.revintel.ml.selection import fit_pair, select

DAY = date(2026, 1, 1)


def row(i, day=0, delay=2, unit="A", denied=True):
    return Draft(DEV, i, DAY+timedelta(days=day), 1, 2,
                 {"payer": "plan", "department": unit}, {},
                 DAY+timedelta(days=day+delay), "denied" if denied else "approved")


def test_history_cutoffs_and_future_invariance():
    base = [row(i, denied=i < 30, unit="A" if i < 30 else "B") for i in range(60)]
    rows = base + [row(61, 2), row(62, 3), row(63, 3)]
    history(rows)
    assert "past_unit" not in rows[60].extra
    assert rows[61].extra["past_unit"] == pytest.approx(15/130)
    assert rows[61].extra["prior_visits"] == rows[62].extra["prior_visits"] == 61
    assert rows[0].extra["prior_visits"] == 0
    changed = deepcopy(rows)
    for r in changed:
        r.extra = {}
    changed[60].initial = "approved"
    history(changed)
    assert design(changed, "all") == design(rows, "all")


def test_low_support_and_maturity():
    rows = [row(i, unit="A" if i < 29 else "B") for i in range(60)] + [row(61, 3)]
    history(rows)
    assert "past_unit" not in rows[-1].extra
    assert mature(rows, DAY, DAY, DAY+timedelta(days=2)) == rows[:-1]
    with pytest.raises(ValueError, match="Incomplete"):
        mature(rows, DAY, DAY, DAY)
    with pytest.raises(ValueError, match="Duplicate"):
        mature(rows+rows, DAY, DAY, DAY+timedelta(days=4))


def test_panel_isolation_and_reproducibility():
    assert DEV not in FINAL and 42 not in FINAL and len(set(FINAL)) == 2
    assert WINDOWS[0][3] < WINDOWS[1][1] and WINDOWS[1][3] < date(2028, 1, 1)
    rows = panel(DEV, 2026, 500)
    assert rows == panel(DEV, 2026, 500)
    assert all(2026 <= r.day.year <= 2027 for r in rows)
    for x in design(rows, "all"):
        assert set(x) <= {"payer", "department", "month", "weekday", "lag", "lines", "units",
                          "cents", "prior_visits", "past_unit", "past_provider", "past_payer",
                          "bundle", "pair", "max_units", "charge_range"} | {
                              k for k in x if k.startswith("procedure_")}


@pytest.mark.parametrize("policy", POLICIES)
@pytest.mark.parametrize("capacity", [5, 10, 20])
def test_allocation(policy, capacity):
    rows = [row(i, unit="A" if i < 18 else "B") for i in range(19)] + [row(20, 1)]
    scores = np.ones(len(rows))
    mask = allocate(rows, scores, capacity, policy)
    assert mask[-1] and mask.sum() == min(19, capacity)+1
    assert np.array_equal(mask, allocate(rows[::-1], scores, capacity, policy)[::-1])
    assert mask[0]
    if policy == "minimum":
        assert mask[18]
    with pytest.raises(ValueError, match="Duplicate"):
        allocate(rows*2, np.ones(len(rows)*2), capacity, policy)


def test_proportional_rounding_and_hybrid_fill():
    rows = [row(i, unit="B" if i < 5 else "A") for i in range(10)]
    p = np.arange(10, 0, -1)
    assert np.flatnonzero(allocate(rows, p, 5, "proportional")).tolist() == [0, 1, 5, 6, 7]
    assert np.flatnonzero(allocate(rows, p, 5, "hybrid")).tolist() == [0, 1, 2, 3, 5]
    assert not allocate([], [], 5).any()


def test_selection_safeguards_and_policy():
    stats = {k: dict(hits=100, brier=.10, ap=.12) for k in
             ("forest", "prevalence", "LR-test", "RF-test", "GB-test")}
    stats["GB-test"].update(hits=120, brier=.11)
    assert select(stats)["proposed"] == "forest"
    stats["LR-test"]["hits"] = 101
    assert select(stats)["proposed"] == "LR-test"
    assert choose_policy(dict(global_dummy=dict(tp=94, worst=.4), hybrid=dict(tp=95, worst=.2),
                              **{"global": dict(tp=100, worst=.1)})) == "hybrid"


def test_selection_lock_rejects_changes():
    frozen = json.loads((ROOT/"docs/phase61-lock.json").read_text())
    frozen["selection"]["proposed"] = "changed"
    frozen["validation"] = {k: {"cutoff": v} for k, v in frozen["thresholds"].items()}
    with pytest.raises(ValueError):
        verify(frozen)


def test_unseen_category_and_seeded_boost():
    train = [r for r in panel(DEV, 2026, 3000) if r.day <= WINDOWS[0][0]]
    x = [dict(design(train, "compact")[0], payer="unseen")]
    with threadpool_limits(1):
        a, _ = fit_pair("GB-compact", train)
        b, _ = fit_pair("GB-compact", train)
        assert np.array_equal(a.score(x), b.score(x))


def test_sql_rebuild_of_allocations():
    from scripts.phase1 import connect
    from scripts.phase61_audit import QUERY_FILE
    from src.revintel.ml.allocation import coverage

    rows = [row(i, unit="ABCDE"[i % 5], denied=i % 3 == 0) for i in range(31)]
    p = [i % 4 for i in range(31)]
    with connect() as conn, conn.transaction(force_rollback=True):
        conn.execute("""CREATE TEMP TABLE predictions(model text,seed int,id int,day date,
                        unit text,y int,score numeric) ON COMMIT DROP""")
        with conn.cursor().copy("COPY pg_temp.predictions FROM STDIN") as stream:
            for r, value in zip(rows, p):
                stream.write_row(("demo", r.seed, r.key, r.day, r.unit, int(r.initial=="denied"), value))
        data = conn.execute(QUERY_FILE.read_text(encoding="utf8")).fetchall()
        assert len(data) == 60
        for _, k, policy, unit, reviewed, hits, positives in data:
            g = coverage(rows, allocate(rows, p, k, policy))["units"][unit]
            assert (reviewed, hits or 0, positives) == (g["reviewed"], g["tp"], g["tp"]+g["fn"])
