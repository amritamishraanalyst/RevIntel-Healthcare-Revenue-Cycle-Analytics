# Phase 2 acceptance and reproducibility

This is a data engineering exercise for a single fictional US hospital. All dates, relationships, amounts and patterns are invented. Use Python 3.12, the pinned requirements and PostgreSQL 16 from the [README](../README.md). No other services or data files are required.

## Run from the repository root

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m scripts.phase2 --seed 42 --size 50000
.\.venv\Scripts\python -m scripts.phase2 --seed 42 --size 50000
Get-Content db/phase2_verify.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U revintel -d revintel
```

Use the configured user and database if different. The independent psql script targets the default schema only. Other seeds and sizes select their own schemas. Replay adds an attempt, leaves business rows unchanged and rechecks the complete snapshot. Keep the same Python version for reproducible random sampling. The 500-claim regression fixes exact reference totals. Small samples need not cover every month or event.

## Simulation assumptions

- [Population source](../src/revintel/data_generation/population.py) uses one local pseudorandom stream. Draw submission days over 2024 and 2025 with weekday weight 6 vs 2 on weekends, multiplied by 12 in January, November and December or 10 otherwise. Service precedes submission by 1/2/4/7 days with weights 4/4/2/1, clipped at January 1, 2024.
- The registration pool is 60% of submission count. Sample with replacement, so repeat visits and unused registrations exist. Each patient has one fixed plan. Cedar, Elm, Birch and Oak have weights 42/28/19/11. In that order, 2024 contract rates are 62/55/70/48 percent of charges, increasing two percentage points in 2025 by service date. No overlapping coverage, secondary insurance or contract amendments.
- Outpatient, imaging, emergency, surgery and therapy have weights 38/23/18/9/12 and base prices of $260/$840/$1,450/$5,200/$190. Six providers per unit have weights 7/6/5/4/3/2. One to three lines have weights 54/33/13. Primary procedure price is 100% or 145% of base (70/30), additional lines 45% then 22%. Quantity 1/2/3 has weights 90/8/2. Procedure IDs are invented administrative categories. Fees round half up per line.
- Initial denial probability in percentage points equals plan base 6/10/8/13 plus unit adjustment 0/3/2/6/1 plus one per additional line and three in January. A random draw determines the outcome. Plan lag parameters are 15/24/18/32 days. Decision and posting waits use gamma shape 3, scales lag/6 and lag/3 respectively, truncated to whole days with minima 2 and 1. Posting waits start at approval. Delay from submission is posted minus submitted.
- Denials sample one reason or two distinct reasons (18%) from four categories with equal chance absent calibration. Each is a reason event on the decision date. Review follows in 1-6 days. Allow one claim-wide appeal tied to the first reason, with filing opportunity 1-12 days later and 67% participation. Resolution takes 8-42 days with 55% overturn probability. These bounded scheduling windows use equally likely days. Review and filing are recorded as separate actions.
- Approved patient shares of 0/10/20/30 percent have weights 2/3/4/1. Remittance of 100/95/80 percent of payer responsibility has weights 90/7/3. Split 22% into two installments seven days apart, preserving cents. For 4%, reverse the first installment ten days after posting and replace it seven days later. The model permits at most one reversal per claim.
- Stop observation on December 31, 2025. Suppress future events, leave outstanding decisions and appeals pending, and treat denied fees as estimates. Late cohorts have shorter follow-up. A payment gap can reflect timing. Do not infer recoverability or real hospital performance.
- For future modeling, freeze submission-time inputs and use chronological splits. Exclude identifiers, decision fields, confirmed and estimated outcomes, patient liability, cash, actions, appeals and derived delays. Contract rates effective on service dates and original charges can be known at submission. No model is trained.

## Load contract

[Pipeline](../src/revintel/etl/pipeline.py) extracts typed tuples in memory. Each dedicated schema owns a single immutable batch. DDL is additive and leaves Phase 1 untouched. The schema and running attempt commit first. A transaction lock serializes cooperating loaders. COPY streams into unconstrained typed temporary tables. Set-based inserts enforce keys and checks in dependency order. [Routing SQL](../db/phase2_route.sql) classifies payments against staged peer IDs and accepted parents before posting.

The eight expected faults are added outside the valid population. Negative IDs merely distinguish fixtures. Rules test the actual fields. Every ambiguous occurrence is excluded.

| Payment ID | Defect | Rows | Signed USD excluded |
|---|---|---:|---:|
| -1 | Missing claim field | 1 | 10 |
| -2 | Unknown claim | 1 | 20 |
| -3 | Before submission | 1 | 30 |
| -4 | Zero amount | 1 | 0 |
| -5 | Exact duplicate pair | 2 | 80 |
| -6 | Conflicting pair, 50 and 60 | 2 | 110 |

Missing fields take precedence, then duplicates, missing parents, invalid amounts, timing and eligibility. Compare the entire reject multiset with the declared manifest. Unexpected faults or invalid nonpayment records abort the snapshot. Only declared rejects persist with original fields, batch and reason. No silently rounded fractional cents. The supported source is the typed synthetic generator.

[Validation SQL](../db/phase2_check.sql) checks effective coverage, price times units, contract rounding, header totals, decision and appeal history, action consistency and signed reversals. Group services, payments and denial history separately. Compare claim controls in both directions with EXCEPT ALL, including unknown amounts and counts. Compare each payment against the frozen pre-fault register as well. Python independently sums the claim controls and compares them with PostgreSQL totals. The generator supplies the controls, so independent SQL and fixed regression values also guard against shared mistakes.

A conflict, unexpected disposition or imbalance rolls back all business data and records the exception class. Fix the source and rerun the same command. Existing accepted batches remain intact. At the next bootstrap in the same schema, the loader refreshes PostgreSQL session statistics and compares each running attempt's PID and backend start time. A vanished owner or reused PID marks the attempt interrupted. A matching session, hidden start time or missing legacy identity leaves the row running for inspection. No age threshold or background cleanup is used. Inspect unresolved attempts and the committed batch before retrying. Audit rows are outside business counts.

## Measured acceptance, seed 42

Submissions span January 1, 2024 through December 31, 2025, all 24 months. Each source entity below was fully accepted except payments.

| Entity | Input | Accepted |
|---|---:|---:|
| Patients | 30,000 | 30,000 |
| Payers | 4 | 4 |
| Departments | 5 | 5 |
| Providers | 30 | 30 |
| Procedures | 20 | 20 |
| Contracts | 8 | 8 |
| Claims | 50,000 | 50,000 |
| Lines | 79,686 | 79,686 |
| Denial reasons | 6,287 | 6,287 |
| Appeals | 3,566 | 3,566 |
| Actions | 8,840 | 8,840 |
| Payments | 57,594 | 57,586 |
| Total | 236,040 | 236,032 |

Initial decisions were 43,897 approved, 5,313 denied and 790 pending. Current counts were 45,786 approved, 3,424 denied and 790 pending. Appeals included 1,889 overturned, 1,545 upheld and 132 pending. Payer counts in the order above were 21,014 / 13,835 / 9,740 / 5,411. Unit counts were 19,096 / 11,363 / 8,994 / 4,540 / 6,007. Observed posting delays ranged from 3 to 176 days.

| USD component | Amount |
|---|---:|
| Billed | 80,048,705.90 |
| Confirmed allowed | 44,157,349.21 |
| Denied estimate | 3,990,366.44 |
| Patient responsibility | 6,167,810.20 |
| Expected payer responsibility | 37,989,539.01 |
| Positive postings | 37,670,654.28 |
| 1,801 reversals | -1,308,319.18 |
| Accepted net | 36,362,335.10 |
| Quarantine | 250.00 |
| Input signed | 36,362,585.10 |
| Unexplained | 0.00 |

Independent psql confirmed zero line discrepancies and zero out-of-window contracts. There were 34 claims with multiple lines, payments and reasons simultaneously. A smaller regression deliberately performs a multiplying join and compares the correct claim sum against source cash.

## Local benchmark and engineering review

| Final code run | Generation seconds | Ingestion seconds | Input rows per ingestion second |
|---|---:|---:|---:|
| Fresh isolated schema | 1.907 | 7.048 | 33,490 |
| Same isolated schema replay | 2.087 | 3.838 | 61,499 |
| Persistent CLI replay | 2.160 | 3.426 | 68,893 |
| Persistent CLI replay | 1.765 | 4.296 | 54,938 |

Isolated measurements used an outer rollback transaction and exclude its final rollback. CLI runs include commits. Ingestion measures the loader including DDL, COPY, checks and audit, excluding connection setup and reporting. Persistent schema tables including indexes and TOAST measured 24,707,072 bytes via pg_total_relation_size. Storage varies with maintenance and attempts. No claim of speedup over another implementation.

- Financial and domain review caught half-cent rounding differences. Explicit half-up rounding now agrees with SQL. Additional payment register checks detect offsetting installments. Quarantine preserves invalid precision for inspection.
- Replay review caught temporary tables surviving nested savepoints. Explicitly releasing owned staging tables allows repeated calls. Tests cover failed loads, retries and changed deliveries.
- EXPLAIN ANALYZE used the payments_claim index for claim 100. Bulk validation still scans full tables. COPY avoids per-record network calls. Memory grows with population and the writer lock serializes batches.
- Security and maintenance review kept credentials in the existing ignored environment, isolated identifiers via Psycopg, restricted dynamic table names to constants and logged exception classes only. Source, ingestion, checks and measurement are separate modules. No external imports or production hardening.
- Statistical review found limited synthetic diversity, fixed coverage, simplified remittances and right censoring. These checks demonstrate pipeline correctness on the specified fixture only. See [improvements](improvements.md) for deferred work.
