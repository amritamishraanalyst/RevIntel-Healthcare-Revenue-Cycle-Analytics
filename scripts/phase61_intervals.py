"""Exploratory paired uncertainty using stored scores only. Never fit here."""
import csv
import json

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from scripts.phase61_audit import OUTPUT


def intervals(rows, draws=1000):
    # Shared multiplicities preserve paired predictions and the full daily batch.
    y = np.array([int(r["denied"]) for r in rows])
    days = [(r["seed"], r["day"]) for r in rows]
    rng = np.random.default_rng(6101)
    calendar = sorted(set(days))
    index = {d: i for i, d in enumerate(calendar)}
    lookup = np.array([index[d] for d in days])
    weights = np.zeros((draws, len(calendar)), dtype=int)
    for seed in sorted({s for s, _ in calendar}):
        cols = [i for i, (s, _) in enumerate(calendar) if s == seed]
        weights[:, cols] = rng.multinomial(len(cols), np.full(len(cols), 1/len(cols)), draws)
    results = []
    for model in ("forest", "GB-compact"):
        p = np.array([float(row[model]) for row in rows])
        # Pool equal scores at each threshold, giving half credit for ROC ties.
        _, groups = np.unique(-p, return_inverse=True)
        loss = (p-y)**2

        def summary(w):
            pos = np.bincount(groups, weights=w*y)
            neg = np.bincount(groups, weights=w*(1-y))
            tp, fp = pos.cumsum(), neg.cumsum()
            precision = np.divide(tp, tp+fp, where=(tp+fp)>0, out=np.zeros_like(tp))
            return [(neg*(tp-.5*pos)).sum()/(tp[-1]*fp[-1]),
                    (pos*precision).sum()/tp[-1], (w*loss).sum()/w.sum()]

        np.testing.assert_allclose(summary(np.ones(len(y))),
                                   [roc_auc_score(y, p), average_precision_score(y, p), loss.mean()])
        results.append(np.array([summary(w[lookup]) for w in weights]))
    return np.quantile(results[1]-results[0], [.025, .975], axis=0)


if __name__ == "__main__":
    with (OUTPUT/"phase61-scores.csv").open(encoding="utf8") as f:
        bounds = intervals(list(csv.DictReader(f)))
    print("Boost minus forest, exploratory paired day intervals for ROC, AP and Brier")
    print(json.dumps(bounds.tolist()))
