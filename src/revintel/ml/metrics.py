"""Pooled daily capacity metrics and probability diagnostics."""
import numpy as np
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix,
                             precision_recall_curve, roc_auc_score)


def ratio(n, d):
    return float(n / d) if d else None


def selected(batch, scores, capacity):
    if capacity < 1 or not np.isfinite(scores).all():
        raise ValueError("Invalid daily ranking")
    order = np.lexsort((batch.ids, -np.asarray(scores), batch.days))
    days = batch.days[order]
    index = np.arange(len(days))
    first = np.maximum.accumulate(np.where(np.r_[True, days[1:] != days[:-1]], index, 0))
    mask = np.zeros(len(days), dtype=bool)
    mask[order[index - first < capacity]] = True
    return mask


def counts(y, flag):
    tn, fp, fn, tp = confusion_matrix(y, flag, labels=[0, 1]).ravel().tolist()
    return dict(tn=tn, fp=fp, fn=fn, tp=tp, reviewed=tp+fp,
                precision=ratio(tp, tp+fp), recall=ratio(tp, tp+fn),
                f1=ratio(2*tp, 2*tp+fp+fn))


def threshold(y, scores):
    precision, recall, cuts = precision_recall_curve(y, scores)
    f1 = 2*precision*recall / np.maximum(precision+recall, 1e-15)
    return float(cuts[np.argmax(f1[:-1])])


def probability(y, scores):
    bins = []
    groups = np.minimum((scores*20).astype(int), 19)
    for g in np.unique(groups):
        keep = groups == g
        bins.append(dict(lower=float(g/20), n=int(keep.sum()),
                         predicted=float(scores[keep].mean()), observed=float(y[keep].mean())))
    return dict(roc=float(roc_auc_score(y, scores)), ap=float(average_precision_score(y, scores)),
                brier=float(brier_score_loss(y, scores)), reliability=bins)


def evaluate(batch, scores, cutoff, rule):
    y = batch.y
    result = probability(y, scores)
    result.update(cutoff=cutoff, classification=counts(y, scores >= cutoff), capacity={})
    for k in (5, 10, 20):
        table = counts(y, selected(batch, scores, k))
        baseline = counts(y, selected(batch, rule, k))
        table.update(lift=ratio(table["precision"], y.mean()),
                     rule_lift=ratio(table["precision"], baseline["precision"]))
        result["capacity"][k] = table
    return result
