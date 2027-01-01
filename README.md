# RevIntel — Healthcare Revenue Cycle Analytics

RevIntel is a synthetic-data portfolio project for one fictional US hospital. Its central question is **which claim needs review next, why, and how many dollars are at stake?** A five-claim fixture validates reconciliation. The Power BI report covers 50,000 synthetic submissions through December 31, 2025.

## Start on Windows

Install Git, Python 3.12 with the Windows launcher, and Docker Desktop running Linux containers. In PowerShell:

```powershell
git clone https://github.com/amritamishraanalyst/RevIntel-Healthcare-Revenue-Cycle-Analytics.git
cd RevIntel-Healthcare-Revenue-Cycle-Analytics
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/init_env.py
docker compose config --quiet
docker compose up -d --wait
.\.venv\Scripts\python.exe -m pytest -q
```

The initializer creates a random local password once; rerunning it preserves existing credentials. DBeaver can connect to PostgreSQL at 127.0.0.1:5433 using the database and user named in the local environment file. If that port is occupied, change POSTGRES_PORT before starting Compose. PostgreSQL uses its bootstrap password only when initializing a fresh volume; editing the file alone does not rotate an existing database password.

Run `docker compose ps` to check readiness. The Python test goes further: it authenticates over the published port, checks the server major version and executes SELECT 1. Stop with `docker compose down`; the named volume survives. Do not add `-v` unless you intend to erase the development database.

## Load and verify the five claims

After starting Compose, run these commands from the repository root:

```powershell
.\.venv\Scripts\python.exe -m scripts.phase1
.\.venv\Scripts\python.exe -m scripts.phase1
.\.venv\Scripts\python.exe -m scripts.phase1 --verify-only
```

The first command creates the tables and loads the synthetic source in one transaction; the second exercises replay; the third reads stored records without loading. Expect 5 claims, 4 decided, 1 denied, $7,850 signed payer cash, $1,000 C01 underpayment and one rejected $75 input. The March financial controls also check $9,500 confirmed allowed, $600 estimated allowed, $650 patient responsibility and $8,850 expected payer responsibility. Replay preserves current claim and denial review statuses, so live routes can change while original financial controls stay fixed. A mismatch aborts the command. Integration tests use rollback-only schemas, not the persistent acceptance tables.

## Generate and verify the Phase 2 population

With the same local database running, execute the following from the project root.

```powershell
.\.venv\Scripts\python -m scripts.phase2 --seed 42 --size 50000
.\.venv\Scripts\python -m scripts.phase2 --seed 42 --size 50000
Get-Content db/phase2_verify.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U revintel -d revintel
```

Expect 50,000 claims, 236,032 accepted records across all entities, eight rejected payments and zero unexplained dollars. The first run creates phase2_s42_n50000. Replay validates the immutable snapshot and adds an audit entry. Other seeds or sizes create separate schemas. Generated records stay in memory and the local database. See [Phase 2 acceptance](docs/phase2.md) for assumptions, measured performance and failure handling.

## Explore Phase 3 SQL reports

After generating the default Phase 2 snapshot above, install or refresh the ordinary views.

```powershell
.\.venv\Scripts\python -m scripts.phase3
Get-Content analytics/sql/explore.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U revintel -d revintel
```

In DBeaver refresh the phase3 schema and run [explore.sql](analytics/sql/explore.sql). Start with the executive view. Use claim_detail for drill-through. The cutoff is December 31, 2025. The installer reads phase2_s42_n50000 and creates reporting views in one transaction. Tests create their own rollback-only data. See [synthetic findings](docs/phase3-findings.md), [metrics](docs/kpi-definitions.md) and [validation](docs/progress.md). The $1,627,203.91 outstanding balance includes claims awaiting first payment.

## Phase 4 Power BI dashboard

Open [RevIntel.pbip](dashboards/powerbi/RevIntel.pbip) in Power BI Desktop after Phase 3 setup. The project uses the default seed-42 PostgreSQL snapshot. See the [model, refresh and acceptance notes](docs/phase4.md) and [measure dictionary](docs/phase4-measures.md). Two refreshes and live DAX reconciliation passed. See the [Phase 4.1 acceptance ledger](docs/phase4-1.md) for interaction, performance and export results.

## Phase 5 recovery management

After the Phase 3 setup, create or upgrade the isolated case inventory in place and run the synthetic comparison. No Power BI changes are required.

```powershell
.\.venv\Scripts\python -m scripts.phase5 install
.\.venv\Scripts\python -m scripts.phase5 queue --date 2026-01-01 --capacity 10
.\.venv\Scripts\python -m scripts.phase5 demo
.\.venv\Scripts\python -m scripts.phase5 compare --capacity 100 --days 30
```

The [recovery guide and comparison](docs/phase5.md) describe case updates, evidence and performance. The demo rolls back. Simulated linked cash is a scenario output, separate from the original net payments.

## Phase 6 denial prediction

After loading the default Phase 2 snapshot, run `python -m scripts.phase6` and `python -m scripts.phase6_audit` inside the project environment. Read the [validation, held-out results and limitations](docs/phase6.md). At ten daily reviews, both learned models identified 85 of 434 initial denials versus 67 for the high-charge rule. These are synthetic pre-submission review results.

## Repository guide

| Location | Responsibility |
|---|---|
| scripts, tests | Local setup and executable verification |
| config, db | Non-secret configuration space, schema DDL, routing and acceptance queries |
| data/{raw,processed,quarantine} | Local data stages; payloads stay out of Git |
| src/revintel | Synthetic generator, bulk ETL, recovery workflow and denial prediction |
| analytics/sql | Phase 3 reporting and Phase 5 worklist, evidence and strategy queries |
| dashboards/powerbi | Local Power BI project, DAX and PostgreSQL controls |
| notebooks | Reserved for later work |
| docs | [Business scope and architecture](docs/project-overview.md), [verified progress](docs/progress.md), [decisions](docs/decisions.md), [improvements](docs/improvements.md), [data dictionary](docs/data-dictionary.md) and [KPIs](docs/kpi-definitions.md) |

See [agent handoff rules](AGENTS.md) before continuing. Reserved directories do not represent implemented features.
