# Initial denial risk at submission

## Decision for the review team

At ten slots per day the validation-selected forest identified 85 of 434 initial denials in 610 reviews. The high-charge rule found 67. That is 18 additional denials identified in 61 days, approximately one per 34 reviews. Reviewers would still see 525 approved claims and miss 349 denials. Use this as a synthetic prioritization experiment only. The concentration of slots in surgery, variation by month and weak separation preclude recommending automatic submission holds. No intervention was tested. There is no evidence here for dollars saved or denials prevented.

## Reproduce locally

Follow the [setup and population load](runbook.md) for the default seed 42 snapshot. From the repository root use PowerShell with Python 3.12 and the existing PostgreSQL instance.

```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python -m scripts.phase6 --validation-only
.\.venv\Scripts\python -m scripts.phase6
.\.venv\Scripts\python -m scripts.phase6_audit
.\.venv\Scripts\python -m pytest tests -q
```

The first run stops before reading test rows. The complete run repeats that selection deterministically before reading test data. Both use read-only repeatable-read transactions. Compare the validation section with the first run. The second command that runs models writes phase6.json (all validation trials, test metrics and diagnostics) and phase6_scores.csv (ID, day and four scores) under ignored data/processed. The validation-only report is phase6_validation.json. The [independent audit](../scripts/phase6_audit.py) checks the scores against PostgreSQL outcomes, dates, daily ranks, classification counts and squared errors. No fitted objects are loaded or shared. Re-running regenerates local output.

## Population and timing

Predict the first denial just before sending a ready draft. The planned submission date is represented by the submission day. All drafts for that day must be available together. This assumption would require validation for a live queue. Each of 1,889 later overturns remains an initial positive. Pending appeals have known initial labels. Observed decision delays reached 73 days. Excluding the entire November-December cohort avoids selectively keeping fast decisions while 790 labels remain unknown.

| Use | Submitted | Freeze | Claims | Denied | Approved |
|---|---|---|---:|---:|---:|
| Fit | 2024 | Feb 28, 2025 | 25,019 | 2,670 | 22,349 |
| Select | Mar-Jun 2025 | Aug 31, 2025 | 7,841 | 839 | 7,002 |
| Evaluate | Sep-Oct 2025 | Dec 31, 2025 | 4,032 | 434 | 3,598 |

The January-February and July-August 2025 gaps reserve 4,239 and 4,013 submissions for label maturation. Exclude all 4,856 November-December claims, including 790 undecided. All retained labels were available by their freezes. Fail on missing, duplicate or censored rows in these fixed windows. The generator has repeat patients. Distinct patient overlaps were 3,857 train/validation, 2,153 train/test and 893 validation/test. Time order reflects repeat use, so the test cannot establish generalization to entirely new patients.

[Feature extraction](../src/revintel/ml/source.py) aggregates line charges, count, units and procedure frequencies at claim grain. It verifies exact Decimal header equality before converting charges to integer cents for modeling. Other inputs are payer under the service-date contract, department from the fixed provider mapping, calendar month, weekday and days since service. Required evidence must be complete. Absent procedure counts map to zero. Training-only dictionary encoding ignores unseen categories. Identifiers stay outside predictors. Decision times enforce maturity only. No allowed terms, adjudication, subsequent financials, denial reasons, appeals or recovery activity enter features. Static mappings and complete draft lines are synthetic assumptions.

## Selection before test access

[Model code](../src/revintel/ml/models.py) fixes seed 127, one worker and one numerical thread. No generator imports, risk formula, target encoding or cross-period patient aggregates. Dictionary encoding and logistic standardization fit separately inside each training fold.

- Naive assigns training prevalence (10.67%) with a 0.5 threshold. The business rule flags charges at or above the discrete training 75th percentile ($1,596). Scores are training denial rates for high and lower charges (12.48% and 10.02%). Equal scores sort by claim ID.
- Logistic regression compares C of 0.001 and 0.1. Forests use 64 trees, depth 5 or 10 and minimum leaf size 30 or 120. Both compare ordinary and balanced weights.
- Compare each of 12 fits raw and with sigmoid calibration on log odds. For calibration only, fit through April and July 2024 respectively using decisions available before July and October. Score July-September and October-December respectively. Pool these forward predictions with known training labels to fit the calibrator. Refit the underlying estimator on all training rows.
- Rank candidates by true positives at ten daily slots, then lower Brier and higher average precision. Select each learned classifier's descriptive threshold by validation F1. Daily queues use ranking independently of those thresholds. Selection remains fixed for every test comparison.

| Validation | Hits in 1,220 slots | ROC-AUC | AP | Brier |
|---|---:|---:|---:|---:|
| Prevalence | 127 | .5000 | .1070 | .09555 |
| High charge | 157 | .5329 | .1147 | .09536 |
| Logistic | 195 | .6013 | .1529 | .09442 |
| Forest | 197 | .5987 | .1475 | .09449 |

The selected forest used depth 10 and minimum leaf 120. Logistic used C 0.001. Both retained ordinary weights and raw probabilities. Calibration raised validation Brier to .09457 and .09453 respectively. The forest's two-hit advantage over logistic is small. The forest already tested nonlinear structure without a clear advantage. Additional boosting complexity and another tuning search were unjustified on this short synthetic history. XGBoost was omitted.

## Held-out comparison

PR-AUC is stepwise average precision (AP). Confusion counts are TN / FP / FN / TP. The positive class is initial denial. Thresholds below are rounded for display.

| Model | Threshold | Precision | Recall | F1 | ROC-AUC | AP | Brier | Confusion counts |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Prevalence | .50000 | undefined | 0% | .000 | .5000 | .1076 | .09605 | 3598 / 0 / 434 / 0 |
| High charge | .12483 | 11.81% | 29.72% | .169 | .5148 | .1108 | .09603 | 2635 / 963 / 305 / 129 |
| Logistic | .09976 | 13.11% | 57.14% | .213 | .5739 | .1410 | .09543 | 1954 / 1644 / 186 / 248 |
| Forest | .10499 | 12.89% | 56.22% | .210 | .5660 | .1387 | .09552 | 1949 / 1649 / 190 / 244 |

The forest F1 threshold flags 1,893 claims, far beyond 610 slots. The table below shows actual capacity constraints. Each entry gives hits, precision and recall. September 21 and 27 had only 14 drafts each. Unused slots do not carry over.

| Model | 5/day (305) | 10/day (610) | 20/day (1,208) |
|---|---|---|---|
| Prevalence, ties by ID | 26 / 8.52% / 5.99% | 57 / 9.34% / 13.13% | 112 / 9.27% / 25.81% |
| High charge | 33 / 10.82% / 7.60% | 67 / 10.98% / 15.44% | 124 / 10.26% / 28.57% |
| Logistic | 44 / 14.43% / 10.14% | 85 / 13.93% / 19.59% | 160 / 13.25% / 36.87% |
| Forest | 47 / 15.41% / 10.83% | 85 / 13.93% / 19.59% | 152 / 12.58% / 35.02% |

Forest precision lift over the 10.76% test prevalence was 1.43x, 1.29x and 1.17x. Against the business rule it was 1.42x, 1.27x and 1.23x. The naive daily tie order is just one deterministic allocation. Paired resampling of 61 daily hit differences (10,000 draws, seed 127) gives a descriptive 95% percentile interval of +3 to +33 hits over the rule at ten slots. It treats days as exchangeable and omits model-selection uncertainty and repeat-patient dependence. Logistic had better test AP, ROC, Brier and 20-slot yield. The validation choice was retained.

## Error and calibration review

For the forest, five-percentage-point probability bins contained 1,768, 2,071 and 193 claims. Predicted versus observed rates were 8.21% vs 8.88%, 11.97% vs 11.59% and 15.95% vs 19.17%. The upper band understated risk on a small sample. Probability improvement over prevalence was slight.

All subgroups share ten daily slots. At that limit surgery received 297 of 610 reviews and captured 46 of 52 denials. Outpatient received 32 and captured 2 of 159. Emergency captured 4 of 78. Cedar recall was 9.35% versus Oak 38.46%. Precision dropped from 17.33% in September to 10.65% in October. Precision was 16.52% for patients seen in training and 10.70% otherwise. These descriptive differences warrant scrutiny before use. They do not establish why any individual claim was denied.

Five held-out shuffles per feature gave the largest mean AP decrease for payer (.01271), followed by units (.00225). Charges and grouped procedure counts gave small negative decreases. Standardized logistic coefficients included Cedar -.104 and Oak +.083. These reflect associations under correlated encodings. Shuffling can create unrealistic combinations. Synthetic payer, department and seasonal patterns and stochastic outcomes limit transferability. No claims, payments, recovery priorities or Power BI definitions were changed.

## Subsequent evaluation

The [independent follow-up](phase6-1.md) compared seven methods on two later panels and retained the original forest as the reference.
