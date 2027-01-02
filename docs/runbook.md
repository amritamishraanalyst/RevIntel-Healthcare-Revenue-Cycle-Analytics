# Windows runbook

## Start on Windows

Install Git, Python 3.12 with the Windows launcher, and Docker Desktop running Linux containers. In PowerShell:

```powershell
git clone https://github.com/amritamishraanalyst/RevIntel-Healthcare-Revenue-Cycle-Analytics.git
cd RevIntel-Healthcare-Revenue-Cycle-Analytics
git switch main
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/init_env.py
docker compose config --quiet
docker compose up -d --wait
.\.venv\Scripts\python.exe -m pytest -q
```

If the py launcher is unavailable, use the full path to your Python 3.12 executable with -m venv .venv. The initializer creates a random local password once; rerunning it preserves existing credentials. DBeaver can connect to PostgreSQL at 127.0.0.1:5433 using the database and user named in the local environment file. If that port is occupied, change POSTGRES_PORT before starting Compose. For another checkout set a distinct COMPOSE_PROJECT_NAME as well to avoid sharing the named volume. The PBIP has its own fixed endpoint. See [Desktop setup](power-bi.md). PostgreSQL uses its bootstrap password only when initializing a fresh volume; editing the file alone does not rotate an existing database password.

Run `docker compose ps` to check readiness. The Python test goes further: it authenticates over the published port, checks the server major version and executes SELECT 1. Stop with `docker compose down`; the named volume survives. Do not add `-v` unless you intend to erase the development database.

## Load and verify the five claims

After starting Compose, run these commands from the repository root:

```powershell
.\.venv\Scripts\python.exe -m scripts.phase1
.\.venv\Scripts\python.exe -m scripts.phase1
.\.venv\Scripts\python.exe -m scripts.phase1 --verify-only
```

The first command creates the tables and loads the synthetic source in one transaction; the second exercises replay; the third reads stored records without loading. Expect 5 claims, 4 decided, 1 denied, $7,850 signed payer cash, $1,000 C01 underpayment and one rejected $75 input. The March financial controls also check $9,500 confirmed allowed, $600 estimated allowed, $650 patient responsibility and $8,850 expected payer responsibility. Replay preserves current claim and denial review statuses, so live routes can change while original financial controls stay fixed. A mismatch aborts the command. Integration tests use rollback-only schemas, not the persistent acceptance tables.

## Generate and verify the synthetic population

With the same local database running, execute the following from the project root.

```powershell
.\.venv\Scripts\python -m scripts.phase2 --seed 42 --size 50000
.\.venv\Scripts\python -m scripts.phase2 --seed 42 --size 50000
Get-Content db/phase2_verify.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U revintel -d revintel
```

Expect 50,000 claims, 236,032 accepted records across all entities, eight rejected payments and zero unexplained dollars. The first run creates phase2_s42_n50000. Replay validates the immutable snapshot and adds an audit entry. Other seeds or sizes create separate schemas. Generated records stay in memory and the local database. See [ETL validation](data-engineering.md) for assumptions, measured performance and failure handling.

## Explore SQL reports

After generating the seed 42 snapshot above, install or refresh the ordinary views.

```powershell
.\.venv\Scripts\python -m scripts.phase3
Get-Content analytics/sql/explore.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U revintel -d revintel
```

In DBeaver refresh the phase3 schema and run [explore.sql](../analytics/sql/explore.sql). Start with the executive view. Use claim_detail for drill-through. The cutoff is December 31, 2025. The installer reads phase2_s42_n50000 and creates reporting views in one transaction. Tests create their own rollback-only data. See [synthetic findings](sql-findings.md), [metrics](kpi-definitions.md) and [validation](validation.md). The $1,627,203.91 outstanding balance includes claims awaiting first payment.

## Power BI dashboard

Open [RevIntel.pbip](../dashboards/powerbi/RevIntel.pbip) in Power BI Desktop after SQL reporting setup. The project uses the default seed-42 PostgreSQL snapshot. See the [model, refresh and acceptance notes](power-bi.md) and [measure dictionary](dax-measures.md). Two refreshes and live DAX reconciliation passed. See [Desktop validation](power-bi.md#desktop-validation) for interaction, performance and export results.

## Recovery management and scheduling

After the SQL reporting setup, create or upgrade the isolated case inventory in place and run the synthetic comparison. No Power BI changes are required.

```powershell
.\.venv\Scripts\python -m scripts.phase5 install
.\.venv\Scripts\python -m scripts.phase5 queue --date 2026-01-01 --capacity 10
.\.venv\Scripts\python -m scripts.phase5 demo
.\.venv\Scripts\python -m scripts.phase5 compare --capacity 100 --days 30
```

The [recovery guide and comparison](recovery.md) describe case updates, evidence and performance. The demo rolls back. Simulated linked cash is a scenario output, separate from the original net payments.

## Initial denial prediction

Use the default snapshot with the local interpreter. Run generation commands in a fresh checkout to preserve existing local evidence. The original evaluation rewrites its local prediction files.

```powershell
.\.venv\Scripts\python -m scripts.phase6
.\.venv\Scripts\python -m scripts.phase6_audit
Get-Content analytics/sql/acceptance.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U revintel -d revintel
```

The last check requires SQL reporting and recovery installation. Read the [validation, held-out results and limitations](denial-risk.md). At ten daily reviews, both learned models identified 85 of 434 initial denials versus 67 for the high-charge rule. These are synthetic pre-submission review results.

## Independent model comparison

After the seed 42 load, follow the [separate frozen study instructions](phase6-1.md#reproduce). Keep those panels separate from the 2025 baseline.
