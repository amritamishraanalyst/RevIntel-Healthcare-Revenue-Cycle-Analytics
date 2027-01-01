# Initial denial prediction | Read-only readiness assessment

Approval is pending. No training, feature extraction pipeline, package installation or branch creation took place. The proposed user is a pre-submission reviewer deciding which drafts to check within a daily limit. Keep this separate from the Phase 5 post-decision queue.

## Observed source coverage

The immutable seed 42 delivery covers all 731 submission dates from January 2024 through December 2025. It contains 50,000 claims, 24,351 distinct synthetic patients, 30 providers, eight contracts and 79,686 service lines spanning all claims and 20 procedures. The snapshot ends December 31, 2025.

Use one label per claim from claims.initial with a decision observed by the applicable freeze. Of 49,210 decisions, 5,313 were denied (10.80%) and 43,897 approved. Always predicting approval would therefore hide the minority class behind 89.20% accuracy. All 1,889 later overturns remain positives. The 1,545 upheld and 132 unresolved appeals also have known initial outcomes. Current denial status would omit the overturns. The 790 undecided submissions (1.58%) have no label.

## Proposed split by submission date, inclusive

| Use | Submitted | Total | Denied | Approved | Last decision | Label freeze |
|---|---|---:|---:|---:|---|---|
| Fit | Jan-Dec 2024 | 25,019 | 2,670 | 22,349 | Feb 11, 2025 | Feb 28, 2025 |
| Validate | Mar-Jun 2025 | 7,841 | 839 | 7,002 | Aug 16, 2025 | Aug 31, 2025 |
| Locked evaluation | Sep-Oct 2025 | 4,032 | 434 | 3,598 | Dec 5, 2025 | Dec 31, 2025 |

Reserve January-February 2025 (4,239) and July-August (4,013) for label maturation. Exclude all 4,856 November-December submissions, including the 790 pending since November 11 or later. Keeping only quick decisions there could bias the population. Observed decision lag reaches 73 days, with the 99th percentile at 31. Verify actual label availability at each freeze and report any censored rows. These windows cover different seasons and the test is short. Lock the test before feature or model selection.

## Proposed implementation after approval

1. Use existing PostgreSQL, psycopg and Python. Build an explicit submission-time allowlist. Consider billed USD, line count, units, procedure mix, payer and department valid at submission, planned submission calendar and service-to-submission lag. Aggregate lines by claim first. Check header totals in Decimal and availability at scoring time. Remove any field that cannot be established before sending the claim.
2. Keep IDs for joins, overlap audits and stable ties only. Exclude decisions, statuses, realized terms, patient responsibility, allowed amounts, estimates, payments, denial reasons, appeals, recovery evidence and future aggregates. Check repeated patients across windows. Test uniqueness, split isolation, future-event independence and unseen categories. Fit imputation, encoding and scaling on training only.
3. The generator uses synthetic randomness and relationships involving payer, department, line count and season. Do not import generator internals, random draws, seeds, hand-coded combinations or its risk formula. Preserve the dataset unchanged. Report seasonal and subgroup sensitivity and avoid extrapolation to actual hospitals.
4. Compare training prevalence and a simple high-charge rule (training upper quartile) with regularized logistic regression and a small random forest. Fix seeds and bound CPU use. Tune regularization, tree depth, minimum leaf size and weighting on validation only. Consider XGBoost only if a documented unmet need warrants another dependency. Record versions and settings. Keep extracts and fitted artifacts local and ignored.
5. Use earlier chronological training folds with mature labels for any calibration fit. Compare reliability bins and Brier score on validation. Choose the threshold and model before opening the test, favoring precision at capacity and checking recall and calibration. Report confusion matrix, precision, recall, F1, ROC-AUC and PR-AUC with the integration method stated. Explain coefficients and held-out permutation importance with correlated-feature caveats.
6. Propose a daily batch of ready drafts with 10 slots (sensitivity at 5 and 20). Rank within day, break ties by stable ID and cap at available drafts. Report pooled true positives per reviewed claim, fraction of all denials captured, and precision lift over cohort prevalence and the equal-capacity business rule. Leave undefined ratios NULL. Report weak results and uncertainty honestly. A flagged denial does not establish preventability or savings.

The local Python 3.12 environment has database and test tooling. Eight logical CPUs and about 15.8 GiB of RAM should suffice for these small CPU models. After approval add and pin scikit-learn with NumPy, SciPy, joblib and threadpoolctl in a reproducible environment. No GPU, paid service, pandas or XGBoost installation is presently required.
