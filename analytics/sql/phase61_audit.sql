-- Temporary inputs contain one row per model, seed and draft.
WITH base AS (
    SELECT *, count(*) OVER (PARTITION BY model,seed,day) AS volume,
           count(*) OVER (PARTITION BY model,seed,day,unit) AS dept,
           row_number() OVER (PARTITION BY model,seed,day,unit ORDER BY score DESC,id) AS position
    FROM pg_temp.predictions
), budgets AS (
    SELECT *, least(k,volume) AS slots,
           CASE policy WHEN 'proportional' THEN least(k,volume)
                       WHEN 'hybrid' THEN least(k,volume)/2 ELSE 0 END AS reserved
    FROM base CROSS JOIN (VALUES (5),(10),(20)) a(k)
    CROSS JOIN (VALUES ('global'),('minimum'),('proportional'),('hybrid')) b(policy)
), quotas AS (
    SELECT model,seed,day,k,policy,unit,
           reserved*dept/volume AS quota,
           reserved-sum(reserved*dept/volume) OVER w AS leftover,
           row_number() OVER (w ORDER BY reserved*dept%volume DESC,unit) AS priority
    FROM budgets WHERE position=1
    WINDOW w AS (PARTITION BY model,seed,day,k,policy)
), ordered AS (
    SELECT *, row_number() OVER (PARTITION BY model,seed,day,k,policy ORDER BY
           CASE WHEN policy='minimum' THEN position=1
                ELSE position<=quota+(priority<=leftover)::int END DESC,
           score DESC,id) AS place
    FROM budgets JOIN quotas USING(model,seed,day,k,policy,unit)
)
SELECT model,k,policy,unit,count(*) FILTER (WHERE place<=slots),
       sum(y) FILTER (WHERE place<=slots),sum(y)
FROM ordered GROUP BY model,k,policy,unit;
