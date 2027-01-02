# Synthetic financial review at December 31, 2025

One fictional hospital, 50,000 submissions, seed 42. These patterns reflect simulation choices. Each question below identifies its phase3 view. Run [the supporting queries](../analytics/sql/explore.sql) in DBeaver after installation.

## 1. What makes up the payer balance?

**claim_detail and executive.** Expected payer responsibility was $37,989,539.01 and net posted cash was $36,362,335.10, a 95.72% collection ratio. The $1,627,203.91 difference splits into three mutually exclusive groups.

| Approved claims with positive balances | Claims | USD |
|---|---:|---:|
| Awaiting first payment | 1,459 | 1,196,934.37 |
| Partially paid without reversals | 4,369 | 394,949.64 |
| Balance with reversal history | 183 | 35,319.90 |

Most dollars await a first posting. Check remittance arrival and posting completeness before investigating pricing. No settlement schedule or write-off evidence establishes a loss.

## 2. How much of the balance is recent?

**ar_aging and claim_detail.** The 0-30 day band held $950,519.13, including $917,288.06 on 1,085 December submissions with no posting. The 121+ band held $316,240.97 on 3,816 claims. Separate recent submissions from older balances when reviewing payment history. Age measures time since submission, so an old claim can have a recent appeal decision. No band proves delinquency.

## 3. Which plans show payment friction?

**performance, payer scope.** Oak had a 15.08% initial denial rate and averaged 48.09 days to first payment across 4,511 paid claims. Cedar had 8.57% and 22.49 days across 19,158 paid claims. Cedar nevertheless had the largest payer balance ($551,614.61). Compare denial documentation and remittance timelines by plan while controlling for volume and submission month. Unpaid claims have no measured turnaround, and plan differences were simulated.

## 4. Where are dollars concentrated by department?

**performance, department scope.** Surgery contributed $16,172,659.30 or 44.48% of net cash from 4,540 submissions. Its $725,079.78 outstanding included $179,564.12 in partial-payment candidates. Check the procedure prices and installment histories for this unit. Its higher simulated charges make dollar comparisons sensitive to service mix.

## 5. Do department payment delays differ substantially?

**performance.** Surgery averaged 30.04 days to first payment versus 29.58 in Outpatient, the observed extremes. That spread is less than half a day. Compare payer mix before redesigning department workflows. These conditional means exclude claims still waiting and cannot isolate departmental effects.

## 6. Which denial reasons recur?

**denial_patterns and claim_detail.** Eligibility appeared on 1,618 claims and was associated with $1,245,365.11 in current estimates. Elm Outpatient had 188 eligibility cases spanning all 24 submission months. Check eligibility documentation for that combination. Reasons were sampled synthetically. The 974 claims with two reasons explain why 6,287 reason rows exceed 5,313 initially denied claims. Exposure overlaps across reasons and cannot be summed. The source contains no repeat adjudication history.

## 7. How often do filed appeals succeed?

**appeal_effectiveness.** Of 5,313 initial denials, 3,566 had filings (67.12%). Of 3,434 resolved appeals, 1,889 were overturned (55.01%) and 1,545 upheld. The other 132 filings were pending. Resolution averaged 24.69 days. Compare resolved outcomes separately from the open inventory. Selection into appeal and shorter follow-up can affect comparisons.

## 8. How much cash followed favorable decisions?

**executive and claim_detail.** Signed postings on or after an overturn totaled $1,816,419.56. Reconcile those postings to the remittance details for the same claim. They are already included in net cash. Timing alone cannot establish incremental cash caused by an appeal. Confirmed recovered cash is unknown.

## 9. Did December cash reflect December submissions?

**trends, month scope.** December 2025 posted $1,869,464.83, up $298,948.91 from November and $9,138.24 from December 2024. The three-month average was $1,685,185.86. December submissions had only $393,667.00 in observed cash by cutoff. Use posting periods for receipts and compare submission groups at similar follow-up. The most recent claims had zero days of follow-up.

## 10. What changed between initial and current status?

**executive.** Initial denials were 5,313 of 49,210 decisions (10.80%). Initial approvals were 43,897 (89.20%). At cutoff 3,424 remained denied with $3,990,366.44 in estimated allowances. Keep these estimates separate from approved balances and review unresolved reasons. The 790 pending decisions do not enter either initial rate, and estimated allowances do not establish payer liability.
