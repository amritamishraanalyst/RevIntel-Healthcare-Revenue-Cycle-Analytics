# Phase 4.1 validation ledger

The table records final acceptance. Dated or intermediate notes below describe earlier runs and are superseded by the completed checks. Acceptance covers the Power BI feature branch from base cf669fa. Synthetic hospital, USD, cutoff December 31, 2025. PASS requires evidence for the stated check. BLOCKED means evidence is outstanding. Each row counts once.

| Check | Status | Evidence or next verification |
|---|---|---|
| Baseline and scope | PASS | Reviewed branch, report, model, relationships, prior export and acceptance controls. |
| Pre-edit financial controls | PASS | 16 live result sets compared to PostgreSQL, including 96 payer-month groups and undefined rates. |
| Revised offline suite | PASS | Final integrated run passed 73 tests in 37.34 seconds, including 12 Power BI checks and 61 earlier regressions. |
| Revised model syntax | PASS | Microsoft parser loaded 12 tables, 72 measures, 11 relationships and 12 M expressions. |
| Reopened cached model | PASS | All 16 comparison sets matched again. Two additional DAX queries returned 44,327 paid, $36,362,335.10 net, 9,435 review rows, both 24-month axes and claim 30 denied then approved with an overturned Authorization appeal. |
| Desktop save and definition recheck | PASS | Desktop save confirmed in title bar. Saved TMDL and 12 M expressions parsed. All 72 live measures ready, all 11 relationships active, many-to-one and single direction. Current JSON parsed and bindings passed. Full version-specific schema validation remains unavailable for report 3.4.0. |
| Second refresh and revised live controls | PASS | January 1, 03:47:49 to 03:47:55 UTC. All 12 partitions ready. All 16 comparison grids passed, including 96 payer-months. The two display and detail queries confirmed 44,327 paid, $36,362,335.10 net, 9,435 review rows, 24 months per axis and the resolved claim 30. |
| Executive Overview | PASS | Third revised export shows a clean logo, all 50,000 claims, $36,362,335.10 net and $35.3K reversal balances. |
| Denial Analytics | PASS | January 1 Desktop screenshot shows four complete names and exact counts matching SQL, heat bands with percentages, continuous trend and claims 30 and 35 with appeal context. The final PDF also passed. |
| Payer Performance | PASS | Page 3 confirms Elm and Oak at ranks 1 and 2 with 75.34% and 24.66%. The previous unfiltered export confirmed 44,327 paid. |
| Open Balances & Payment Gaps | PASS | Page 4 shows $14.0K for 91-120 days and five complete investigation rows. Claims 7 and 8 match. |
| Recovery Overview | PASS | Page 5 shows 6,011 approved and 3,424 denied, five complete rows and the cash caveat. |
| Slicers and cross-filtering | PASS | Analyzer DAX confirms Elm with June 2025 then Imaging. Recording around 01:35 and page 1 corroborate cases A and B. Case C matched SQL for 3,016 unique claims after removing 174 overlaps. |
| Drill-through and clearing | PASS | Claim 7 opened correctly at 01:18 with $15.63. Desktop screenshots confirm claim 30 (initially denied, overturned, now approved and balanced, $1,020.77 net after overturn) and claim 35 (currently denied, appeal pending, $148.20 estimate counted once across two reasons). The final PDF restored 9,435 review rows and shows claim 8 at $86.64. The user confirmed claim 8 drill-through and Back in Desktop. |
| Navigation, reset and dates | PASS | All five navigation destinations observed around 02:23 to 02:43. December measures verified in ADOMD. Legacy reset attempt left Elm selected at 00:20-00:26. The user confirmed native Clear slicers and navigation after the fix. |
| Accessibility and tooltips | PASS | Exact payer tooltip at 02:10 matches Elm net and payer due. The user confirmed Tab navigation. |
| Performance Analyzer | PASS | All 110 saved visuals observed. See the trace review below. |
| Revised PDF | PASS | Fourth revised export reviewed on all five pages. All 15 slicers show All. Recovery shows 9,435 claims, $3,990,366.44 estimated, $394,949.64 partial gaps, 1,889 overturned and $1,816,419.56 net after overturn. No visible clipping or lingering claim selection. |
| Final scope review | PASS | Reviewed report sources, automated checks and documentation for publication on the feature branch. GitHub hash verification follows the push. |

## Baseline SQL and live DAX agreement

| Measure | Both systems |
|---|---:|
| Claims / decided / initially denied / currently denied | 50,000 / 49,210 / 5,313 / 3,424 |
| Initial denial rate | 10.80% |
| Net payments | $36,362,335.10 |
| Outstanding | $1,627,203.91 |
| Awaiting first payment | $1,196,934.37 |
| Partial payment gaps | $394,949.64 |
| Balances with reversals | $35,319.90 |
| Denied estimates | $3,990,366.44 |
| Collection / resolved appeal success | 95.72% / 55.01% |
| Review population | 9,435 |
| Post-overturn net already included in payments | $1,816,419.56 |

## Interaction targets from baseline queries

- A. Elm, June 2025 gives 514 claims, $362,025.75 net and $3,534.19 outstanding.
- B. Add Imaging for 106 claims, $59,960.19 net and $447.17 outstanding.
- C. Eligibility or Coding gives 3,016 distinct claims and $2,306,841.32 estimated exposure.
- D. Claim 7 has $15.63 open. Claim 8 awaits $86.64. Claim 30 changed from denied to approved and is balanced. Claim 35 remains denied with $148.20 estimated.
- E. December 2025 posted cash is $1,869,464.83 versus $393,667.00 for the submitted cohort. Elm and Oak rank first and second within that selection with 75.34% and 24.66% of net cash. Reset the selection to restore 50,000 claims. Empty collection, pending-only denial and unresolved-only appeal success must remain blank.

Query evidence cannot establish Desktop interactions. No merge or Phase 5 work is authorized.

## January 1 export review

All five pages show the synthetic disclosure and cutoff. Headline amounts agree with the cached model. The first export preceded the verified second refresh. PostgreSQL returns Eligibility 1,618, Coding 1,572, Authorization 1,569 and Documentation 1,528. Reason counts overlap. Preserve distinct union calculations when selecting multiple reasons.

## January 1 export corrections

The first revised export exposed rounding and clipping. Changed the open balance, aging and post-overturn bar labels to thousands with one decimal, and the reason and review bars to whole counts. Widened the reason chart, aligned numeric table fields and matched the open and recovery detail heights to the denial table. The full suite passed 70 tests in 36.56 seconds. The earlier PDF failures remain recorded until the next five-page export confirms the fixes. The subsequent controlled refresh passed. Interaction checks remain open.

## Independent review after Desktop save

Before the button correction the report had five pages and 110 visuals. Tests checked all 25 labeled navigation destinations, five enabled reset links, 15 slicer filter removals, unfiltered starting contexts and the claim ID binding on Recovery. Legacy bookmarks targeted page slicers. Clear chart selections and drill-through filters separately.

Read-only ADOMD projections derived from the 60 query-bearing visuals and nine additional contexts produced 51 distinct queries after deduplication. All returned data. Shared slicer and card definitions account for repeated projections. No duplicate data import was added. The two trend axes returned 24 months each. Detail projections returned 5,313 initial denials, 6,011 positive balances and 9,435 review rows. The four filtered detail projections each returned exactly the expected claim, including balanced claim 30. Display labels matched cases A, B and E. Elm and Oak ranked 1 and 2 with the expected selected shares.

Single-run elapsed times including local ADOMD reads were 462 ms for the recovery row count, 253 ms for denials and 242 ms for open claims. All other distinct queries finished in 86 ms or less. The detail tests count rows over grouped fields. Desktop may instead page the rows and request totals. These timings cannot establish rendering speed. Inspect the detail tables in Performance Analyzer before changing DAX or adding storage.

## Local settings

Local credential management remains outside the report. Keep credentials and cached local data out of source control and validation artifacts.

## Performance Analyzer and recording review

January 1 recording and trace covered all five pages. The trace contains 659 visual lifecycles, 99 DAX executions and 31 user actions. The slowest lifecycle was Claims by reason at 2,406 ms including 1,810 ms in the query stage and 566 ms rendering. The slowest DAX execution was 317 ms for Recovery detail (502 rows returned). The query stage includes time beyond DAX execution. The 22 status-3 events clustered around page changes. Every affected visual also had a status-1 event. No persistent missing visual was observed. One extra button appeared in the session and export but is absent from the saved 110 visuals. All 12 offline dashboard tests passed on the saved files.

The second revised export retained Elm and June 2025 on Overview and two payers on Payer Performance. Department displayed All while the totals still reflected Imaging. The temporary Apply all slicers button could leave pending selections. The saved report predates the recording and has no such button or saved slicer filters. Use the saved project to finish reset, drill-through, keyboard and clean export checks.


## Second recording and reset correction

Elm remained visible with a 12.73% denial rate and $1,104,243.91 exposure during the reset attempt. The recording cannot establish the exact modifier key state. The old test verified the bookmark structure without proving the action worked. Replaced all five links with the native ClearAllSlicers action and retired the generated reset bookmarks. The 111th visual is a Back action on Recovery. Only the saved report and offline bindings changed. All 12 report tests passed. The user confirmed runtime behavior of both controls.

Clear slicers applies only to dropdown selections on the current page. Clear chart selections separately. For claim drill-through use Back on the destination. The claim_id card in Filters on this visual is separate from drill-through context. Check the unfiltered review population when reopening Recovery normally.
