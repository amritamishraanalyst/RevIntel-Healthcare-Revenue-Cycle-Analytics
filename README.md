# RevIntel | Hospital revenue cycle analytics

**Where should a billing team start on $1.63 million in open payer balances?** In this fictional US hospital, **73.56%** of outstanding dollars were waiting for the first payment. Start by tracing remittances and checking posting delays before opening pricing disputes.

**Python 3.12 · PostgreSQL 16 · Power BI (Power Query and DAX) · scikit-learn · Docker Compose**

RevIntel follows 50,000 synthetic submissions from service lines to signed payments, denials and appeals. It combines a five-page Power BI report with two separate experiments in scheduling investigations and screening claims before submission. All amounts are USD. Payers follow fixed rules, recent claims have shorter follow-up, and no intervention effect or savings were measured.

[Executive case study](docs/case-study.md) &nbsp; / &nbsp; [Five dashboard pages](#power-bi-report) &nbsp; / &nbsp; [Model card](docs/model-card.md) &nbsp; / &nbsp; [Reproduce the analysis](docs/runbook.md) &nbsp; / &nbsp; [Validation evidence](docs/validation.md)

![Power BI Executive Overview showing 50,000 claims, net payments and outstanding balances by payment history](docs/dashboard/overview.png)

## Decisions supported

| Who | Finding through December 31, 2025 | Recommended action |
|---|---|---|
| Revenue cycle manager | $36,362,335.10 net payments against $37,989,539.01 expected from payers, a 95.72% collection ratio | Split the $1,627,203.91 balance by payment history and age. |
| Denial analyst | 5,313 initial denials among 49,210 decisions (10.80%). After overturns, 3,424 remain denied. | Review reasons by payer and department. Keep $3,990,366.44 of estimated allowances separate from approved balances. |
| Billing supervisor | Oak's initial denial rate was 15.08%. Cedar had the largest balance at $551,614.61. | Compare rates, claim volumes and elapsed time before assigning staff. |

## Power BI report

Select a preview for a full-size export. These are the five verified Desktop pages. [Open the project](dashboards/powerbi/RevIntel.pbip) or follow the [refresh and drill-through guide](docs/power-bi.md).

**[1. Executive Overview](docs/dashboard/overview.png)** above connects the collection ratio to payment history. Posting month tracks cash received for the selected submission cohort.

| 2. Denial Analytics | 3. Payer Performance |
|---|---|
| [![Denial rates and reason groups](docs/dashboard/denials.png)](docs/dashboard/denials.png) | [![Payer comparisons and turnaround](docs/dashboard/payers.png)](docs/dashboard/payers.png) |
| Where do first denials cluster? Oak Surgery reached 20.29%. Claims can have multiple reasons. | Which payers take longer? First positive cash averaged 48.1 days for Oak and 22.5 for Cedar among paid claims. |
| **4. Open Balances & Payment Gaps** | **5. Recovery Overview** |
| [![Balances by age and history](docs/dashboard/balances.png)](docs/dashboard/balances.png) | [![Review population and appeal history](docs/dashboard/recovery.png)](docs/dashboard/recovery.png) |
| Which balances need investigation? $394,949.64 across 4,369 partially paid claims warrants checking installments and terms. | What happened after appeal? $1,816,419.56 posted on or after overturns is already included in net payments. |

## How should reviewers spend limited time?

**After adjudication.** The [PostgreSQL worklist](docs/recovery.md) ranks 9,435 investigations using dated evidence, exposure and a stable claim ID. Only 2,204 cases have a documented synthetic variance ($142,296.36). With 100 daily reviews for 30 days, deadline-aware scheduling missed **1,585 fewer deadlines** than largest-first. Largest-first produced more simulated linked cash. The comparison changes with the objective.

**Before submission.** In the [held-out evaluation](docs/model-card.md) the validation-selected forest identified **85 of 434 denials** at ten reviews per day, compared with **67** for a high-charge rule. It caught just **2 of 159 Outpatient denials**. Audit department coverage before considering any operational use.

### Does a more complex model help?

The [independent follow-up study](docs/phase6-1.md) compared seven methods on the same 32,658 later synthetic submissions. At ten daily slots gradient boosting found 727 denials, the original forest 719 and the charge rule 629. The booster gained 23 on one seed and lost 15 on the other. Its paired 95% interval for extra hits was -31 to +49. **Retain the original forest as the reference.**

Allocating half the slots by department volume raised the forest's lowest department recall from 3.00% to 10.63%, at a cost of 39 hits. The study missed its 95% retention requirement for that policy. These panels are independent of the dashboard and the 2025 results.

[![Fresh panel model comparison, precision-recall curves, calibration and stability](docs/phase61-performance.svg)](docs/phase6-1.md)

[Department trade-offs](docs/phase61-coverage.svg) / [Detailed results](docs/phase61-tables.md) / [Reproduction steps](docs/phase6-1.md#reproduce)

## How the numbers are built

```mermaid
flowchart LR
    A[Python generator] --> B[PostgreSQL staging]
    B --> C[Validated claims and events]
    B --> D[Quarantine and audit]
    C --> E[SQL reporting views]
    E --> F[Power BI Import and DAX]
    E --> G[Recovery cases and simulation]
    C --> H[Draft features and separate labels]
    H --> I[Scikit-learn evaluation]
```

Python 3.12 and PostgreSQL 16 in Docker Compose generate a repeatable January 2024 to December 2025 snapshot. COPY staging accepted 236,032 entity records and quarantined eight payments. Claim-level controls reconcile service charges, patient shares, signed reversals and deposits. Replay checks complete records before accepting an unchanged delivery. Ten reporting views cover payer comparisons, A/R aging, denial patterns, appeal outcomes and trends. The separate March fixture makes five edge cases easy to verify by hand.

## Run locally

Install Git, Python 3.12 and Docker Desktop with Linux containers. Use the [Windows runbook](docs/runbook.md) for cloning, first setup, credentials, replay and Power BI. Use a fresh, configured checkout for these PowerShell commands. The baseline model run replaces local prediction files.

```powershell
docker compose up -d --wait
.\.venv\Scripts\python -m scripts.phase1
.\.venv\Scripts\python -m scripts.phase2 --seed 42 --size 50000
.\.venv\Scripts\python -m scripts.phase3
.\.venv\Scripts\python -m scripts.phase5 install
.\.venv\Scripts\python -m scripts.phase5 compare --capacity 100 --days 30
.\.venv\Scripts\python -m scripts.phase6
.\.venv\Scripts\python -m scripts.phase6_audit
.\.venv\Scripts\python -m pytest tests -q
```

The [validation guide](docs/validation.md) separates automated checks from prior Desktop validation. Power BI Desktop is optional for the Python and SQL workflow.

## Repository guide

| Explore | Start here |
|---|---|
| Design and definitions | [Architecture and lineage](docs/architecture.md), [ERD and dictionary](docs/data-dictionary.md), [KPIs](docs/kpi-definitions.md) |
| Data engineering | [Generator and pipeline](src/revintel), [Schemas and controls](db), [ETL evidence](docs/data-engineering.md) |
| Analytics | [SQL](analytics/sql), [Ten findings](docs/sql-findings.md), [DAX](docs/dax-measures.md), [ML evaluation](docs/denial-risk.md) |
| Verification | [Scripts](scripts), [Tests](tests), [Financial controls](analytics/sql/acceptance.sql), [Frozen study protocol](docs/phase6-1-protocol.md) |
