# Model card | Initial denial screening

**Decision:** Evaluate draft ranking offline. Do not automate holds or deny care. This model has no clinical purpose. It was built for one fictional hospital using synthetic claims.

## Intended use and inputs

Rank complete drafts available together before submission. The positive label is an initially denied claim even when a later appeal succeeds. Pending initial decisions have no label. A draft needs a planned submission date, service date, payer, department, billed amount and complete procedure lines. The pipeline checks exact header charges, derives calendar, lag, unit, count and procedure features and fits category encoding on training only.

Keep identifiers out of predictors. Exclude adjudication, allowed amounts, patient shares, payment and denial history, appeals and recovery actions. The submission day is assumed known. Patient identity is used for repeat-visit diagnostics and claim ID for deterministic ties. Missing required evidence fails validation. Unseen categories have no fitted indicator.

## Selection contract

| Cohort | Submissions | Freeze | N | Positive |
|---|---|---|---:|---:|
| Train | 2024 | Feb 28, 2025 | 25,019 | 2,670 |
| Validate | Mar-Jun 2025 | Aug 31, 2025 | 7,841 | 839 |
| Test | Sep-Oct 2025 | Dec 31, 2025 | 4,032 | 434 |

Maturity gaps and exclusion of November-December 2025 avoid training on quick decisions only. Two forward folds supplied calibration scores. Of 24 learned configurations, the 64-tree forest (depth 10, minimum leaf 120, unweighted, seed 127) found 197 denials at ten reviews per day on validation versus 195 for logistic regression. Raw forest validation Brier was .09449 versus .09457 with sigmoid calibration. Retain raw scores. No test-based tuning or model replacement.

## Test evidence

At the validation F1 threshold of approximately .105, precision was 12.89%, recall 56.22% and F1 .210. ROC-AUC was .566, average precision .139 against prevalence .108, and Brier .09552. The top probability band averaged 15.95% predicted and 19.17% observed across 193 claims. Payer produced the largest permutation decrease in average precision. Correlated inputs and simulated risk patterns limit interpretation.

| Slots/day | Reviews | Forest hits | Precision | Recall | High-charge hits |
|---:|---:|---:|---:|---:|---:|
| 5 | 305 | 47 | 15.41% | 10.83% | 33 |
| 10 | 610 | 85 | 13.93% | 19.59% | 67 |
| 20 | 1,208 | 152 | 12.58% | 35.02% | 124 |

At ten slots logistic also found 85 and had stronger test ROC-AUC (.574). The forest spent 297 reviews on Surgery, catching **46 of 52** denials, and 32 on Outpatient, catching **2 of 159**. A global queue could therefore leave one department largely unreviewed. Precision fell from 17.33% in September to 10.65% in October.

## Safeguards and limits

This is a short temporal test with repeat patients and synthetic payer effects. Before considering operational use, validate on independent mature cohorts, compare coverage by department, review calibration and reserve capacity for manual audits. Never infer preventability, cash recovery or staff quality from a score. Keep the queue separate from post-adjudication recovery. [Full metrics, code and reproduction steps](denial-risk.md)

## Final review | Independent synthetic panels

The original card above describes September-October 2025. In [the follow-up study](phase6-1.md) the same forest scored 32,658 later submissions across two seeds. It found 719 of 3,572 denials at ten daily slots (14.73% precision, 20.13% recall). Its threshold accuracy was 51.46%, ROC-AUC .5802, AP .1405 and Brier .096661. Always predicting approval reached 89.06% accuracy with zero recall.

Retain the forest for comparison. Gradient boosting gained eight hits with a paired 95% interval from -31 to +49. The hybrid policy increased worst-unit recall to 10.63% from 3.00%, but lost 39 hits. Keep global ranking as the reference. There is no evidence of a reliable replacement or measured prevention. See [policy and subgroup tables](phase61-tables.md).
