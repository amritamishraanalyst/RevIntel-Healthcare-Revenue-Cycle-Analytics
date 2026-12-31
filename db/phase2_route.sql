CREATE TEMP TABLE routed ON COMMIT DROP AS
WITH repeated AS (
    SELECT id, CASE WHEN count(DISTINCT (claim,posted,amount)) > 1
                    THEN 'conflict' ELSE 'duplicate' END AS issue
    FROM st_payments GROUP BY id HAVING count(*) > 1
)
SELECT p.*, CASE
    WHEN p.id IS NULL OR p.claim IS NULL OR p.posted IS NULL OR p.amount IS NULL THEN 'missing field'
    WHEN r.issue IS NOT NULL THEN r.issue
    WHEN c.id IS NULL THEN 'unknown claim'
    WHEN p.amount = 0 OR p.amount <> round(p.amount,2)
         OR p.amount NOT BETWEEN -999999999999.99 AND 999999999999.99 THEN 'invalid amount'
    WHEN p.posted < c.submitted OR p.posted > DATE '2025-12-31' THEN 'chronology'
    WHEN c.status <> 'approved' THEN 'ineligible'
    WHEN p.posted < coalesce(a.resolved, c.decided) THEN 'chronology'
END AS reason
FROM st_payments p
LEFT JOIN repeated r ON r.id=p.id
LEFT JOIN claims c ON c.id=p.claim
LEFT JOIN (SELECT d.claim, a.resolved FROM appeals a JOIN denials d ON d.id=a.denial
           WHERE a.outcome='overturned') a ON a.claim=c.id;
