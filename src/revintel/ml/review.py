"""Post-selection diagnostics. No fitting or reselection."""
import numpy as np
from sklearn.metrics import average_precision_score

from .metrics import counts, evaluate, selected
from .models import SEED


def slices(train, test, scores):
    picked = selected(test, scores, 10)
    groups = {key: np.array([r[key] for r in test.x])
              for key in ("payer", "department", "month")}
    groups["seen_patient"] = np.isin(test.patients, train.patients)
    results = {}
    for field, values in groups.items():
        for v in np.unique(values):
            mask = values == v
            results[f"{field}/{v}"] = dict(n=int(mask.sum()), rate=float(test.y[mask].mean()),
                                          predicted=float(scores[mask].mean()),
                                          **counts(test.y[mask], picked[mask]))
    return results


def importance(model, test, scores):
    # Permute the entire procedure mix together, preserving its internal counts.
    rng = np.random.default_rng(SEED)
    base = average_precision_score(test.y, scores)
    result = {}
    for key in ("payer", "department", "month", "weekday", "lag", "lines", "units", "cents",
                "procedures"):
        drops = []
        for _ in range(5):
            changed = []
            for row, j in zip(test.x, rng.permutation(len(test.x))):
                donor = test.x[j]
                if key == "procedures":
                    item = {k: v for k, v in row.items() if not k.startswith("procedure_")}
                    item.update({k: v for k, v in donor.items() if k.startswith("procedure_")})
                else:
                    item = {**row, key: donor[key]}
                changed.append(item)
            drops.append(base - average_precision_score(test.y, model.score(changed)))
        result[key] = dict(mean=float(np.mean(drops)), sd=float(np.std(drops)))
    return result


def review(train, test, models, winner):
    scores = {n: m.score(test.x) for n, m in models.items()}
    stats = {n: evaluate(test, scores[n], m.cutoff, scores["rule"]) for n, m in models.items()}
    logistic = models["logistic"].model
    coef = dict(zip(logistic[0].get_feature_names_out().tolist(), logistic[-1].coef_.ravel().tolist()))
    return dict(test=stats, groups=slices(train, test, scores[winner]),
                standardized_coefficients=coef,
                permutation_ap=importance(models[winner], test, scores[winner])), scores
