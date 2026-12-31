# Data dictionary

## Phase 1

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

## Phase 2 schema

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
| attempts | Generated BIGINT id, seed BIGINT, started and optional finished timestamps with time zone, status (running, accepted, failed), optional JSONB details with counts and USD strings or exception class |
