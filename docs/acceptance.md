# Final engineering acceptance | January 1, 2027

**Technical checklist complete (10/10).** Publication is scoped to the Phase 7 feature branch. Merge and release are separate decisions. Times below describe one Windows machine running concurrent checks.

| Check | Status | Evidence |
|---|---|---|
| Phase 6 merge | PASS | Clean ancestry and GitHub refs. Main advanced from 0547dcb to 52681ce by fast-forward. 99 tests passed before (137.08 s) and after (124.11 s). |
| ML reproducibility | PASS | Original rerun and independent environment produced byte-identical JSON and prediction CSV. No retuning. SQL matched held-out rankings. |
| Isolated setup | PASS | New clone, Python 3.12.10 venv, dependency check and separate PostgreSQL 16 service. Setup through pip check took 57.22 s and through database readiness 64.89 s. |
| March | PASS | C01 allowed $8,000 less $500 patient share less $6,500 cash leaves $1,000. C03 precedes C01. Five accepted postings total $7,850 and one $75 reject stays separate. |
| Bulk replay | PASS | Each run had 236,040 input rows, 236,032 accepted, eight rejected ($250) and $0.00 difference. Header versus line discrepancies were zero. |
| Failure recovery | PASS | An interrupted attempt survived as running at baseline after replay. The corrected test detected the absent owner, retained live and unidentifiable rows and kept one accepted batch. |
| SQL and recovery | PASS | Ten reporting views, 9,435 cases, zero chronology violations, 31 early notices excluded, 13 same-day notices retained. Simulation left zero operational actions and receipts. |
| Power BI evidence | PASS | 12 offline tests passed separately in 1.13 s. Reviewed all five pages of the final unfiltered January 1 PDF at export grain. Previous [Desktop checks](phase4-1.md) cover refresh, DAX and interactions. |
| Full regression | PASS | 100 passed in 118.56 s in the isolated environment and 106.99 s on the working branch. |
| Documentation and hygiene | PASS | Local links, output exclusions, source history and dashboard previews reviewed. See limitations below. |

## Reproduction

The audit cloned the published Phase 6 tip and applied the Phase 7 DDL, loader and regression test before the clean run. Those files matched the working branch byte for byte. The following equivalent commands use the published Phase 7 branch directly. Start in a fresh PowerShell session without inherited database settings, choose an unused port and project name, and keep this session for the isolated checks. The [standard setup](runbook.md) uses port 5433 for Desktop.

```powershell
$env:COMPOSE_PROJECT_NAME = 'revintel7audit7c18'
$env:POSTGRES_PORT = '55437'
$env:PYTHONUTF8 = '1'
$folder = Join-Path $env:TEMP ("revintel-" + [guid]::NewGuid())
git clone --single-branch -b phase-7/portfolio-final-delivery https://github.com/amritamishraanalyst/RevIntel-Healthcare-Revenue-Cycle-Analytics.git $folder
Set-Location -LiteralPath $folder
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install --disable-pip-version-check -q -r requirements.txt
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python scripts/init_env.py
docker compose config --quiet
docker compose up -d --wait
docker compose port db 5432
1..2 | ForEach-Object { .\.venv\Scripts\python -m scripts.phase1 }
.\.venv\Scripts\python -m scripts.phase1 --verify-only
1..2 | ForEach-Object { .\.venv\Scripts\python -m scripts.phase2 --seed 42 --size 50000 }
.\.venv\Scripts\python -m scripts.phase3
1..2 | ForEach-Object { .\.venv\Scripts\python -m scripts.phase5 install }
.\.venv\Scripts\python -m scripts.phase5 march
.\.venv\Scripts\python -m scripts.phase5 compare --capacity 100 --days 30
.\.venv\Scripts\python -m scripts.phase6
.\.venv\Scripts\python -m scripts.phase6_audit
Get-Content db/phase2_verify.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U revintel -d revintel
Get-Content analytics/sql/acceptance.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U revintel -d revintel
.\.venv\Scripts\python -m pytest tests -q --tb=short
.\.venv\Scripts\python -m pytest tests/test_phase4.py -q
docker compose stop db
```

The audit invoked the installed Python 3.12 executable directly for venv creation. Compose must show the expected loopback port before loading. A different project name isolates the volume as well as the service. Never share the default project name across concurrent checkouts.

## Independent controls

[Source checks](../analytics/sql/acceptance.sql) grouped signed remittances before joining 50,000 claims. The initial rate was 5,313 / 49,210 = 10.80%. Net receipts were $36,362,335.10. Of $1,627,203.91 open, $1,196,934.37 awaited first payment (73.56%). Denied estimates totaled $3,990,366.44. The worklist contained 3,424 denials and 6,011 approved balances. Supported variance was $142,296.36 on 2,204 cases.

The [three policy results](case-study.md) reproduced for January 2026 at 100 reviews per day. The [four held-out model results](phase6.md) reproduced at all three capacities. At ten slots, hit counts were 57, 67, 85 and 85 for prevalence, high charge, logistic and forest, respectively. All results are synthetic.

CLI elapsed seconds were 14.40 for generation and first load, 9.77 for replay, 1.03 for views, 1.93 and 1.50 for the two recovery installations, 1.53 for comparison, 35.09 for model evaluation and 0.93 for its SQL audit. These figures include startup. They do not describe production throughput.

## Review and boundaries

- **Healthcare analytics hiring manager.** The opening decision and [business case](case-study.md) distinguish awaiting cash, partial gaps, denied estimates and receipts. They quantify observed trade-offs without claiming savings.
- **Data engineer.** Session ownership addresses the reproduced interruption defect. This requires a dedicated connection, relies on the next bootstrap and cannot infer historical ownership. Replay still scans complete snapshots. Additional users, incremental loads or external deployment require a separate design.
- **BI stakeholder.** The five PNGs are direct double-resolution renders of the final Power BI export. The report uses historical claim data. It does not read simulated postings or ML scores. The isolated database on 55437 did not replace Desktop's configured source. No fresh interactive Desktop refresh was claimed.
- **Security.** Reviewed tracked paths and reachable Git history for credential patterns, private keys, connection strings, caches and generated payloads. The password field in the example environment was verified empty. Pattern checks cannot rule out every secret or inspect external disclosures. Keep credentials out of chat and Git. Local credential rotation requires explicit approval and subsequent database and Desktop refresh checks.

## Later verification

Phase 7 merged at b72aebc. The [final follow-up](phase6-1.md) preserves these acceptance figures. Its tests and independent audit are recorded in the [progress ledger](progress.md).
