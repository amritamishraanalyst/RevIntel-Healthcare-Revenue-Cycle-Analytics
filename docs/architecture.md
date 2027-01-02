# Architecture and lineage

The [system diagram](../README.md#how-the-numbers-are-built) shows the components. The [entity relationship diagram and field dictionary](data-dictionary.md) cover physical keys. Each delivery schema is an immutable delivery. The March acceptance schema is independent. Reporting uses the default seed 42, size 50,000 snapshot.

## ETL and failure handling

```mermaid
flowchart TD
    A[Deterministic source and control registers] --> B[Bootstrap schema and audit attempt]
    B --> C[COPY typed temporary tables]
    C --> D[Validate IDs and payment chronology]
    D --> E[Accepted signed postings]
    D --> F[Quarantine with reason and batch]
    E --> G[Compare multisets and reconcile cents]
    F --> G
    G -->|Match| H[Commit delivery and acceptance together]
    G -->|Conflict| I[Roll back business rows and record failure]
    B -->|Lost session| J[Reconcile on next bootstrap]
```

The [loader](../src/revintel/etl/pipeline.py) commits an attempt before the main transaction. Replay compares every accepted and rejected occurrence. A transaction advisory lock serializes cooperating writers. Session ownership distinguishes a vanished loader from a slow one. Legacy attempts without identity need investigation. A retry adds audit history without reposting cash.

## Financial lineage

```mermaid
flowchart LR
    L[Service lines] --> V[Reconcile charges and fees by claim]
    C[Claims] --> V
    P[Payments] --> S[Signed cash by claim]
    D[Denials and appeals] --> A[Decision history by claim]
    C --> R[SQL reporting claim_detail]
    S --> R
    A --> R
    R --> X[Executive and payer views]
    R --> Y[Power BI Claim]
    P --> Z[Posting date analysis]
    D --> W[Reason and appeal detail]
    R --> K[Recovery intake]
```

Claims supply the denominator. One-to-many children must be aggregated before joining dollar facts. Posting periods answer cash questions while submission periods define cohorts. Power BI imports separate detail tables and uses claim-centered filter paths. [Measure definitions](dax-measures.md)

## Recovery after the decision

```mermaid
flowchart LR
    A[Current denial or approved open balance] --> B[Check event and notice]
    B --> C[Rank unreviewed cases]
    C --> D[Assigned]
    D --> E[Reviewed]
    E --> F[Closed]
    E --> G[Linked signed receipts]
    G --> H[Settlement and confirmation checks]
    A --> I[Separate January policy simulations]
```

Cases have multiple actions and receipts. Each receipt references the reviewed intervention for that same case. A full reversal points back to one original receipt. Closure ends review work but permits later cash. Simulation arms share response draws, have separate IDs and never write to the operational ledger. [Workflow](recovery.md)

## Prediction before submission

```mermaid
flowchart LR
    D[Draft allowlist] --> X[One row per claim]
    L[Initial outcomes by freeze] --> T[Training folds]
    X --> T
    T --> M[Fit candidates and calibration]
    M --> V[Validation capacity and Brier]
    V --> F[Freeze choices]
    F --> H[Held-out scoring]
    H --> Q[SQL verification and subgroup audit]
```

Validation labels are used only for selection and test labels only for evaluation. The model uses no post-decision events. Only local ignored files receive predictions. [Model card](model-card.md)

## Independent evaluation panels

The original generator accepts an optional calendar start. Default seed 42, its SQL schema and Power BI source remain unchanged. Seed 6101 supplies development rows in memory. The frozen selection and 2024 PostgreSQL fit precede separate 7101 and 7102 panels. Within each panel a decision queue releases earlier labels to historical aggregates only after their effective day. Scores go to ignored local CSV and JSON files. PostgreSQL re-ranks the export in temporary tables and rolls back. Only aggregate tables, charts, protocol and selection metadata enter Git. [Study](phase6-1.md)
