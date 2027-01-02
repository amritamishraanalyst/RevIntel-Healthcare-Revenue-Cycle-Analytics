"""Training and forward validation. This module never requests a final panel."""
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from .allocation import POLICIES, allocate, choose_policy, coverage
from .followup import DEV, WINDOWS, design, labels, mature, panel
from .metrics import probability, threshold
from .models import Predictor, SEED, estimator, logits
from .source import TRAIN, read

FOREST = dict(max_depth=10, min_samples_leaf=120, class_weight=None)
LR = dict(C=.001, class_weight=None)
GRID = {
    **{"LR-" + mode: ("logistic", mode, LR)
       for mode in ("draft", "compact", "complexity", "history", "all")},
    "LR-shrink": ("logistic", "compact", dict(C=.0001)),
    "LR-balanced": ("logistic", "compact", dict(C=.001, class_weight="balanced")),
    "RF-refit": ("forest", "draft", FOREST),
    "RF-shallow": ("forest", "compact", dict(max_depth=5, min_samples_leaf=80)),
    "RF-history": ("forest", "history", dict(max_depth=7, min_samples_leaf=120)),
    "GB-compact": ("boost", "compact", dict(max_leaf_nodes=5, l2_regularization=8)),
    "GB-all": ("boost", "all", dict(max_leaf_nodes=9, l2_regularization=20)),
}
ORIGINAL = ("prevalence", "charge", "logistic", "forest")


def baseline(conn):
    b = read(conn, TRAIN)
    amounts = np.array([x["cents"] for x in b.x])
    q = int(np.quantile(amounts, .75, method="inverted_cdf"))
    high = amounts >= q
    rates = (q, float(b.y[~high].mean()), float(b.y[high].mean()))
    return {
        "prevalence": Predictor("naive", float(b.y.mean()), .5),
        "charge": Predictor("rule", rates, rates[-1]),
        "logistic": Predictor("logistic", estimator("logistic", LR).fit(b.x, b.y), .09975651664111046),
        "forest": Predictor("forest", estimator("forest", FOREST).fit(b.x, b.y), .10499343088199756),
    }


def fit_pair(name, train):
    kind, mode, params = GRID[name]

    def fit(rows):
        if kind == "boost":
            model = make_pipeline(DictVectorizer(sparse=False), HistGradientBoostingClassifier(
                max_iter=60, learning_rate=.06, early_stopping=False, random_state=SEED, **params))
        else:
            model = estimator(kind, params)
        return model.fit(design(rows, mode), labels(rows))

    # Last two months for calibration. Mature data only, with a two-month gap.
    month = max(r.day for r in train).month
    start = date(2026, month-1, 1)
    earlier = [r for r in train if r.day.month <= month-4 and r.decided < start]
    later = [r for r in train if r.day >= start]
    probs = fit(earlier).predict_proba(design(later, mode))[:, 1]
    mapping = LogisticRegression(C=1000, max_iter=500).fit(logits(probs), labels(later))
    full = fit(train)
    return Predictor(kind, full, .5), Predictor(kind, full, .5, mapping)


def mode_for(name):
    return "draft" if name in ORIGINAL else GRID[name.split(":")[0]][1]


def select(stats):
    def qualifies(n):
        return (stats[n]["brier"] <= stats["prevalence"]["brier"]
                and stats[n]["ap"] >= stats["forest"]["ap"])

    def best(names):
        return min(names, key=lambda n: (not qualifies(n), -stats[n]["hits"], stats[n]["brier"],
                                         -stats[n]["ap"], n))

    new = [n for n in stats if n not in ORIGINAL]
    challenger = best(new)
    switch = qualifies(challenger) and stats[challenger]["hits"] > stats["forest"]["hits"]
    return dict(challenger=challenger, proposed=challenger if switch else "forest",
                families=[best([n for n in new if n.startswith(f)]) for f in ("LR-", "RF-", "GB-")])


def develop(original):
    source = panel(DEV, 2026)
    pool, scores = [], defaultdict(list)
    for last, start, end, freeze in WINDOWS:
        train = mature(source, date(2026, 1, 1), last, start-timedelta(days=1))
        check = mature(source, start, end, freeze)
        pool.extend(check)
        for name, model in original.items():
            scores[name].extend(model.score(design(check, "draft")))
        for name in GRID:
            x = design(check, mode_for(name))
            for suffix, fitted in zip(("", ":sigmoid"), fit_pair(name, train)):
                scores[name+suffix].extend(fitted.score(x))
    y = labels(pool)
    stats = {}
    for n, values in scores.items():
        p = np.array(values)
        cutoff = original[n].cutoff if n in original else threshold(y, p)
        stats[n] = dict(**probability(y, p), hits=int(y[allocate(pool, p, 10)].sum()), cutoff=cutoff)
    lock = select(stats)
    tables = {}
    for n in sorted(set(ORIGINAL) | set(lock["families"]) | {"RF-refit"}):
        tables[n] = {policy: coverage(pool, allocate(pool, scores[n], 10, policy))
                     for policy in POLICIES}
    lock["policies"] = {n: choose_policy(t) for n, t in tables.items()}
    return dict(selection=lock, validation=stats, policies=tables, n=len(pool), positives=int(y.sum()))


def refit(original, plan):
    models = dict(original)
    last, start, _, _ = WINDOWS[-1]
    train = mature(panel(DEV, 2026), date(2026, 1, 1), last, start-timedelta(days=1))
    for name in plan["selection"]["policies"]:
        if name not in original:
            pair = fit_pair(name.split(":")[0], train)
            model = pair[int(name.endswith(":sigmoid"))]
            model.cutoff = plan["validation"][name]["cutoff"]
            models[name] = model
    return models
