# RevIntel Power BI Desktop project

Five-page report for one fictional US hospital, USD through December 31, 2025. **Desktop acceptance passed.** Two refreshes, live DAX reconciliation, Desktop interactions and the unfiltered PDF were verified. See the [Phase 4.1 checklist](phase4-1.md) for results and limitations. Start with [RevIntel.pbip](../dashboards/powerbi/RevIntel.pbip). The files follow Microsoft's [project](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview), [report](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report) and [semantic model](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset) documentation.

## Local setup and refresh

Use the [runbook](runbook.md) to start PostgreSQL and install the default Phase 2 snapshot and Phase 3 views. The verified source endpoint is 127.0.0.1:5433 and database revintel. No credentials are in the report. This project uses [PostgreSQL Import](https://learn.microsoft.com/en-us/power-query/connectors/postgresql) through Power Query.

1. Double-click RevIntel.pbip in dashboards/powerbi. Expected result is the report canvas. If Windows has no PBIP association, use RevIntel.Report/definition.pbir. If prompted about project support, check File > Options and settings > Options > Preview features for Power BI Project save support, then restart if necessary.
2. In Desktop use Home > Refresh. For the exact local endpoint select Database authentication, use the local POSTGRES_USER and POSTGRES_PASSWORD from the ignored .env and choose Connect. Enter credentials only in Desktop. If the endpoint differs, stop and review the connection. To correct credentials use File > Options and settings > Data source settings > Edit Permissions.
3. For subsequent refreshes, keep the local service running and choose Home > Refresh. A successful repeat should reproduce the same snapshot. Do not change this project's cutoff without rebuilding the source and validation controls. Never commit .pbi caches or credentials.

## Model and filter contract

A claim-centered fact constellation uses one-way relationships. Arrows indicate filter propagation. Label keys are unique by the source schema. Phase 3 claim_detail supplies one row per claim, enriched with a single provider ID from Phase 2. No patient table is needed. Typed M projections use currency for USD and date-only conversions for date keys. Phase 2 source tables supply dimensions, reasons and service lines. The single appeal per claim is projected from grouped history. No join flattens child records into claims.

```mermaid
flowchart LR
    Payer --> Claim
    Department --> Claim
    Provider --> Claim
    Submitted --> Claim
    Claim --> Payment
    Posted --> Payment
    Claim --> Reason
    Claim --> Appeal
    Filed --> Appeal
    Claim --> Service
    Procedure --> Service
```

Claim has one row per submission. Payment has one signed posting. Reason has one denial reason per claim and category. Appeal has one filing. Service has one line. Payer, Department, Provider and Procedure have one row per member. Submitted, Posted and Filed each span 731 consecutive days. Submission filters restrict the cohort and its related records. Posted affects receipts alone. Filed affects filings alone. Procedure filters service lines only. Provider and procedure identifiers are synthetic. No bidirectional edges. Use claim_id for drill-through.

No overlapping scorecard scopes or reason-level financial summaries are imported. Reason selections affect Reason claims, Reason exposure and Denied exposure via distinct claim keys. Other claim KPIs retain their original cohort to preserve denominators. No measure sums distinct dollar values. Net payments is lifetime-to-cutoff cash for submitted claims. Posted cash follows posting dates. On a monthly posted axis prior and rolling measures compare calendar months for the same cohort. No causal recovery amount is calculated.

## Design and interaction review

Each 1440 by 810 page has three local slicers (payer, department, submission month), five KPI cards, a date and synthetic disclosure, navigation targets, a native Clear slicers action and a context note. Visual interactions depend on Desktop defaults and the single-direction model. The [theme](../dashboards/powerbi/RevIntel.Report/StaticResources/RegisteredResources/RevIntel.json) uses navy, teal and neutral surfaces. Numeric heat labels supplement color. The 10% and 15% denial color bands are illustrative display choices, not performance targets.

| Page | Intended use and validation |
|---|---|
| Executive Overview | Reconcile net, outstanding, collection and denial rates. Compare cash by posting month with department contributions, payers and balance classes. |
| Denial Analytics | Compare initial and current denials, reason counts, rate matrix, cohort trend, appeal rates and claim IDs. Selecting multiple reasons must count each claim only once for exposure. |
| Payer Performance | Check ranking and cash shares under payer selections. Turnaround averages only observed first receipts. Inspect still waiting separately. |
| Open Balances & Payment Gaps | Check the five submission-age bands, candidate gaps and reversal history. Positive balances are investigation signals. No settlement dates or losses are inferred. |
| Recovery Overview | Review currently denied or positive-balance claims, appeal outcomes and signed receipts on or after overturn. No owners, deadlines or ranking of cases. |

Desktop validation procedure. use Ctrl+click on page actions in edit mode. Verify Clear slicers resets all three page dropdowns. After claim drill-through use Ctrl+click Back on Recovery to return to the source. Check matrix colors, keyboard order, title fit, responsive numeric labels, row truncation, chart tooltips and filter propagation. Select an open claim in the open balances table, right-click its ID and drill through to Recovery Overview. Verify exactly the source claim and compare amounts. Verify all page navigation, refresh twice and capture the five rendered views with the synthetic disclosure visible. Use Performance Analyzer to record refresh and interaction times before optimization. No portfolio screenshots until these checks pass.

## Evidence and acceptance

Power BI Desktop Store package 2.160.1151.0 detected. Installed Microsoft.PowerBI.Tabular TmdlSerializer deserialized 12 tables, 11 relationships and 44 measures. Microsoft Power Query Parser accepted 12 M expressions. Official JSON schemas validated 127 project/report files plus the independent version 2.160 theme. These checks establish structure and syntax only. After fixing the field conflicts, the user opened Desktop and refreshed the model. A read-only ADOMD connection to the open RevIntel model executed all 12 DAX grids. The local Windows capture helper remained unavailable.

DAX matched PostgreSQL for the executive measures below, 96 payer-months, four payers, five departments, 24 submission months, eight submission quarters, 24 posting months, eight posting quarters, five aging balances, combined Elm Imaging selection and two-reason union. The tests included signed ledger cash, prior month and trailing three-month cash. Monetary sums matched exactly. Rolling means matched at four-decimal currency precision and at cents. Ratio tolerance was 0.00000001. Empty collection, pending-only denial and unresolved-only appeal success returned BLANK. Data checks do not prove button behavior, heatmap formatting, drill-through or repeat refresh.

Run [controls.sql](../dashboards/powerbi/controls.sql) in PostgreSQL. In Desktop DAX query view, run [acceptance.dax](../dashboards/powerbi/acceptance.dax) against the refreshed model. Compare exact dollars, counts and percentages rounded only for display. Check all 96 payer-months sorted by payer and month. Reconcile the payer, department, month and quarter grids against the corresponding scope individually. Check aging endpoints against tests/test_phase3.py. Pending-only and empty contexts must have blank rates.

| SQL check | Verified result |
|---|---|
| Independent source vs Phase 3 scorecard | Zero differences across hospital, four payers, five departments, 24 months, eight quarters and 96 payer-months |
| Volume | 50,000 claims, 49,210 decisions, 5,313 initial denials, 790 pending, 10.80% denial rate |
| Billed / confirmed / estimated / patient | $80,048,705.90 / $44,157,349.21 / $3,990,366.44 / $6,167,810.20 |
| Payer due / net / outstanding / collection | $37,989,539.01 / $36,362,335.10 / $1,627,203.91 / 95.72% |
| Awaiting / partial / reversal balances | $1,196,934.37 / $394,949.64 / $35,319.90 |
| Resolved success / post-overturn net | 55.01% / $1,816,419.56 |
| Elm June 2025 | 514 claims, 63 denials, $365,559.94 due, $362,025.75 net, $3,534.19 outstanding |
| Elm June 2025 Imaging | 106 claims, $59,960.19 net, $447.17 outstanding |
| Eligibility or Coding | 3,016 unique claims, $2,306,841.32 current estimate |
| Deliberately invalid aggregations | All scopes $218,174,010.60 and summed reason estimates $4,756,227.43. Both excluded from the model. |

See the [DAX dictionary](phase4-measures.md) and [Phase 3 formulas](kpi-definitions.md). Desktop rejected a Billed name collision on first open. The hidden Claim fields now use source_billed and source_outstanding while retaining their original PostgreSQL mappings. Desktop reopened successfully. Project review corrected a bookmark schema error, two-pixel title overlap and lexical age sorting. The first export and later screenshots confirmed the matrix, navigation labels and age order. The final unfiltered export passed on all five pages.
