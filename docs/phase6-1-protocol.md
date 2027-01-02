# Phase 6.1 | Frozen evaluation plan

Recorded before follow-up generation or model trials. This is the final planned enhancement. The September-October 2025 results are historical controls only. No feature, threshold, fit or ranking policy is selected using those rows.

## Independent synthetic panels

Reuse the original generator with a configurable two-year calendar. Advance service years, contract years and observation cutoff together, retaining year-relative pricing, sampling rules and all risk relationships. Do not shift individual dates, resample classes, change outcomes or infer missing labels. Generate 50,000 submissions per panel in memory, outside the reporting schemas. Each seed represents a separate version of the hospital. IDs have meaning only within a seed. Claims are scored in complete daily batches. Inputs from later decisions are restricted to dated, prior aggregate histories. The evaluation is synthetic replication, not validation on other hospitals.

| Seed | Fit submissions | Score submissions | Label availability |
|---|---|---|---|
| 6101, starts 2026 | Jan-Jun 2026 | Oct-Dec 2026 | fit by Sep 30, score by Mar 31 2027 |
| 6101, expanding | Jan-Dec 2026 | Apr-Jun 2027 | fit by Mar 31, score by Sep 30 2027 |
| 7101 and 7102, start 2027 | No fitting on either panel | Jan-Aug 2028 | history from 2027, score labels by Dec 31 2028 |

Abort if any required label is unavailable. Do not drop slow decisions. Final learned challengers use the second fold fit. Use the fixed Phase 6 parameters and exact seed-42 2024 training data for the historical comparators. The 2025 validation thresholds are fixed. Also compare the same forest configuration fitted to the new training window. Do not train on the historical test period. Prior patient means a prior submission in the same panel before the scoring day, not matching a numeric ID in another seed.

## Fixed development search

- Compare training prevalence, the training charge rule and original logistic and forest models. Add ordinary and balanced logistic regularization, tree depth and leaf controls and regularized histogram gradient boosting. One worker, fixed seeds. Use scikit-learn. No external boosting or explanation library is required.
- Compare draft features against compact features, combinations and interactions, history, and their union under matched logistic settings. Only earlier decisions enter smoothed rates. Assess complexity, timing and charges without copying the hidden generator equation. Ignore patient and provider identifiers as predictors.
- Compare raw versus sigmoid calibration using predictions on a later part of the fit period, with decisions mature before that part begins. Choose a descriptive F1 threshold from pooled forward validation predictions for each challenger. The capacity queue is independent of this threshold.
- Primary objective is pooled true positives at ten reviews per day. For each challenger family and overall prefer candidates with validation Brier no worse than prevalence and average precision at least that of the original forest. Rank eligible candidates by hits, then lower Brier, then higher average precision, then name. Report family comparisons even if ineligible. Compare the best eligible challenger with the incumbent. Require strictly more hits for a development switch. Keep the incumbent on a tie or if safeguards fail. Report the best challenger separately in all cases.
- Compare global, one-per-active-department then global, proportional by draft count, and half proportional then global. Use largest remainders and alphabetical department ties, then score and claim ID. For each frozen ranker choose a policy at ten slots using validation only. Maximize worst department recall among policies preserving at least 95% of global hits. Break ties by hits then policy name. This workload tolerance is a study assumption. Evaluate five and twenty slots as sensitivity checks only.

## Single final readout

Freeze validation choices before generating either final panel. Retain one final run with identical drafts for all arms. Report ROC-AUC, stepwise average precision, accuracy, precision, recall, F1, confusion counts, Brier, reliability bins, threshold sensitivity, subgroups, time slices, slot utilization, missed cases and lift. Account for repeated patients and concentration. Estimate paired uncertainty for ten-slot hit differences using 2,000 within-seed calendar-day bootstrap draws. Report variation by independent seed. Use grouped permutation drops and logistic coefficients as descriptive evidence.

A replacement requires a validation switch, positive lower paired 95% bound for extra global hits, no negative seed-level hit difference, and no worse pooled Brier or AP than the incumbent on the fresh comparison. Otherwise retain the original. Assess coverage separately against each model's global queue. Report failed safeguards without adjusting the experiment. The day bootstrap ignores longer dependence and training uncertainty. No new model selection, seed shopping or tuning after the final readout.
