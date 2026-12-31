# Improvement register

| Improvement | Current limitation and proposed solution | Business value | Technical impact / complexity / cost | Priority, phase and approval |
|---|---|---|---|---|
| Claim- and batch-level reconciliation | A successful connection cannot detect financial errors. Compare stored results to independent expected counts and signed totals, reconcile rejects separately, then replay and compare source identities and payloads. | Detect inflated cash, missed reversals and misassigned payments. | PostgreSQL integration tests and a read-only acceptance check; low complexity, no additional cost. | High, Phase 1, implemented and verified. |
| Staged ingestion with batch controls | Row-by-row comparisons and one writer lock are simple for six inputs but not benchmarked for bulk input. Evaluate set-based validation, indexed joins and an intake ledger keyed by source ID during Phase 2. | Maintain traceability at volume while measuring throughput and preventing cross-disposition duplicates even with multiple ingestion paths. | Schema and loader evolution; medium complexity; no paid service. | High, Phase 2, deferred pending approval. |
