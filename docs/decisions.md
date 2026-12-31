# Decision log

| Decision | Alternative and trade-off |
|---|---|
| PostgreSQL 16 in Compose, named volume, loopback-only port 5433 | Native installation requires host-specific setup; a disposable container alone risks losing records. A volume persists independently but is not a backup. Port 5433 avoids competing with the usual local port 5432. |
| Python 3.12 virtual environment and pinned direct requirements | Global installs are easier to start but mix projects. Install only the driver, test runner and environment reader now; defer BI and ML libraries until needed. |
| Container readiness plus an authenticated host query | A green readiness probe does not prove Python can authenticate to the intended database through the published port. Test both paths. |
| Generate a private local password; commit only an empty template | Shared defaults make demos convenient but risk publishing live credentials. Keep local configuration across restarts. |
| Preserve future directories without placeholder implementations | Communicates ownership of future work without implying there are already business tables, ETL or models. |
| Fixed March snapshot rather than event history | Only submission month and the review deadline were prescribed. Use synthetic March 2 submissions, March 20 payments and a March 21 reversal. First decision and current status are separate columns; mutable adjudication/review histories are not modeled. Do not use this snapshot to infer historical states at other dates. |
| Preserve the invalid source as P06, positive $75 | The invalid amount, transaction IDs and batch label were unspecified. These are synthetic provenance values, not changes to the five valid claims. Input is six transactions totaling $7,925 signed, including the $75 reject. |
| Immutable batch replays | A repeated source ID must match every field including batch; otherwise abort the transaction rather than overwrite or silently skip. Only unknown-claim payments enter quarantine; malformed amounts, broken constraints and conflicting duplicates fail the batch. An advisory transaction lock serializes cooperating loaders, including cross-table duplicate checks. Direct SQL writers are not a supported ingestion path. |
| Separate cohort and batch grain | Aggregate accepted payments per claim through March 31, then join headers. Check for open denials by existence, not a multiplying join. Intake totals group by original payment batch independently of posting date. Preserve signed gaps (including negative overpayments) and NULL where not evaluable. |
