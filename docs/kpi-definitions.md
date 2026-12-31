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

## Phase 2 acceptance controls

For the 2024-2025 submission cohort as observed through December 31, 2025, total billed, confirmed, estimated and patient amounts once per header. Expected payer responsibility uses current confirmed terms less patient liability. Net cash includes all posted reversals. Signed input minus accepted cash minus quarantined amount must equal zero. Preserve unknown liability and exclude denial estimates from payer due. See [validation evidence](phase2.md). These controls do not define realized losses or recovery outcomes.
