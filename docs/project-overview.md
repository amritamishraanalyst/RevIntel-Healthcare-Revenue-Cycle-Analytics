# Project charter and roadmap

**RevIntel — Healthcare Revenue Cycle Analytics** · [Official repository](https://github.com/amritamishraanalyst/RevIntel-Healthcare-Revenue-Cycle-Analytics)

A hospital's billed charges are not the cash it can expect to collect. Missing authorization, incorrect billing, denials, partial payments, slow reimbursement and missed appeal deadlines create different kinds of work. Reviewers have limited capacity. They need a claim-level explanation, the amount potentially recoverable, the deadline and an appropriate next action. Managers need evidence of which interventions actually produced cash.

**Users:** billing and denial reviewers work cases; revenue cycle managers allocate capacity; finance and BI analysts reconcile cash, aging, payer and department performance. This portfolio also provides reproducible examples for technical interviews.

**Scope and objectives:** process submissions, track payments, reversals, denials and appeals, find discrepancies and potential leakage, measure payer and department outcomes, analyze A/R and delays, diagnose recurring denials, prioritize recovery work, recommend actions and link actual receipts. Evaluate initial denial risk before submission separately from the Power BI recovery overview. Every financial result must trace to source records.

## Architecture

```mermaid
flowchart LR
  A[Seeded Python generator] --> S[COPY into temporary tables]
  S --> B[Set-based PostgreSQL validation]
  B --> J[Attempt audit and batch controls]
  A --> R[Claim and payment controls]
  R --> B
  B --> Q[Rejected rows and reasons]
  B --> C[(PostgreSQL 16)]
  C --> P[Accepted payments by posting date]
  C --> H1[Claims and grouped denial history]
  P --> F1[Claim detail with signed cash]
  H1 --> F1
  F1 --> D[Executive, aging, reasons, appeals and performance]
  F1 --> T[Submission and posting trends]
  P --> T
  F1 --> E[Power BI Import]
  P --> E
  D -. independent controls .-> E
  F1 --> K[Phase 5 frozen cases]
  N[Synthetic notices and settlements] --> K
  K --> F[Daily recovery queue]
  F --> G[Action history and signed linked cash]
  K --> S5[Independent equal-capacity simulations]
  C --> H[Historical submission-time features]
  H --> I[Denial risk scores]
  I --> J6[Local held-out evaluation]
```

Phases 0 through 2 implement local PostgreSQL, the isolated March regression and [bulk synthetic acceptance](phase2.md). Phase 3 adds ten PostgreSQL views with [synthetic findings](phase3-findings.md). The five-page [Power BI report](phase4.md) passed [Phase 4.1 validation](phase4-1.md). The [recovery worklist](phase5.md) uses dated evidence and deterministic rules. The [Phase 6 evaluation](phase6.md) measures initial denial risk using draft features. The project uses Python 3.12, SQL, Docker Compose, Psycopg, pytest, NumPy, Power Query/DAX and scikit-learn. Use Git/GitHub, VS Code or Antigravity and optionally DBeaver. All experiments run locally.

## Final scope

[Phase 6.1](phase6-1.md) closes the planned work with later synthetic replication, model reliability and department allocation. The original phase numbering below records the historical gates.

## Authoritative phase gates

| Phase | Scope and exit evidence |
|---|---|
| 0 · Initialization | Verify environment and official Git remote; create structure, dependency setup, secrets handling, PostgreSQL volume/health check, real SELECT 1 test, documentation and verified push. |
| 1 · Architecture and rules | Claims, payments, denials and payment quarantine with keys, constraints and decimal money. Implement a repeatable loader. Validate the five-claim fixture below twice; exclude rejected transactions. |
| 2 · ETL | Expand to 50,000–100,000 seeded synthetic claims. Model synthetic patients, payers, departments, providers, service lines, procedures, contracts, submissions, payments/reversals, denials, appeals, actions and review history. Log batches, document simulation assumptions and injected defects, reconcile accepted/rejected records, test join grain and measure performance. |
| 3 · SQL analytics | Document grain, formulas, exclusions and limitations for volume, initial denials/approvals, reimbursement, gaps, A/R aging, delays, outstanding balances, leakage, payer/department/denial patterns, appeals, recovery and monthly/quarterly trends. Use views, CTEs, windows, conditional aggregates, dates and ranking where warranted. |
| 4 · Power BI | Deliver Executive Overview, Claim Denial Analytics, Insurance Payer Performance, Revenue Leakage and Underpayments, and Recovery Management. Add filtering and drill-through, document Desktop steps and reconcile DAX with SQL. Verify the actual report. |
| 5 · Recovery | Explain flags, amount, deadline, priority, action, owner, status and history per case, with payer and department context. Open cases due within seven days first; separate expired and missing deadlines. Break ties by amount descending then claim ID. C03 precedes C01. Compare oldest-first and largest-balance-first at equal daily capacity: missed deadlines, dollars reviewed and linked cash. |
| 6 · ML | Predict first denial from submission-time information only. Avoid trivial generation rules. Explore features, handle missing/categorical values, split chronologically, compare baseline, logistic regression, random forest and justified XGBoost; tune on validation. Report precision, recall, F1, ROC/PR-AUC, confusion matrix, calibration, capacity and business impact. Explain features and synthetic limitations. |
| 7 · Portfolio | Verify clean checkout; publish architecture/ERD, dictionary, KPIs, setup, screenshots, findings, recommendations, model evaluation, limitations, demo and interview preparation. |

See [Phase 7 acceptance](acceptance.md) for the clean environment, [architecture](architecture.md) for lineage and [case study](case-study.md) for decisions. Career preparation remains separate from the public repository.

### Phase 1 acceptance specification (implemented and verified)

As of **31 March 2026**, all five submissions are in March. Amounts below are USD.

| Claim | First decision | Allowed / patient responsibility | Signed payer transactions | Expected routing |
|---|---|---|---|---|
| C01 | Approved | 8,000 / 500 | 4,000; 2,500 | 1,000 underpayment |
| C02 | Approved | 1,000 / 100 | 900 | Zero gap |
| C03 | Denied | 600 **estimated** / 0 | None | Open missing-authorization review; due 3 April |
| C04 | Pending | NULL / NULL | None | Pending; do not infer zero liability |
| C05 | Approved | 500 / 50 | 500; −50 | Zero gap after reversal |

Acceptance: five claims; four decided, one initially denied (25%), one pending; five transactions and 7,850 net payer payments. Reloading must not alter totals. Quarantine an additional invalid payment for nonexistent C99 with its batch ID and failure reason; exclude it from reports.
