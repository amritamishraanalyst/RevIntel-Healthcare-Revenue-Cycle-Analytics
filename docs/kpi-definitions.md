# KPI definitions

No KPI is implemented or measured in Phase 0. The following are acceptance definitions for Phase 1, not reported findings.

| KPI | Meaning and formula | Assumptions / exclusions |
|---|---|---|
| Initial denial rate | Distinct initially denied claims / distinct initially decided claims in the submission cohort | Use first decision as of reporting date, not current appeal status. Exclude pending; NULL if denominator is zero. |
| Net payer payments | Sum accepted signed payer transactions through reporting date | Include reversals; exclude quarantined rows and patient payments. Aggregate by claim before joining headers. |
| Approved-claim payment gap | Confirmed allowed amount minus patient responsibility minus net payer payments | Positive gap signals possible underpayment, not realized loss. No transactions means zero paid, not zero allowed. Unknown terms remain NULL; do not substitute estimated denied amounts. |

Future entries must state reporting date, grain, numerator and denominator where applicable, source records, assumptions, exclusions and limits.
