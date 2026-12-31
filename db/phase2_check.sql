-- Any row is a blocking discrepancy. Never join raw one-to-many facts together.
WITH services AS (
    SELECT claim, sum(charge) AS charges, sum(fee) AS fees
    FROM lines GROUP BY claim
), cash AS (
    SELECT claim, count(*) AS n, sum(amount) AS net,
           sum(least(0,amount)) AS reversals
    FROM payments GROUP BY claim
), cases AS (
    SELECT d.claim, count(*) AS reasons, count(a.id) AS filed,
           bool_or(a.outcome='overturned') AS won, min(a.filed) AS filing
    FROM denials d LEFT JOIN appeals a ON a.denial=d.id GROUP BY d.claim
), actual AS (
    SELECT c.id, c.billed, s.fees, c.confirmed, c.estimate, c.patient_due,
           coalesce(p.n,0), coalesce(p.net,0), coalesce(p.reversals,0)
    FROM claims c LEFT JOIN services s ON s.claim=c.id LEFT JOIN cash p ON p.claim=c.id
)
SELECT 'claim control' AS issue FROM (
    (TABLE actual EXCEPT ALL TABLE controls)
    UNION ALL (TABLE controls EXCEPT ALL TABLE actual)
) differences
UNION ALL
SELECT 'contract overlap' FROM contracts a JOIN contracts b
  ON a.payer=b.payer AND a.id<b.id AND a.starts<=b.ends AND b.starts<=a.ends
UNION ALL
SELECT 'coverage or header' FROM claims c
JOIN patients p ON p.id=c.patient JOIN contracts k ON k.id=c.contract
LEFT JOIN services s ON s.claim=c.id
WHERE p.payer<>k.payer OR c.service NOT BETWEEN k.starts AND k.ends
   OR c.billed IS DISTINCT FROM s.charges OR coalesce(c.confirmed,c.estimate,s.fees)<>s.fees
UNION ALL
SELECT 'service line' FROM lines l JOIN claims c ON c.id=l.claim
JOIN contracts k ON k.id=c.contract JOIN procedures p ON p.id=l.procedure_id
JOIN providers v ON v.id=c.provider
WHERE v.department<>p.department OR l.charge<>l.units*p.price OR l.fee<>round(l.charge*k.pct/100,2)
UNION ALL
SELECT 'denial chronology' FROM denials d JOIN claims c ON c.id=d.claim
LEFT JOIN appeals a ON a.denial=d.id
WHERE d.occurred IS DISTINCT FROM c.decided OR a.filed<d.occurred OR a.filed>DATE '2025-12-31'
UNION ALL
SELECT 'claim state' FROM claims c LEFT JOIN cases d ON d.claim=c.id
LEFT JOIN actions f ON f.claim=c.id AND f.kind='appeal'
LEFT JOIN actions r ON r.claim=c.id AND r.kind='review'
WHERE (c.initial='denied')<>(d.claim IS NOT NULL) OR d.filed>1
   OR c.status<>CASE WHEN d.won THEN 'approved' ELSE c.initial END
   OR f.occurred IS DISTINCT FROM d.filing
   OR (d.filing IS NOT NULL AND (r.occurred IS NULL OR r.occurred>d.filing))
   OR (r.id IS NOT NULL AND (d.claim IS NULL OR r.occurred<c.decided OR r.occurred>DATE '2025-12-31'))
UNION ALL
SELECT 'repeated reversal' FROM payments WHERE amount<0 GROUP BY claim HAVING count(*)>1
UNION ALL
SELECT 'unmatched reversal' FROM payments r
LEFT JOIN payments p ON p.claim=r.claim AND p.posted<r.posted AND p.amount=-r.amount
WHERE r.amount<0 AND p.id IS NULL
LIMIT 1;
