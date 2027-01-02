"""One locked comparison. Store aggregate diagnostics and local scores for SQL review."""
import csv
from itertools import groupby

import numpy as np
from sklearn.metrics import average_precision_score, precision_recall_curve

from src.revintel.ml.allocation import POLICIES, SLOTS, allocate, coverage
from src.revintel.ml.followup import design, labels
from src.revintel.ml.metrics import counts, probability, ratio
from src.revintel.ml.models import logits
from src.revintel.ml.selection import mode_for


def classification(y, p, cut):
    c = counts(y, p >= cut)
    return dict(c, accuracy=(c["tp"] + c["tn"])/len(y))


def groups(rows, y, p, flag):
    result = {}
    fields = dict(department=[r.unit for r in rows], payer=[r.x["payer"] for r in rows],
                  month=[str(r.day)[:7] for r in rows],
                  patient=["repeat" if r.extra["prior_visits"] else "new" for r in rows],
                  seed=[str(r.seed) for r in rows])
    for field, values in fields.items():
        result[field] = {}
        for v in sorted(set(values)):
            mask = np.array(values) == v
            t = y[mask]
            score = p[mask]
            stats = probability(t, score) if len(set(t)) == 2 else {}
            result[field][v] = dict(n=len(t), rate=float(t.mean()), predicted=float(score.mean()),
                                    **stats, **counts(t, flag[mask]))
    return result


def paired(rows, y, left, right):
    rng = np.random.default_rng(6101)
    delta = y*(left.astype(int) - right.astype(int))
    days = {}
    for (seed, day), block in groupby(range(len(rows)), key=lambda i: (rows[i].seed, rows[i].day)):
        days.setdefault(seed, []).append(int(delta[list(block)].sum()))
    draws = np.zeros(2000)
    for values in days.values():
        draws += rng.choice(values, (len(draws), len(values))).sum(axis=1)
    return dict(delta=int(delta.sum()), interval=np.quantile(draws, [.025, .975]).tolist(),
                seeds={s: sum(v) for s, v in days.items()})


def explain(model, x, y, p):
    if model.name in ("naive", "rule"):
        return {}
    matrix = model.model[0].transform(x)
    names = model.model[0].get_feature_names_out().tolist()
    groups = {}
    for i, col in enumerate(names):
        key = col.split("=")[0]
        if key.startswith("procedure_"):
            key = "procedures"
        if key.startswith("past_") or key == "prior_visits":
            key = "history"
        groups.setdefault(key, []).append(i)
    out = {}
    if model.name == "logistic":
        out["standardized"] = dict(zip(names, model.model[-1].coef_[0].tolist()))
    base = average_precision_score(y, p)
    rng = np.random.default_rng(127)
    drops = {}
    for key, cols in groups.items():
        values = []
        for _ in range(3):
            changed = matrix.copy()
            changed[:, cols] = matrix[rng.permutation(len(y))][:, cols]
            raw = model.model[1:].predict_proba(changed)[:, 1]
            if model.calibration is not None:
                raw = model.calibration.predict_proba(logits(raw))[:, 1]
            values.append(base-average_precision_score(y, raw))
        drops[key] = float(np.mean(values))
    return dict(out, permutation=drops)


def evaluate(models, rows, plan, directory):
    y = labels(rows)
    scores = {n: m.score(design(rows, mode_for(n))) for n, m in models.items()}
    with (directory/"phase61-scores.csv").open("x", newline="", encoding="utf8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["seed", "claim", "day", "unit", "decided", "denied", *models])
        for i, r in enumerate(rows):
            writer.writerow([r.seed, r.key, r.day, r.unit, r.decided, y[i], *(v[i] for v in scores.values())])
    result = {}
    reference = allocate(rows, scores["forest"], 10)
    rule = {k: counts(y, allocate(rows, scores["charge"], k)) for k in SLOTS}
    for n, model in models.items():
        p = scores[n]
        main = allocate(rows, p, 10)
        policies = {}
        for policy in POLICIES:
            table = {}
            for k in SLOTS:
                chosen = allocate(rows, p, k, policy)
                stats = coverage(rows, chosen)
                stats["rule_lift"] = ratio(stats["precision"], rule[k]["precision"])
                stats["prevalence_lift"] = ratio(stats["precision"], y.mean())
                if k == 10:
                    stats["vs_global"] = paired(rows, y, chosen, main)
                table[k] = stats
            policies[policy] = table
        precision, recall, _ = precision_recall_curve(y, p)
        idx = np.unique(np.linspace(0, len(precision)-1, 400).astype(int))
        result[n] = dict(**probability(y, p), cutoff=model.cutoff,
                         classification=classification(y, p, model.cutoff),
                         sensitivity={c: classification(y, p, c) for c in (.10, .15, .20, .50)},
                         curve=list(zip(recall[idx].tolist(), precision[idx].tolist())),
                         groups=groups(rows, y, p, main), policies=policies,
                         vs_forest=paired(rows, y, main, reference),
                         explanation=explain(model, design(rows, mode_for(n)), y, p))
    selection = plan["selection"]
    new = result[selection["challenger"]]
    diff = new["vs_forest"]
    switch = (selection["proposed"] != "forest" and diff["interval"][0] > 0
              and min(diff["seeds"].values()) >= 0 and new["ap"] >= result["forest"]["ap"]
              and new["brier"] <= result["forest"]["brier"])
    return dict(n=len(y), positives=int(y.sum()), selection=selection,
                retain_original=bool(not switch), results=result)
