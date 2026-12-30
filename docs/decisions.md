# Decision log

| Decision | Alternative and trade-off |
|---|---|
| PostgreSQL 16 in Compose, named volume, loopback-only port 5433 | Native installation requires host-specific setup; a disposable container alone risks losing records. A volume persists independently but is not a backup. Port 5433 avoids competing with the usual local port 5432. |
| Python 3.12 virtual environment and pinned direct requirements | Global installs are easier to start but mix projects. Install only the driver, test runner and environment reader now; defer BI and ML libraries until needed. |
| Container readiness plus an authenticated host query | A green readiness probe does not prove Python can authenticate to the intended database through the published port. Test both paths. |
| Generate a private local password; commit only an empty template | Shared defaults make demos convenient but risk publishing live credentials. Keep local configuration across restarts. |
| Preserve future directories without placeholder implementations | Communicates ownership of future work without implying there are already business tables, ETL or models. |
