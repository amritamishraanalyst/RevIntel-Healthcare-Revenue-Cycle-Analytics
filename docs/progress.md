# Verified project progress

## Phase 0 — initialization

**16/16 deliverables verified (100%); none open.** This historical checkpoint closed the first of eight phases. Milestones count whole phases, not effort.

| # | Deliverable | Evidence |
|---|---|---|
| 1 | Development environment | Windows NT 10.0.26300, Python 3.12.10, pip 25.0.1, Git 2.56.1.windows.2, Docker CLI/Engine 29.8.0, Compose 5.5.1. |
| 2 | Official repository connection | Empty official repository cloned directly into the empty workspace; origin fetch/push URLs matched, on main. Remote read verified; write status tracked separately below. |
| 3 | Project structure | Proposed directories present; reserved paths contain markers, not fake implementations. |
| 4 | Isolated Python | Created local .venv with Python 3.12. |
| 5 | Dependencies | Pinned Psycopg binary, pytest and python-dotenv installed; pip check found no broken requirements. |
| 6 | Ignore rules | Git excludes tested local environment, venv and sample raw path. Docker excludes secrets and local data from build context. |
| 7 | Local settings | Random password generated in ignored .env; repeat setup preserved it. |
| 8 | Compose | Quiet config validation passed; database port published only on loopback. |
| 9 | Persistence | PostgreSQL cluster identifier unchanged across forced container replacement with named volume retained. |
| 10 | Readiness | Compose waited successfully; db healthy. Server reported PostgreSQL 16.16. |
| 11 | Host integration | Python authenticated; server major 16 and SELECT 1 returned (1,). Pytest: 1 passed, repeated successfully after replacement. |
| 12 | README | Windows setup, structure, shutdown and credential behavior documented. |
| 13 | Context | Agent rules, roadmap, acceptance dataset specification, decision log, dictionary, KPI definitions and improvement register created. |
| 14 | Tracking | This ledger separates local evidence from remote publication. |
| 15 | Diagram | Mermaid target architecture in project overview; implementation boundary labeled. |
| 16 | Commits and verified pushes | **Verified.** Foundation 301b813 and context e56ce4c were published on main under amritamishraanalyst. Remote main matched local HEAD at e56ce4ccf3731685b5c1f68420c1873c7ef694c9 after the initial push. |

**Changed files:** root setup and ignore files, directory markers, [environment initializer](../scripts/init_env.py), [database test](../tests/test_database.py), [README](../README.md), [AGENTS](../AGENTS.md) and the six context documents in this directory. Initial checkout contained no tracked files. No tables, claims, analytics, models or dashboards were created.

## Phase 1 — implementation and acceptance

**7/7 engineering gates passed; 2/8 roadmap phases (25%) including this delivery.** Base: 9f704f1; delivery branch: phase-1/claims-reconciliation. Use Git history for the delivery commit.

| Gate | Evidence |
|---|---|
| 1. Schema and constraints | Four tables; exact money, PK/FK, status and value checks. Direct invalid inserts/updates rejected in integration tests. |
| 2. Source ingestion | Five synthetic headers, one open denial, six signed payment inputs. Unknown C99 quarantined with batch, amount and reason. |
| 3. Claim controls | C01 paid 6,500 / gap 1,000; C02 paid 900 / gap zero; C03 denial review, estimated 600; C04 pending with unknown amounts; C05 paid 450 / gap zero. |
| 4. Batch controls | Five claims, four decided, one initial denial (25%); five accepted payments, +7,900 and -50 = 7,850; one reject of 75. Input controls: 6 transactions, 7,925 signed. |
| 5. Replay and atomicity | Two loads and verify-only matched. Conflicting accepted or rejected records abort; even a preceding valid insert rolls back. |
| 6. Fault detection | Isolated offsetting penny shifts across claims failed claim reconciliation despite unchanged batch cash. Within-claim offsets failed source checks. Altered rejected amount failed batch reconciliation. |
| 7. Independent verification | Direct psql inspection of stored headers, signed payment sums, denial and quarantine matched. Existing connectivity test retained. |

**Commands and outcomes:** baseline: python -m pytest -q (1 passed); first sandbox-only run could not reach PostgreSQL (1 failed, 17 setup errors). Host run: 18 passed; expanded suite: 21 passed. Ran python -m scripts.phase1 twice and python -m scripts.phase1 --verify-only, all successful. Independent queries ran via docker compose exec -T db psql -U revintel -d revintel. A dependency traceback exposed the local-only credential during the blocked run; it was rotated and connectivity reverified. Pytest now defaults to short error lines.

**Files:** schema and March query under db; fixture and transactional CLI under scripts; PostgreSQL integration coverage under tests; pytest configuration, README, agent handoff and project documentation. No new dependency.

## Phase 1.1 corrective verification

All four review items addressed on phase-1/claims-reconciliation from 20b8cec. Roadmap remains 2/8 phases.

- Baseline PostgreSQL 16 suite passed 21/21, even with C01 changed to $8,100 allowed and $600 patient. Reversing payments or shuffling with seed 42 each produced 12 failures and 9 passes. Closing D01 or changing C03 to Approved separately caused duplicate conflicts.
- After correction, python -m pytest -q passed 31/31 each with original, reversed and seeded shuffled payments. The order test compares all four stored tables, reconciliation and financial results in isolated schemas. Repeating the deliberately corrupted C01 run now triggered 20 failures as expected. Regression tests also detect compensating C02 changes that hide the error in every total.
- Two CLI loads and verify-only matched independent psql checks. Confirmed $9,500, estimated $600, patient $650, payer due $8,850, net paid $7,850 and positive shortfall $1,000. Five accepted payments and one $75 P06 reject reconcile to $7,925 signed input. See the decision log for the earlier P99 proposal.
- Status changes survived replay. Conflicting financial terms, denial reason and payment duplicates were rejected. Rollback and disposition checks passed. Second review added missing-row protection and separate aggregate fault coverage, and exercised fixture reordering during verification.
- Files changed include db/march_financials.sql, scripts/phase1.py, tests/test_phase1.py, README and supporting docs. No schema migration. Controls cover the fixed five-claim fixture only. No status history or recovery workflow.

Phase 1 merged by fast-forward from 9f704f1 to 85ba310c276006efbadf3f9b8fc71869783ce4b2. GitHub main matched. The original branch remains. All 31 tests passed before and after merge, with two loads and verification matching.

## Phase 2 delivery

Six engineering gates passed on phase-2/data-engineering-etl. Three of eight roadmap phases implemented. Phase 2 was subsequently merged.

| Gate | Evidence |
|---|---|
| Reproducibility | Seed 42, 50,000 claims, January 2024 through December 2025, deterministic and permutation tests |
| Relationships | Twelve entities, dated contracts, service consistency, signed cash, review and appeal history |
| Bulk ETL | COPY, isolated staging, set validation, indexed relationships and attempt audit |
| Integrity | 236,040 inputs, 236,032 accepted, eight rejects totaling $250, zero unexplained USD. Independent psql matched. |
| Tests and review | 50 passed in 12.73 seconds including all 31 baseline tests. Fixed half-cent rounding, nested staging cleanup and fractional reject verification. Added offsetting installment protection. |
| Scale | Four committed full passes plus final isolated load and replay. [Benchmarks, limitations and reproducibility](phase2.md). |

Implementation spans scripts/phase2.py, src/revintel/data_generation, src/revintel/etl, db/phase2*.sql and tests/test_phase2.py. No new dependencies.

## Phase 3 SQL business analytics

Phase 2 fast-forwarded main to 168d4943aa8ea63d34a82cb2e3a60fc4d89d134c. GitHub matched and the original branches remain. PostgreSQL passed 50 tests before merge and 50 on main. Seed 42 replay retained 50,000 claims and a zero-dollar difference.

Phase 3 engineering gates passed on phase-3/sql-business-analytics. Four of eight phases implemented. Merge pending.

| Gate | Evidence |
|---|---|
| Reporting | scripts/phase3.py installs ten views from analytics/sql. Phase 1 and 2 sources unchanged. |
| Independent reconciliation | Direct source SQL and executive agree on $80,048,705.90 billed, $44,157,349.21 confirmed, $3,990,366.44 estimated, $6,167,810.20 patient, $37,989,539.01 payer, $36,362,335.10 net, $1,627,203.91 difference. 1,459 unposted approvals account for $1,196,934.37. |
| Manual validation | Last two queries in [explore.sql](../analytics/sql/explore.sql) independently matched Elm June 2025. 514 submissions and decisions, 63 initial denials, $365,559.94 payer due, $362,025.75 net, $3,534.19 outstanding. |
| Automated checks | python -m pytest -q passed 61 tests in 28.37 seconds. Eleven new tests rebuild the full dataset and use rollback-only edge fixtures. Coverage includes every claim, repeated reasons, independent cash and service totals, ratios, scope totals, aging endpoints, appeals, reversal and credit cases, windows and cutoff. |
| Review | Qualified an ambiguous start date, verified explicit post-resolution filtering, separated credits and reversal balances and measured recurring reasons by affected months. The eligibility measure counts reasons, not repeat decisions. No fabricated recovery or deadline. |
| Findings and documentation | [Ten synthetic findings](phase3-findings.md), KPI definitions, dictionary, architecture, decision log and improvement register updated. |

Local PostgreSQL 16 EXPLAIN (ANALYZE, BUFFERS) for SELECT * from each view measured executive 541.061 ms, performance 479.351 ms, trends 279.147 ms, denial_patterns 90.150 ms and ar_aging 98.594 ms. Executive and performance wrote 807 temporary blocks each. An earlier transaction-local 32 MB work_mem trial reduced those writes to zero but changed executive from 491.767 to 594.171 ms and performance from 478.854 to 504.020 ms. No persistent tuning applied. Individual observations are not latency guarantees.

Next action is approval to merge Phase 3. No Phase 4 work started.

## Phase 4 and 4.1 acceptance

Phase 3 merged by fast-forward on main to cf669fa76a630993fc2929bb5a5f7eacdfd21114. All ten views were queried and 61 tests passed before and after the merge.

The five-page [Power BI project](phase4.md) adds a claim-centered import model and separate posting and submission calendars. Desktop validation identified case-insensitive field collisions, missing button text, regional number formatting, truncated reason names, rounded small balances and a reset issue. The final build uses separate source field names, explicit US display labels, continuous month axes, native Clear slicers and a Back action on Recovery.

Two refreshes were verified. After the controlled refresh, 16 query sets agreed with PostgreSQL or the specified blank rules and two additional queries verified display and detail context. The [acceptance ledger](phase4-1.md) records the 96 payer-month groups, overlapping reasons, dashboard interactions, performance trace and visual review.

The fourth revised export passed on every page. The user confirmed the remaining Desktop checks including claim 8, Back, Clear slicers and Tab. Five of eight roadmap phases have passed acceptance through Phase 4. Phase 4 remains on its feature branch. Merge and Phase 5 require separate approval.

## Phase 5 acceptance

Phase 4 fast-forwarded main from cf669fa to 4a40668ed58d6dddf977857208ea4220276edee5. GitHub matched. All 73 tests passed before (31.24 s) and after (30.36 s) the merge. The dashboard files are unchanged in Phase 5.

| Check | Result | Evidence |
|---|---|---|
| December source | PASS | 50,000 claims, $36,362,335.10 net, 9,435 distinct cases. 3,424 denials with $3,990,366.44 estimated and 6,011 approved balances totaling $1,627,203.91. |
| Balance components | PASS | Awaiting $1,196,934.37, partial $394,949.64 and reversal history $35,319.90. |
| March regression | PASS | C03 before C01, intact $1,000 gap, two balanced claims and C04 pending. |
| Workflow and integrity | PASS | Real PostgreSQL replay, source drift, stage, ownership, signed evidence, capacity, deadline boundaries, timing and rollback checks. |
| Strategy and performance | PASS | [Comparison and measured benchmark](phase5.md). Independent calculation matched all 28,305 scenario rows. |
| Integrated tests | PASS | 89 passed including 16 Phase 5 cases. Explicit tests directory run took 46.76 s. Default discovery passed in 43.60 s after retiring a duplicate ignored local scratch test. |

Review corrected schema search path leakage, same-day capacity accounting and out-of-order replacement receipts. The operational demo rolled back. No generated data was added to Git. Six of eight phases have passed acceptance through Phase 5. Phase 5 merge and Phase 6 require fresh approval.

## Phase 5.1 acceptance

- PASS. At 26f4c3b the 89-test suite passed despite 31 deadlines before eligibility. The corrected installation and replay have zero violations. All 93 tests passed in 58.05 seconds, including 20 recovery tests. A populated legacy fixture retained its case table, actions, owner and receipt through rollback, upgrade and replay. Conflicting legacy evidence failed closed.
- PASS. Source controls remain 50,000 claims, 9,435 cases, 3,424 current denials, 6,011 approved open balances, $1,627,203.91 outstanding, $3,990,366.44 estimated denials and $36,362,335.10 net receipts. Supported potential remains $142,296.36 across 2,204 cases.
- PASS. Second review checked source chronology independently at claim grain, duplicate and transition guards, cutoff isolation, common response draws, SQL timing, migration safety and configuration hygiene. Independent Python matched all 28,305 corrected scenario rows. See [results and limitations](phase5.md). No Phase 2-4 changes.
- [Read-only Phase 6 assessment](phase6-readiness.md) complete. Approval received for the Phase 5 fast-forward and Phase 6 implementation.

## Phase 6 acceptance

- PASS. Phase 5.1 fast-forwarded to 0547dcb on main with 93 tests passing before (74.27 s) and after (56.36 s). GitHub main matched the local commit. Work continued on phase-6/denial-risk-prediction.
- PASS. Isolated source rebuild, draft feature checks, mature chronological labels, validation selection and daily capacity controls. All 99 tests passed in 134.78 s. The initial audit and test assumed 20 available drafts every day. Corrected both checks for two 14-claim days. No model or source change was needed.
- PASS. Validation-only results matched the full run before test scoring. A second process reproduced identical report and prediction files. Dependency checks passed with the pinned 1.7.2 scikit-learn wheel. Python 3.12.10, NumPy 2.6.0 and SciPy 1.18.1 were used locally.
- PASS. Second engineering review traced each feature back to the draft, reviewed chronological calibration and split isolation, and independently reconciled held-out scores in SQL. In-memory corruption probes rejected duplicate IDs, a mismatched date, incorrect Brier loss and overstated review volume.
- [Model results and limitations](phase6.md). The validation-selected forest and logistic tied at 85 hits at ten reviews per day. Weak discrimination, uneven coverage and limited synthetic history prevent a deployment recommendation. No XGBoost run was justified.

Seven of eight phases passed technical acceptance at this checkpoint. Phase 6 merge and Phase 7 were subsequently approved.

## Phase 7 portfolio delivery

- PASS. Phase 6 fast-forwarded from 0547dcb to 52681ce and remote main matched. Pre-merge and post-merge runs each passed 99 tests. The locked model report and predictions reproduced exactly.
- PASS. The isolated clone and working tree each passed 100 tests after session-aware interrupted attempt handling. [Acceptance evidence](acceptance.md) includes reconciliation, timing, dashboard scope and the security review.
- PASS. [Case study](case-study.md), [lineage](architecture.md), [model card](model-card.md), five export previews and [runbook](runbook.md) completed. Personal interview and job application material remains local.

All eight technical phases passed their acceptance checks. Phase 7 merge and the final Phase 6.1 enhancement were subsequently approved.

## Phase 6.1 | Final planned enhancement

- PASS. Main fast-forwarded from 52681ce to b72aebc and matched GitHub. All 100 tests passed before (106.07 s) and after (111.52 s). Original model artifacts matched byte for byte. All five portfolio exports and 144 local references were checked before merge.
- PASS. Locked study with two later synthetic seeds, 32,658 claims, 3,572 initial denials and 488 daily queues. [Report](phase6-1.md) and [tables](phase61-tables.md). Retain the original forest. The model replacement and coverage safeguards were not met.
- PASS. 120 tests passed including the original regression suite and 20 new checks. Independent PostgreSQL reconstruction matched all 420 allocation groups. Financial controls and deadline chronology passed. No existing reporting data or Power BI files changed.

Merge of Phase 6.1 requires explicit approval. No further phases are scheduled.
