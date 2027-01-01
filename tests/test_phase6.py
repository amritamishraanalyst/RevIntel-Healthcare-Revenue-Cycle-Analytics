"""Independent PostgreSQL source, no persisted rows or fitted models."""
from dataclasses import replace
from datetime import date
from decimal import Decimal
from uuid import uuid4

import numpy as np
from psycopg import sql
import pytest
from threadpoolctl import threadpool_limits

from scripts.phase1 import connect
from scripts.phase6 import run
from src.revintel.data_generation.population import generate
from src.revintel.etl.pipeline import ingest
from src.revintel.ml.metrics import counts, selected
from src.revintel.ml.models import estimator, folds, criterion
from src.revintel.ml.source import TRAIN, VALID, TEST, read, features, Batch


@pytest.fixture(scope="module")
def db():
    with connect() as conn, threadpool_limits(1):
        conn.autocommit = True
        with conn.transaction(force_rollback=True):
            schema = "phase2_" + uuid4().hex
            ingest(conn, generate(), schema)
            conn.execute(sql.SQL("SET LOCAL search_path TO {}, pg_temp").format(sql.Identifier(schema)))
            yield conn


def test_splits_and_expanding_calibration(db):
    train, valid, test = [read(db, w) for w in (TRAIN, VALID, TEST)]
    assert max(train.decided) < min(valid.days) <= max(valid.decided) < min(test.days)
    assert len(set(train.ids) | set(valid.ids) | set(test.ids)) == 36892
    assert db.execute("""
        SELECT count(*) FILTER (WHERE initial='pending'),
               count(*) FILTER (WHERE initial='denied' AND status='approved'),
               count(*) FILTER (WHERE submitted>='2025-11-01')
        FROM claims
    """).fetchone() == (790, 1889, 4856)
    for fit, predict in folds(train):
        assert max(train.decided[fit]) < min(train.days[predict])
    with pytest.raises(ValueError, match="immature"):
        read(db, replace(VALID, freeze=VALID.end))


def test_future_information_never_becomes_a_feature(db):
    original = read(db, VALID)
    with db.transaction(force_rollback=True):
        db.execute("UPDATE claims SET confirmed=confirmed+10 WHERE status='approved'")
        db.execute("UPDATE lines SET fee=fee+1")
        db.execute("UPDATE payments SET amount=amount*2")
        db.execute("UPDATE denials SET occurred=occurred+1")
        db.execute("UPDATE appeals SET outcome='pending', resolved=NULL")
        assert read(db, VALID).x == original.x
    for row in original.x:
        assert all(k in {"cents","payer","department","month","weekday","lines","lag","units"}
                   or k.startswith("procedure_") for k in row)


def test_exact_charges_and_unseen_categories():
    d = date(2024, 1, 1)
    args = (d, d, "A", "D", Decimal("10.10"))
    x = features(*args, Decimal("10.10"), 2, [1, 1])
    assert x["cents"] == 1010 and x["procedure_1"] == 2
    with pytest.raises(ValueError):
        features(*args, Decimal("10.11"), 2, [1, 1])
    with pytest.raises(ValueError):
        features(*args, Decimal("10.10"), 0, [])
    model = estimator("logistic", {}).fit([x, dict(x, payer="B")], [0, 1])
    assert np.isfinite(model.predict_proba([dict(x, payer="new", procedure_21=1)])).all()
    assert "payer=new" not in model[0].vocabulary_


def test_capacity_ties_small_days_and_nulls():
    b = Batch(np.array([9, 3, 4, 2]), None, np.array([2, 1, 1, 1]), [], None, None)
    p = np.array([.1, .4, .5, .4])
    assert selected(b, p, 2).tolist() == [True, False, True, True]
    assert selected(b, p, 10).all()
    assert counts([0, 0], [False, False])["precision"] is None
    assert counts([0, 0], [False, False])["recall"] is None
    with pytest.raises(ValueError):
        selected(b, p, 0)


def test_validation_only_cannot_read_test(monkeypatch, db):
    from scripts import phase6
    windows = []

    def guard(conn, window):
        windows.append(window)
        assert window in (TRAIN, VALID)
        return read(conn, window)

    monkeypatch.setattr(phase6, "read", guard)
    monkeypatch.setattr(phase6, "tune", lambda *_: ({}, {}))
    report, output = run(db, validation_only=True)
    assert windows == [TRAIN, VALID] and output is None and "test" not in report


def test_rebuilt_snapshot_selection_and_daily_results(db):
    report, (test, scores) = run(db)
    validation = report["validation"]
    assert report["winner"] == max(validation, key=lambda n: criterion(validation[n])) == "forest"
    assert report["rule_rates"][0] == 159600
    assert len(report["trials"]) == 24
    assert validation["forest"]["capacity"][10]["tp"] == 197
    assert validation["logistic"]["capacity"][10]["tp"] == 195
    assert set(scores) == {"naive", "rule", "logistic", "forest"}
    expected = {"naive": [26, 57, 112], "rule": [33, 67, 124],
                "logistic": [44, 85, 160], "forest": [47, 85, 152]}
    for name, values in scores.items():
        assert np.all((0 <= values) & (values <= 1))
        result = report["test"][name]
        assert sum(b["n"] for b in result["reliability"]) == TEST.size
        assert [result["capacity"][k]["tp"] for k in (5, 10, 20)] == expected[name]
        for k in (5, 10, 20):
            flags = selected(test, values, k)
            assert all(flags[test.days == d].sum() == min(k, sum(test.days == d)) for d in set(test.days))
            row = result["capacity"][k]
            assert row["tp"] + row["fn"] == TEST.positives
            assert row["tp"] + row["fp"] == {5: 305, 10: 610, 20: 1208}[k]
            assert row["tp"] == int(test.y[flags].sum())
