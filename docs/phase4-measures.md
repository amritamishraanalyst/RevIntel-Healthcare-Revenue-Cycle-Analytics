# Power BI measure dictionary

All measures live on Claim. [Model filters and acceptance status](phase4.md) apply. Ratios use DIVIDE to preserve undefined denominators. Numeric dollars are fixed decimal. The DAX column shows dependencies directly.

| Measure | Meaning in active context | DAX |
|---|---|---|
| Claims | Unique submitted claim IDs | `DISTINCTCOUNT('Claim'[claim_id])` |
| Initial denials | Initial decisions recorded as denied | `CALCULATE([Claims], KEEPFILTERS('Claim'[initial] = "denied"))` |
| Initial approvals | Initial decisions recorded as approved | `CALCULATE([Claims], KEEPFILTERS('Claim'[initial] = "approved"))` |
| Pending | Unresolved first decisions | `CALCULATE([Claims], KEEPFILTERS('Claim'[initial] = "pending"))` |
| Currently denied | Denied at the reporting cutoff | `CALCULATE([Claims], KEEPFILTERS('Claim'[status] = "denied"))` |
| Decisions | Initially approved plus initially denied | `[Initial approvals] + [Initial denials]` |
| Denial rate | Initial denials divided by decisions | `DIVIDE(COALESCE([Initial denials], 0), [Decisions])` |
| Denial heat | Matrix display color only, blank rates appear white | `SWITCH(TRUE(), ISBLANK([Denial rate]), "#FFFFFF", [Denial rate] >= 0.15, "#FBD6D3", [Denial rate] >= 0.10, "#FFEBC4", "#CCEEE8")` |
| Reason claims | Distinct claims associated with visible reasons | `DISTINCTCOUNT('Reason'[claim])` |
| Reason exposure | Current estimates restricted to the union of affected IDs | `CALCULATE(SUM('Claim'[estimate]), KEEPFILTERS(TREATAS(VALUES('Reason'[claim]), 'Claim'[claim_id])))` |
| Denied exposure | Current estimates once per claim, reason-aware | `IF(ISFILTERED('Reason'[reason]), [Reason exposure], SUM('Claim'[estimate]))` |
| Billed | Header charges in USD | `SUM('Claim'[source_billed])` |
| Allowed | Confirmed allowance in USD | `SUM('Claim'[confirmed])` |
| Patient share | Known patient liability | `SUM('Claim'[patient_due])` |
| Payer due | Confirmed allowance less patient liability | `SUM('Claim'[payer_due])` |
| Net payments | Signed claim cash to cutoff for the submission cohort | `SUM('Claim'[net])` |
| Outstanding | Sum of positive approved differences | `SUM('Claim'[source_outstanding])` |
| Potential gap | Partial payment screening amounts without reversal history | `SUM('Claim'[potential_underpayment])` |
| Collection ratio | Net payments divided by payer responsibility | `DIVIDE([Net payments], [Payer due])` |
| Cash share | Share of cash across selected payers | `DIVIDE([Net payments], CALCULATE([Net payments], ALLSELECTED('Payer'[label])))` |
| Payer rank | Dense descending outstanding rank in the selected payer set | `IF(ISINSCOPE('Payer'[label]), RANKX(ALLSELECTED('Payer'[label]), [Outstanding], , DESC, Dense))` |
| Paid days | Mean submission to first positive posting among paid claims | `AVERAGE('Claim'[days_to_first_payment])` |
| Paid claims | Claims with measured first posting delay | `COUNT('Claim'[days_to_first_payment])` |
| Gap claims | Partial-payment investigation count | `COUNT('Claim'[potential_underpayment])` |
| Awaiting claims | Approved positive balances without postings | `CALCULATE([Claims], KEEPFILTERS('Claim'[balance_class] = "awaiting first payment"))` |
| Review claims | Currently denied or positive balance, counted once | `COUNTROWS(FILTER('Claim', 'Claim'[source_outstanding] > 0 \|\| 'Claim'[status] = "denied"))` |
| Review dollars | Positive payer balances only, blank on other rows | `SUMX(FILTER('Claim', 'Claim'[source_outstanding] > 0), 'Claim'[source_outstanding])` |
| Awaiting payment | Open dollars awaiting first posting | `CALCULATE([Outstanding], KEEPFILTERS('Claim'[balance_class] = "awaiting first payment"))` |
| Reversal balances | Open dollars with negative transaction history | `CALCULATE([Outstanding], KEEPFILTERS('Claim'[balance_class] = "balance with reversal"))` |
| Posted cash | Signed cash at posting grain | `SUM('Payment'[amount])` |
| Reversals | Negative transactions only | `CALCULATE([Posted cash], KEEPFILTERS('Payment'[amount] < 0))` |
| Gross cash | Positive transactions only | `CALCULATE([Posted cash], KEEPFILTERS('Payment'[amount] > 0))` |
| Prior cash | Previous month receipts on the posting axis | `CALCULATE([Posted cash], DATEADD('Posted'[Day], -1, MONTH))` |
| Rolling cash | Three calendar months of cash divided by three after initial history | `VAR LastDay = MAX('Posted'[Day]) VAR WindowDays = DATESINPERIOD('Posted'[Day], LastDay, -3, MONTH) RETURN IF(LastDay >= DATE(2024,3,31), DIVIDE(CALCULATE([Posted cash], REMOVEFILTERS('Posted'), WindowDays), 3))` |
| Filings | Observed filings at claim grain | `COUNTROWS('Appeal')` |
| Overturned appeals | Favorable resolved filings | `CALCULATE([Filings], KEEPFILTERS('Appeal'[outcome] = "overturned"))` |
| Upheld appeals | Unfavorable resolved filings | `CALCULATE([Filings], KEEPFILTERS('Appeal'[outcome] = "upheld"))` |
| Pending appeals | Open filings | `CALCULATE([Filings], KEEPFILTERS('Appeal'[outcome] = "pending"))` |
| Filing rate | Filed count divided by initially denied count within the submission cohort | `DIVIDE(COALESCE([Filings],0), [Initial denials])` |
| Success rate | Overturns divided by resolved filings | `DIVIDE(COALESCE([Overturned appeals],0), [Overturned appeals]+[Upheld appeals])` |
| After overturn | Signed cash on or after overturn, already in net payments | `SUM('Appeal'[post_appeal_net])` |
| Resolution days | Mean days from filing to resolution | `AVERAGE('Appeal'[resolution_days])` |
| Cash title | Chart caption for selected payer context | `"Cash by posting month   /   " & SELECTEDVALUE('Payer'[label], "Selected payers")` |
| Aging title | Chart caption for selected department context | `"Open balance by submission age   /   " & SELECTEDVALUE('Department'[label], "Selected units")` |

## Phase 4.1 presentation measures

The Presentation folder adds 15 USD and eight exact count labels for cards, tables and tooltips. Each wraps its named numeric measure with a blank guard and en-US FORMAT. These text labels support consistent grouping on other locales. Use the numeric originals for arithmetic, chart axes and numeric sorting. Sorting a formatted string manually gives lexical order.

Reasons listed joins the distinct selected reasons alphabetically at claim scope. Appeal result shows a single outcome for claims with a matching reason. Review initial displays the first decision for review rows and explicitly selected single IDs, including a balanced drill-through. Review reasons and Review appeal share this visibility guard. No estimate is assigned to a settled claim.
