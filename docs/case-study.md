# Which claims deserve the next hour of review?

**Executive case study | One fictional US hospital | 50,000 synthetic submissions | USD through December 31, 2025**

The billing supervisor has two queues. One contains claims already submitted with an open payer balance or denial. The other contains drafts that can still be checked before submission. Combining them would mix two decisions, different evidence and different time horizons.

## Start with the balance

The hospital billed $80,048,705.90. For approved claims, confirmed allowances of $44,157,349.21 less $6,167,810.20 in patient responsibility imply $37,989,539.01 due from payers. Positive receipts less $1,308,319.18 in reversals left $36,362,335.10 net. This yields $1,627,203.91 outstanding.

| Investigation | Claims | Open balance | First check |
|---|---:|---:|---|
| No first payment | 1,459 | $1,196,934.37 | Match remittances and check posting completeness. Separate recent submissions from older ones. |
| Partial, no reversal | 4,369 | $394,949.64 | Check installments and final remittance terms before disputing a gap. |
| Reversal history | 183 | $35,319.90 | Trace the original posting, reversal and replacement. |

**73.56% of dollars await a first payment.** Of that amount, $917,288.06 came from December submissions. Escalating every balance immediately would mix recent claims with long-standing cases. Use the [aging analysis](sql-findings.md) to choose which claims to trace first.

## Separate decisions from receipts

Among 49,210 initial decisions, 5,313 were denials (10.80%). The remaining 790 submissions were pending. Appeals overturned 1,889 denials. The 3,424 remaining denials carry $3,990,366.44 of estimated allowances. Keep this estimate outside approved balances. The $1,816,419.56 posted on or after overturns is already in cash. Attribution would require evidence of what would have happened without intervention.

For a payer review, compare Oak's 15.08% initial denial rate with Cedar's 8.57%, then check submission month and department mix. Cedar still carries more open dollars. A plan with a lower rate can generate more work through volume.

## Decide how to spend limited review time

The January simulation started with 9,435 cases and 100 slots per day for 30 days. It used identical synthetic response assumptions across policies and recorded each first review once.

| Policy | Missed deadlines | Linked net | Confirmed simulated net |
|---|---:|---:|---:|
| Deadline-aware | 2,153 | $164,206.21 | $14,193.83 |
| Oldest-first | 3,765 | $22,530.75 | $8,602.51 |
| Largest-first | 3,738 | $199,729.64 | $4,006.05 |

If timely action is the goal, choose deadline-aware scheduling. It missed 1,585 fewer deadlines than largest-first while producing $35,523.43 less linked cash. Linked cash includes responses without proof of a supported adjustment. Only 2,204 cases had supported synthetic potential of $142,296.36, already within the open balance. Require confirmation evidence before treating a linked amount as simulated recovery.

## Challenge the screening rule

With ten pre-submission reviews a day, the selected model identified 85 denials against 67 for a charge rule. It still missed 349, including 157 in Outpatient. Keep manual sampling across departments and evaluate a coverage constraint on a new period before any pilot. [Model card](model-card.md)

## Evidence and limits

The analysis groups signed cash before joining claims and checks each financial component independently. [SQL controls](../analytics/sql/acceptance.sql) reconcile the snapshot. [Power BI](power-bi.md) shows historical results. [Scheduling](recovery.md) and [risk scoring](denial-risk.md) are separate offline studies. The data, notices, outcomes and payer differences are synthetic. No real intervention, patient information, financial benefit or causal effect was observed.

## Follow-up decision

Across two later synthetic panels with 4,880 reviews, the original forest found 719 denials and the high-charge rule 629. Boosting found 727. The eight extra hits did not repeat consistently. The broader hybrid forest queue identified 90 additional Outpatient denials while losing 39 hits overall. The hybrid queue retained 94.58% of hits, below the 95% requirement. Keep global ranking and report department-level misses alongside the total. [See the comparison](phase6-1.md).
