# KPI definitions

Implemented for the frozen 31 March 2026 synthetic snapshot. Claim grain and date cutoff are in [the acceptance query](../db/march_claims.sql); [the verifier](../scripts/phase1.py) calculates the cohort rate and reconciles the original intake batch separately. These are fixture results, not hospital performance estimates.

| KPI | Meaning and formula | Assumptions / exclusions |
|---|---|---|
| Initial denial rate | Distinct initially denied claims / distinct initially decided claims in the submission cohort | Use first decision as of reporting date, not current appeal status. Exclude pending; NULL if denominator is zero. |
| Net payer payments | Sum accepted signed payer transactions through reporting date | Include reversals; exclude quarantined rows and patient payments. Aggregate by claim before joining headers. |
| March allowed and patient controls | Sum each known component once per claim. Confirmed $9,500, estimated $600, patient $650. | C03 has only an estimate and zero patient responsibility. C04 terms stay NULL. |
| March expected payer responsibility | Sum confirmed allowed less patient responsibility for initially approved claims with both terms known. | $8,850. Excludes estimates and stays fixed across operational changes. |
| March underpayment | Sum positive differences between that responsibility and net cash per eligible claim. | $1,000 on C01. Overpayments cannot cancel other shortfalls. See [financial controls](../db/march_financials.sql). |
| Current approved-claim payment gap | Confirmed allowed amount minus patient responsibility minus net payer payments | Positive gap signals possible underpayment, not realized loss. No transactions means zero paid, not zero allowed. Unknown terms remain NULL; do not substitute estimated denied amounts. |

Future entries must state reporting date, grain, numerator and denominator where applicable, source records, assumptions, exclusions and limits.

## ETL controls

For the 2024-2025 submission cohort as observed through December 31, 2025, total billed, confirmed, estimated and patient amounts once per header. Expected payer responsibility uses current confirmed terms less patient liability. Net cash includes all posted reversals. Signed input minus accepted cash minus quarantined amount must equal zero. Preserve unknown liability and exclude denial estimates from payer due. See [validation evidence](data-engineering.md). These controls do not define realized losses or recovery outcomes.

## SQL reporting contract

[Claim logic](../analytics/sql/claims.sql) and [summary logic](../analytics/sql/metrics.sql) cover the default synthetic population submitted January 1, 2024 through December 31, 2025. All statuses, contract amounts and event histories are the frozen December 31 snapshot. Changing the cutoff alone cannot reconstruct prior statuses. No March fixture rows, quarantined records or patient payments enter the results.

Each financial measure starts at one claim. Scorecard groups are hospital, payer, department, submission month, submission quarter and payer by submission month. Periods use their first calendar date. Sum amounts and counts within one group. Ratios are decimal fractions calculated after grouping, never averages of ratios. NULL means unknown or undefined. Counts of missing events are zero. Sums and means without qualifying observations are NULL except zero observed cash and zero calendar volume. Display rounding does not affect calculations.

| Measure | Population and calculation |
|---|---|
| claims, decided, denied, approved, pending | Count submissions, then initial non-pending, denied, approved or pending decisions respectively. Current counts use status after any overturn. |
| denial_rate, approval_rate | Initial denied or approved divided by decided. Exclude pending from both denominators. |
| billed, confirmed, estimated, patient_due | Sum header charges, current confirmed allowances, current denied estimates and approved patient amounts separately. Unknown terms stay NULL. Claim detail uses estimate singular. |
| payer_due | Sum confirmed minus patient_due on approved claims. No substitution of estimates. |
| postings, gross, reversals, net | Count accepted transactions and sum positive amounts, negative amounts and all signed amounts by claim within observation dates. Zero for no posting. Gross plus signed reversals equals net. |
| difference, outstanding | Signed payer_due minus net and sum of positive claim differences respectively. A credit offsets only the signed total. Unknown liability yields NULL. |
| collection_ratio, net_share | Net divided by payer_due in the group, or group net divided by total net within the dimension. Zero denominators return NULL. Net cash contribution is not accrued revenue. |
| balance_class | Pending, denied estimate and unknown terms are separate. Known differences below or equal to zero give credit or balanced. Positive amounts split by no postings, any negative posting, then other partial payments. Reversal history alone does not establish the cause of a balance. |
| awaiting_count, awaiting_first | Count and sum positive approved balances with no postings. A fully reversed payment is still a posting. |
| partial_candidates, potential_underpayment | Count and sum positive differences with positive net and no reversal. A conservative investigation flag only. An installment may still be due. No settlement deadline, write-off, realized leakage or recoverable amount is inferred. |
| age_days, aging_band | Cutoff minus submission in calendar days. Positive known payer balances only, in inclusive 0-30, 31-60, 61-90, 91-120 and 121+ bands. No reset after appeal. Count claims, sum outstanding and show the no-posting subset. No contractual due dates exist. |
| first_paid, paid_claims, mean_payment_days | First positive posting through cutoff, number with such a date, and mean calendar days from submission to first positive posting over those claims. Later reversals do not erase first receipt. Includes appeal waiting time. |
| reason_count, affected_claims, multiple_reasons, still_denied, associated_estimate, affected_months | Count reasons per claim. Within payer, department and reason count distinct affected claims, those with multiple reasons, those still denied, sum current denied estimates and count distinct submission months represented. Source uniqueness is claim plus reason. Associations overlap across reasons. Repeat decisions on the same claim are unavailable. |
| appeals, filing_rate | Count observed filings and divide by initially denied claims. At most one filing per claim in the synthetic snapshot. |
| resolved, overturned, upheld, pending_appeals, success_rate | Count resolved filings, each outcome and open filings. Divide overturned by resolved only. Unfiled cases do not enter outcome counts. |
| mean_resolution_days, post_appeal_net | Mean resolved minus filed in days among resolved cases. Separately sum signed postings on or after resolution through cutoff for overturned claims. Include zero when no receipt followed. Cash is already in net. Intervention-attributable recovery is unobservable. |
| balance_rank, denial_rank | Descending dense rank of outstanding dollars or initial denial rate separately among payers and departments. Undefined rates are unranked. |
| period, min_followup_days, cohort_net | Group submissions by calendar month or quarter. Minimum cutoff minus submitted in days and all net cash to cutoff for those submissions. Compare cohorts with similar observation time. |
| posted_net, posted_change, posted_yoy, rolling_three_net | Group signed payments by posting month or quarter. Subtract prior period or same period a year earlier (12 or 4 rows). Mean over current and two preceding complete calendar rows. Missing prior history yields NULL. Empty posting periods contribute zero. |
| volume_change, denial_rate_change | Current minus prior monthly or quarterly submissions and initial denial fractions respectively. Multiply rate difference by 100 for percentage points. No comparison when prior rate is undefined. |

## Power BI filter context

The [DAX dictionary](dax-measures.md) maps the SQL reporting definitions to the current filter context. Review claims include currently denied claims and approved claims with a positive payer balance. Each ID is counted once. The review dollar measure excludes denied estimates. Live DAX reconciliation passed for the default snapshot. See the [Desktop checks](power-bi.md#desktop-validation).

## Recovery measures

- Opening backlog is the distinct union of 3,424 current denials and 6,011 positive approved balances. Review amount equals one frozen exposure per first intervention. This mixes estimates and balances for workload comparison only.
- Outstanding and denied estimates remain separate snapshot facts. Supported potential is the synthetic final variance for 2,204 partial cases ($142,296.36). It is a subset of outstanding. Unsupported values remain NULL.
- Linked cash sums only signed receipts carrying an explicit review link. Confirmed recovery is the subset with settlement support and confirmation, net of linked reversals. No evidence yields NULL. A fully reversed receipt yields zero. Neither adds to the original SQL reporting receipts.
- Unreviewed backlog counts open and assigned cases. Missed deadlines count notices due in the window where first review was absent or late. A review on the due date is timely. Missing and previously expired deadlines are separate. Daily slots equal capacity less first reviews that day, floored at zero.
- Compare each arm separately using the [simulation rules](recovery.md). Neither dollars reviewed nor synthetic confirmation establishes causal impact.
- The worklist counts a deadline only when it falls on or after the [qualifying event](recovery.md#deadline-eligibility-and-migration). The January 1 unknown bucket includes 31 early proposals and 1,731 missing notices. Neither counts as missed.

## Initial denial risk

- The positive class is an initial denial. Precision is TP / (TP + FP), recall is TP / (TP + FN), F1 is 2TP / (2TP + FP + FN). Undefined ratios stay NULL. ROC-AUC measures ranking across classes. Average precision integrates precision weighted by recall increments.
- Brier score averages squared probability errors. Lower is better. Compare predicted and actual rates within each occupied five-point probability band.
- For K in 5, 10 and 20 select up to K drafts each day by decreasing probability then ascending ID. Pool all days before computing precision and recall. Lift divides precision by prevalence or by equal-capacity rule precision. A hit identifies a denied claim in hindsight. It establishes neither savings nor prevention. See [baseline evaluation](denial-risk.md).

## Portfolio controls

The share awaiting first cash is open USD on approved claims with no posting divided by all positive approved balances (73.56%). The January missed-deadline difference is largest-first minus deadline-aware (3,738 minus 2,153). The screening difference compares true positives at equal daily capacity (85 minus 67). Each measure uses its own population and period. See the [case study](case-study.md).

## Model reliability and coverage

Accuracy is (TP + TN) / N at the stated classification cutoff. Average precision uses stepwise integration. Daily quotas rank scores separately by seed and date. Worst department coverage is the minimum defined department recall. Retention is a policy's hits divided by global hits for the same scores and capacity. A missed denial is a positive outside the selected queue. Paired differences resample entire daily batches within each panel. See [results](phase6-1.md).
