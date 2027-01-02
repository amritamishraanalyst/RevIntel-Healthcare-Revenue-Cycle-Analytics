# Phase 6.1 | Can the review team find more denials?

**Retain the original random forest and global ranking as the reference.** At ten daily reviews the validation-selected gradient booster identified eight more denials in 4,880 reviews. The improvement reversed across seeds. Taking a broader mix of departments helped Outpatient considerably, but reduced total hits beyond the study's tolerance. The main gain is better evidence for choosing a queue, with no reliable predictive improvement established.

[Protocol](phase6-1-protocol.md) / [Frozen choices](phase61-lock.json) / [Detailed tables](phase61-tables.md) / [Original study](phase6.md)

## What changed between studies?

The original PostgreSQL delivery and the five dashboards are unchanged. We reproduced the original training (25,019), validation (7,841) and September-October 2025 test (4,032 submissions and 434 denials). At ten daily slots the selected forest found 85 in 610 reviews versus 67 for the charge rule. Forest ROC-AUC was .566 and AP .139. Logistic ROC-AUC was .574. Department hits were Surgery 46/52, Imaging 29/105, Emergency 4/78, Outpatient 2/159 and Therapy 4/40.

Those outcomes had been inspected before this study. We therefore used only the original 2024 fit data to reconstruct the frozen reference estimators, carrying over the published Phase 6 configurations and original thresholds. All new model and policy decisions used independent seed 6101. Comparing .566 in 2025 with .583 in 2028 would conflate model and population differences.

The generator now accepts a starting calendar year, with the original default intact. The same code draws the service mix, decision delays, outcomes and histories in each two-year panel. The contract year offsets reset per panel. Separate seeds are alternative synthetic worlds. There is no patient linkage between them. No new panel is loaded into financial reporting.

## Why prediction is difficult

- **Outcome uncertainty.** The generator draws a random decision even for similar submissions. In the 25,116 development submissions in 2026, 4,303 belonged to identical original draft feature profiles with both outcomes. These groups alone contained 1,339 minority outcomes. This is a diagnostic of overlap, not an estimate of a universal performance ceiling.
- **Available evidence.** Payer, department, complexity and season carry some signal. The generator does not model independent persistent provider quality or detailed documentation defects. Reasons and subsequent financial evidence would be unavailable before submission. The input pipeline never uses hidden probabilities or generator weights.
- **Model behavior.** Correlated procedure, unit and billing variables encode department mix. Flexible trees can split similar risk groups on noise. A refitted forest improved on validation but identified 18 fewer denials than the original on fresh panels. No matched feature addition established a dependable advantage.
- **Allocation.** A fixed global cutoff can give a high-rate department many slots even when a larger department contains more denials in total. At ten slots the forest assigned 2,276 reviews to Surgery and 209 to Outpatient. Their denial populations were 474 and 1,132 respectively.

## Development and selection

Expansion used January-June 2026 for October-December 2026 scoring and January-December 2026 for April-June 2027 scoring. The two validation blocks pooled 12,464 submissions and 1,409 denials. The [freeze dates](phase6-1-protocol.md) leave time for decisions. Missing or late labels abort a window. All encoders fit only training rows.

[Draft construction](../src/revintel/ml/followup.py) preserves integer cents, exact charge reconciliation and calendar information. The compact representation removes procedure indicators. Complexity adds a sorted procedure bundle, charge range, maximum units and payer-department pair. History adds the number of strictly earlier submissions for this patient and centered rates by payer, department and provider. With at least 50 earlier decisions, prior p is (denials + 1)/(decisions + 2). Groups with at least 30 decisions contribute (group denials - n x p)/(n + 100). Otherwise the rate indicator is absent, equivalent to zero deviation. Only decisions before the draft day enter history. Earlier observed outcomes can update histories during a panel. Neither fitted parameters nor selection changes. Patient and provider keys are used for grouping only.

Matched ordinary logistic regressions (C .001) found 284 validation hits with the original inputs, 284 compact, 284 with complexity, 283 with history and 288 with both. Stronger shrinkage gave 285. Class balancing gave 284 but substantially worsened raw Brier (.23817). The search also compared 64-tree forests and 60-iteration histogram gradient boosting with shrinkage .06 and no random early-stopping split. [All 24 configurations and calibration alternatives](phase61-tables.md) are listed. Sigmoid calibration used the last two months of each fit period, predicted using data through February and August respectively with labels available before scoring. It worsened validation Brier for the selected booster from .09956 to .09975. No new dependency was needed. A second boosting library would add another search over the same limited signal. Grouped permutation directly addresses reliance on feature groups without a new SHAP dependency.

The compact booster (five leaves, L2 8) tied the refitted forest at 292 validation hits and won on Brier. The original forest had 270. We froze all choices before generating either final seed. The two final panels yielded 16,171 and 16,487 mature January-August 2028 submissions with 1,760 and 1,812 initial denials. Each had a separate 2027 history and a December 31, 2028 label freeze.

## Fresh predictive performance

![Paired ranking, calibration, monthly stability and feature importance](phase61-performance.svg)

| Model | ROC-AUC | AP | Brier | Accuracy | Hits at 5 / 10 / 20 daily slots |
|---|---:|---:|---:|---:|---:|
| Prevalence | .5000 | .1094 | .097420 | 89.06% | 266 / 510 / 1,028 |
| High charge | .5293 | .1162 | .097257 | 69.28% | 302 / 629 / 1,225 |
| Original logistic | .5827 | .1431 | .096586 | 46.19% | 378 / 722 / 1,346 |
| Original forest | .5802 | .1405 | .096661 | 51.46% | 376 / 719 / 1,332 |
| Updated logistic | .5821 | .1427 | .096637 | 45.20% | 398 / 715 / 1,299 |
| Refitted forest | .5827 | .1400 | .096640 | 48.69% | 375 / 701 / 1,333 |
| Compact booster | .5831 | .1421 | .096627 | 41.66% | 385 / 727 / 1,331 |

**Thresholds matter.** Accuracy uses the historical or validation F1 cutoff for learned models. Always predicting approval reaches 89.06% with zero denial recall. Forest accuracy rises from 51.46% at .10499 to 84.85% at .15 while recall falls from 61.39% to 9.38%. At .20 it selects none. The booster at .10159 has 12.71% precision, 73.88% recall and .217 F1. At .15 these become 15.90%, 18.00% and .169. Threshold flags cannot substitute for a fixed budget. See [confusion matrices](phase61-tables.md#locked-classification-results). AP is stepwise average precision, the sum of precision times increments in recall.

**Reliability.** The forest's 15-20% bin averaged 15.88% predicted and 16.37% observed across 2,046 drafts. The booster's corresponding bin averaged 16.96% versus 15.65% across 3,936. The latter's 20-25% bin contained only 109 drafts. Neither calibration nor ranking is uniformly better.

**Stability.** Global ten-slot forest recall varied from 15.9% in January to 23.2% in August. It was 20.9% on patients with no earlier panel submission versus 19.8% on repeats. Payer recall ranged from 8.6% for Cedar to 42.9% for Oak. The booster ranged from 1.3% to 66.0% for those payers. IDs are scoped to panels, so repeat status differs from the original training-overlap diagnostic.

**Explanations.** Shuffling payer reduced AP most for both models (.0137 forest and .0188 booster). The original standardized logistic coefficients for Cedar and Oak were -.104 and +.083. The compact booster relied more on billed amount after removing procedure indicators. Shuffles can break real associations among columns. These values describe fitted associations and cannot establish causality.

## Operational trade-offs

![Forest global and hybrid queue recall and capacity](phase61-coverage.svg)

Each panel gets its own daily capacity. The 488 panel-days provided 2,440, 4,880 and 9,750 actual reviews at budgets of 5, 10 and 20. Short queues return all available drafts. Within day use descending score and ascending numeric claim ID. Minimum assigns one to each active unit first. Proportional uses draft counts, integer floors and largest remainders, with alphabetical ties. Hybrid reserves half the available slots rounded down proportionally. Fill remaining places globally, skipping selected IDs.

| Forest at ten/day | Hits | Missed | Precision | Recall | Worst department recall | Hits vs global |
|---|---:|---:|---:|---:|---:|---:|
| Global | 719 | 2,853 | 14.73% | 20.13% | 3.00% | 0 |
| Minimum | 686 | 2,886 | 14.06% | 19.20% | 6.36% | -33 |
| Proportional | 627 | 2,945 | 12.85% | 17.55% | 16.03% | -92 |
| Hybrid | 680 | 2,892 | 13.93% | 19.04% | 10.63% | -39 |

Global forest found 90 more than the charge rule (1.143x precision). Hybrid, selected for forest coverage on validation, increased Outpatient hits from 34 to 124 but reduced Surgery from 363 to 299 and Imaging from 228 to 132. It retained 94.58% of global hits, short of the 95% study tolerance. Its paired difference was -39 (95% interval -72 to -5). Proportional, selected for the booster, found 681 versus 727 globally, also below tolerance. Do not switch to a different policy on the basis of this test. These alternatives quantify the cost of wider coverage. No change in prevented denials or dollars has been measured.

## Statistical review and decision

Boosting improved by 23 on seed 7101 and lost 15 on 7102. The pooled gain of eight has a paired 95% percentile interval of -31 to +49 (2,000 resamples of complete days within seed). It failed two replacement conditions. Exploratory 1,000-draw paired day intervals for booster minus forest also span zero for ROC-AUC [-.00155, .00751], AP [-.00182, .00480] and Brier [-.000146, .000075]. Days may share patients and seasonal effects. The resampling conditions on two seeds and fixed fits. It omits training uncertainty and does not prove equivalence. No holdout-based switch to the original logistic or a different slot rule was made.

**Review conclusion.** The ML review found no credible replacement advantage. Revenue cycle reviewers should keep department misses visible beside hits. Statistical review limits claims to these synthetic panels. For portfolio evaluation the defensible accomplishment is identifying the limits of a plausible improvement and quantifying the trade-off.

## Reproduce

Use a fresh checkout of the Phase 6.1 branch and the [runbook](runbook.md) through the original PostgreSQL load. Use Python 3.12 with the pinned requirements. The development command reads the 2024 PostgreSQL fit and creates a local manifest. Final verifies the [published selection](phase61-lock.json) and source fingerprint before generating the panels. It uses an exclusive output file to prevent accidental repetition. Both stages refuse to run if a final report already exists. Keep that evidence. The remaining commands use saved predictions or aggregate results only.

```powershell
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
.\.venv\Scripts\python -m scripts.phase61 develop
.\.venv\Scripts\python -m scripts.phase61 final
.\.venv\Scripts\python -m scripts.phase61_audit
.\.venv\Scripts\python -m scripts.phase61_intervals
.\.venv\Scripts\python -m scripts.phase61_tables
.\.venv\Scripts\python -m scripts.phase61_figures
.\.venv\Scripts\python -m pytest tests -q
```

The ignored data/processed directory contains phase61-plan.json, phase61.json and phase61-scores.csv. [Independent SQL](../analytics/sql/phase61_audit.sql) recomputes the four policies and checks 420 model, capacity, policy and department combinations via rollback-only temporary tables. Python cross-checks weighted tie handling against scikit-learn. Existing Phase 6 scripts still reproduce the historical study.
