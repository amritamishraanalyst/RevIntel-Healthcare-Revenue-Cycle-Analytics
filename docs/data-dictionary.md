# Data dictionary

## March fixture

All records are fictional. Each table has a stable text primary key (unique across batches within its source entity) and a non-null text batch_id identifying the original input. Monetary amounts are USD NUMERIC(14,2); the loader rejects fractional cents rather than rounding. Fields are required unless marked nullable.

| Table and grain | Columns and constraints |
|---|---|
| claims — one submission | claim_id PK; batch_id; submitted_on DATE; first_decision and current_status TEXT each Approved, Denied or Pending. allowed and estimated_allowed are separate nullable, nonnegative amounts and cannot both be present. patient_responsibility is nullable, nonnegative and cannot exceed a known confirmed allowed amount. |
| payments — one accepted payer transaction | payment_id PK; batch_id; claim_id TEXT FK to claims; posted_on DATE; amount signed, nonzero, finite. Negative amounts reduce cash. |
| denials — one denial case | denial_id PK; batch_id; claim_id TEXT FK to claims; reason nonblank TEXT; review_deadline nullable DATE; review_status TEXT Open or Closed. |
| payment_quarantine — one rejected payment | payment_id PK; batch_id; claim_id TEXT **without** FK, preserving the unknown source ID; posted_on DATE; amount uses the same signed monetary type; failure_reason nonblank TEXT. Not a cash ledger. |

```mermaid
erDiagram
    claims ||--o{ payments : receives
    claims ||--o{ denials : has
```

On replay, claims.current_status and denials.review_status retain their stored values. All other fields are immutable for the same source ID. The schema holds only the latest operational state.

Quarantine deliberately stands outside the accepted relationships. All four tables and their exact checks are defined in [the schema](../db/phase1.sql).

## Synthetic population schema

Each schema is a single synthetic delivery. The [DDL](../db/phase2.sql) is authoritative. All source IDs and references are integers, scoped to the entity and schema. Dates are calendar DATE values, labels and categories TEXT, money exact USD NUMERIC. All fields are required unless described as optional. Claims represent original submissions. Source tuples come from the seeded generator.

```mermaid
erDiagram
    payers ||--o{ patients : covers
    payers ||--o{ contracts : defines
    patients ||--o{ claims : submits
    contracts ||--o{ claims : prices
    departments ||--o{ providers : assigns
    departments ||--o{ procedures : offers
    providers ||--o{ claims : bills
    procedures ||--o{ lines : prices
    claims ||--|{ lines : contains
    claims ||--o{ payments : receives
    claims ||--o{ denials : records
    denials ||--o| appeals : triggers
    claims ||--o{ actions : logs
    batches ||--o{ quarantine : retains
```

| Table and grain | Fields in addition to source id |
|---|---|
| payers, departments | Unique fictional label per organization or unit |
| patients | payer FK, one registration per ID |
| providers | department FK, one synthetic provider |
| procedures | department FK, price per unit |
| contracts | payer FK, starts and ends inclusive, pct integer percent of charge |
| claims | patient, provider and contract FKs, service and submitted dates, optional decided date, initial and status (approved, denied, pending), billed charge, optional confirmed, estimate and patient_due. Only approved rows have confirmed terms and patient liability. Only denied rows have estimates. |
| lines | claim and procedure_id FKs, units integer, charge extended price, fee contractual amount even if not confirmed |
| payments | claim FK, posted date and signed nonzero amount, negative for reversals |
| denials | claim FK, occurred date, reason category per decision event |
| appeals | denial FK, filed date, optional resolved date and outcome (overturned, upheld, pending) |
| actions | claim FK, occurred date, kind (review or appeal), one of each per claim |
| quarantine | One occurrence per rejection, batch FK, optional original id, claim, posted and amount, required reason. Repeated IDs are retained. |
| batches | Singleton id 1, seed BIGINT, loaded timestamp with time zone. Schema membership attributes all accepted rows to this batch. |
| attempts | Generated BIGINT id, seed BIGINT, started and optional finished timestamps with time zone, status (running, accepted, failed, interrupted), nullable owner_pid and owner_started identify the backend session, optional JSONB details hold counts, USD strings or the failure reason. For interrupted loads finished is the detection time |

## SQL reporting schema

The installer binds ordinary views to the default delivery schema. Dates are DATE, money and ratios NUMERIC, counts and ranks BIGINT, elapsed days INTEGER and labels TEXT. A NULL dimension in a grouped report means the dimension was rolled up. See [KPI definitions](kpi-definitions.md) for units, filters and nullable measures.

| View | Grain and key | Use |
|---|---|---|
| reporting_dates | One row | Inclusive starts and cutoff for the frozen snapshot |
| posted_cash | Accepted payment id | Signed postings through cutoff |
| claim_detail | claim_id | Submission, payer, department, status, cash, liability, aging, denial and appeal attributes |
| ar_aging | aging_band | Count and dollars for positive balances only |
| denial_patterns | payer, department, reason | Reason associations including overlapping claims |
| scorecard | scope plus applicable payer, department or period | Executive, payer, department, month, quarter or payer month. Filter to one scope before summing |
| executive | One hospital | All submissions and observed receipts |
| performance | scope plus payer or department | Ranks and net contribution within dimension |
| appeal_effectiveness | scope plus applicable dimension | Hospital, payer and department appeal measures |
| trends | unit and period | Calendar month or quarter with distinct cohort and posting measures |

For downstream imports use claim_detail as the claim fact and posted_cash as a separate transaction fact. Keep cohort dates and posting dates distinct. Use single-direction filters on shared dimensions. Never flatten claim dollars onto transaction or reason rows. Recompute ratios from underlying counts when filtering. Summary views are independent check totals, not additional facts to append.

## Power BI semantic model

See the [model diagram and grains](power-bi.md) and [measure dictionary](dax-measures.md). The model uses claim and event identifiers. It imports no patient identifiers and no rolled-up scorecard scopes.

Submitted and Posted each add Month start, a date calculated as the first day of the corresponding month for continuous visual axes. Day remains the relationship key. Month remains the text slicer and acceptance key.

## Recovery schema

All relations below live in phase5. The intake is one fixed source version. Separate claim facts from events in any future BI model.

| Object and grain | Fields and interpretation |
|---|---|
| cases, one row per eligible December claim | claim_id, payer, department, submitted, cutoff, initial, status, balance_class, denied_on, reasons, filed, resolved, outcome and original outstanding or estimate. exposure is the applicable amount. deadline and notice_ref identify a synthetic notice. potential and settlement_ref describe documented synthetic final variance. |
| deadline_audit, one row per case | cases.eligible_on is the qualifying date. proposed_deadline retains the submission-screened candidate. deadline and notice_ref survive only for valid candidates. disposition explains acceptance, missing evidence or early notice. |
| adjudications, dated case events | claim_id, event_date, event and detail. Denial reasons are grouped before joining. The cutoff observation does not assert a historical approval date. |
| actions, one row per event_id | claim_id, happened, sequence_id for same-day order, recorded timestamp, actor, owner_name, stage and note. The reviewed event is the intervention key. |
| receipts and signed_outcomes, one row per payment_id | claim_id plus intervention references one review. posted is the effective date, amount is signed, link_ref is required and confirmation_ref optional. reverses references a full original receipt. confirmed follows confirmation through reversal. |
| worklist_on(date), worklist and daily_queue(date,capacity) | One row per case. worklist uses the database date. age_days starts at submission. queue_rank is NULL outside first review. priority, explanation, reason and next_action explain the route. owner_name, review_status, reviewed_amount, linked_cash and confirmed_recovery reflect effective dates. daily_queue limits the ranked subset. |
| recovery_control | Aggregates by workflow status and financial category. Never append this to claim facts. |
| schedule, scenario, scenario_cash, compare | First-review dates, all cases with dated modeled outcomes, signed evidence events and policy-level metrics respectively. Keep each policy, capacity and horizon isolated. Join scenario events by intervention only within a single run. |

See [example queries](../analytics/sql/recovery_review.sql) and the [workflow](recovery.md).

## Baseline evaluation

- The [draft batch](../src/revintel/ml/source.py) has one row per submission. Claim ID supports joining and stable ties, patient ID supports overlap checks and submitted gives the batch date. None is a raw model input.
- Predictors are payer and department labels, calendar month and weekday, lag in days since service, line count, unit sum, billed cents and line frequencies by procedure. Source financial checks use Decimal. Unknown categories contribute no learned indicator.
- The binary target is one for initial denial and zero for initial approval by the window freeze. Decided records label availability. Pending decisions are excluded.
- Ignored phase6_scores.csv contains claim, submitted and four probability columns (naive, rule, logistic, forest). The JSON report stores model selection, reliability bins, threshold and capacity metrics, subgroup counts, patient overlap and feature diagnostics. See [the reproduction guide](denial-risk.md).

## Independent synthetic panels

The row key is seed plus claim ID. Submission day defines independent seed-day budgets. Compact inputs remove procedure counts. Bundle is a sorted procedure combination, pair combines payer with department, charge_range is maximum less minimum line charge in integer cents and max_units is the largest line quantity. Prior visits count earlier submissions. Past payer, unit and provider values measure smoothed deviations from the running prior using strictly earlier decisions only. Minimum global support is 50, group support 30, smoothing strength 100. A missing group contributes zero deviation. Raw identifiers never enter the feature vector. [Timing and definitions](phase6-1.md)
