# Phase 1 data dictionary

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
