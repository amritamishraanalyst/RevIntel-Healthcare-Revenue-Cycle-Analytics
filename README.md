# RevIntel — Healthcare Revenue Cycle Analytics

RevIntel is a synthetic-data portfolio project for one fictional US hospital. Its central question is **which claim needs review next, why, and how many dollars are at stake?** Phase 0 provides a working local database and test, not a healthcare dataset, dashboard or trained model.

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

## Repository guide

| Location | Responsibility |
|---|---|
| scripts, tests | Local setup and executable verification |
| config, db | Reserved for non-secret configuration and schema changes |
| data/{raw,processed,quarantine} | Local data stages; payloads stay out of Git |
| src/revintel | Future Python generation, ETL, analytics, recovery and ML modules |
| analytics/sql, dashboards/powerbi, notebooks | Future analytical SQL, reports and exploration |
| docs | [Business scope and architecture](docs/project-overview.md), [verified progress](docs/progress.md), [decisions](docs/decisions.md), [improvements](docs/improvements.md), [data dictionary](docs/data-dictionary.md) and [KPIs](docs/kpi-definitions.md) |

See [agent handoff rules](AGENTS.md) before continuing. Reserved directories do not represent implemented features.
