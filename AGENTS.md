# RevIntel agent handoff

At session start read this file, [project overview](docs/project-overview.md) and [progress](docs/progress.md). Work only in the explicitly approved phase. Phases 1 through 7 are merged. Phase 6.1 is the final planned enhancement. Its merge needs explicit approval. Preserve the frozen evaluation and historical baseline.

- Use only synthetic records for one fictional US hospital; report in USD. Never introduce real identifiers, clinical information or payer records.
- Keep Python and SQL readable, local and reproducible. Use Python Decimal and PostgreSQL NUMERIC for money, never float. Group transactions to claim grain before joining. Keep signed reversals, unknowns and source identifiers.
- Separate first decision from current status; distinguish denied, pending and underpaid. Exclude pending claims from the initial denial denominator. Undefined rates are NULL. Estimates are not receipts, balances are not realized losses.
- Test repeated imports and reconciliation; preserve rejected records with batch and reason. For models, use submission-time features and chronological splits. Do not present synthetic performance as real-world evidence.
- Explain business purpose, implementation, files and actual test results. Update progress, decisions, dictionary and KPI definitions as applicable. Record proposed improvements with value, trade-offs, cost, complexity, priority and phase. Seek approval before significant expansion or new services.
- Inspect branch, working tree, remote and authentication before edits; preserve existing work. Use the official repository in the overview. Prefer feature branches for substantial work; review diffs, stage only relevant files, test, commit logical units, push normally and verify remote hashes. Never force push, delete branches or commit secrets, environments, volumes or generated datasets.
- No claims of dashboards, model results or passing tests without evidence. Provide progress against documented criteria, limitations and one next action; stop at phase boundaries.
