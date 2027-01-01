-- Run after python -m scripts.phase5 install. No writes.
SELECT priority,count(*) AS cases,sum(outstanding) AS snapshot_open,
       sum(denied_estimate) AS estimates,count(potential) AS supported,sum(potential) AS potential
FROM phase5.worklist_on('2026-01-01')
GROUP BY ROLLUP(priority) ORDER BY priority;

SELECT * FROM phase5.daily_queue('2026-01-01',100) ORDER BY queue_rank;
SELECT * FROM phase5.recovery_control ORDER BY review_status,category;
SELECT * FROM phase5.compare(100,30);

-- Never join event values straight onto repeated claim exposures.
SELECT count(*) AS entries,count(DISTINCT payment_id) AS unique_entries,
       sum(signed_usd) AS linked_net,
       sum(signed_usd) FILTER (WHERE confirmation_ref IS NOT NULL) AS confirmed_net
FROM phase5.scenario_cash('deadline',100,30);

EXPLAIN (ANALYZE, BUFFERS) SELECT * FROM phase5.worklist_on('2026-01-01') ORDER BY queue_rank;
EXPLAIN (ANALYZE, BUFFERS) SELECT * FROM phase5.compare(100,30);

SELECT disposition, count(*) AS cases,
       count(*) FILTER (WHERE deadline=eligible_on) AS same_day,
       count(*) FILTER (WHERE deadline IS NOT NULL AND
                         (eligible_on IS NULL OR deadline<eligible_on)) AS violations
FROM phase5.deadline_audit GROUP BY disposition ORDER BY disposition;
