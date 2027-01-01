"""Expand training history for calibration, then lock choices on validation."""
from dataclasses import dataclass
from datetime import date
from itertools import product

import numpy as np
from scipy.special import logit
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .metrics import evaluate, threshold

SEED = 127
GRID = {
    "logistic": [dict(C=c, class_weight=w) for c, w in product((.001, .1), (None, "balanced"))],
    "forest": [dict(max_depth=d, min_samples_leaf=m, class_weight=w)
               for d, m, w in product((5, 10), (30, 120), (None, "balanced"))],
}


def estimator(name, params):
    vector = DictVectorizer(sparse=False)
    if name == "logistic":
        return make_pipeline(vector, StandardScaler(),
                             LogisticRegression(**params, max_iter=500, random_state=SEED))
    return make_pipeline(vector, RandomForestClassifier(**params, n_estimators=64,
                                                        n_jobs=1, random_state=SEED))


def logits(p):
    return logit(np.clip(p, 1e-7, 1-1e-7)).reshape(-1, 1)


def folds(train):
    for end, start, stop in [(4, 7, 9), (7, 10, 12)]:
        first = date(2024, start, 1)
        fit = np.array([d.month <= end for d in train.days]) & (train.decided < first)
        predict = np.array([start <= d.month <= stop for d in train.days])
        yield np.flatnonzero(fit), np.flatnonzero(predict)


def calibrate(train, name, params):
    predictions, outcomes = [], []
    for fit, predict in folds(train):
        model = estimator(name, params).fit([train.x[i] for i in fit], train.y[fit])
        predictions.extend(model.predict_proba([train.x[i] for i in predict])[:, 1])
        outcomes.extend(train.y[predict])
    return LogisticRegression(C=1000, max_iter=500).fit(logits(predictions), outcomes)


@dataclass
class Predictor:
    name: str
    model: object
    cutoff: float
    calibration: object = None

    def score(self, x):
        if self.name == "naive":
            return np.full(len(x), self.model)
        if self.name == "rule":
            q, low, high = self.model
            return np.array([high if row["cents"] >= q else low for row in x])
        raw = self.model.predict_proba(x)[:, 1]
        if self.calibration is None:
            return raw
        return self.calibration.predict_proba(logits(raw))[:, 1]


def criterion(metrics):
    return (metrics["capacity"][10]["tp"], -metrics["brier"], metrics["ap"])


def tune(train, valid):
    charges = np.array([r["cents"] for r in train.x])
    q = int(np.quantile(charges, .75, method="inverted_cdf"))
    high = charges >= q
    rates = (q, float(train.y[~high].mean()), float(train.y[high].mean()))
    if rates[1] >= rates[2]:
        raise ValueError("High-charge rule lacks training support")
    models = {"naive": Predictor("naive", float(train.y.mean()), .5),
              "rule": Predictor("rule", rates, rates[2])}
    baseline = models["rule"].score(valid.x)
    validation = {n: evaluate(valid, m.score(valid.x), m.cutoff, baseline)
                  for n, m in models.items()}
    trials = []
    for name, grid in GRID.items():
        for params in grid:
            fitted = estimator(name, params).fit(train.x, train.y)
            calibration = calibrate(train, name, params)
            for mapping in (None, calibration):
                candidate = Predictor(name, fitted, .5, mapping)
                scores = candidate.score(valid.x)
                candidate.cutoff = threshold(valid.y, scores)
                stats = evaluate(valid, scores, candidate.cutoff, baseline)
                settings = dict(params=params, calibrated=mapping is not None)
                trials.append(dict(name=name, **settings, metrics=stats))
                if name not in validation or criterion(stats) > criterion(validation[name]):
                    models[name] = candidate
                    validation[name] = {**stats, **settings}
    winner = max(validation, key=lambda n: criterion(validation[n]))
    return models, dict(validation=validation, trials=trials, winner=winner, rule_rates=rates)
