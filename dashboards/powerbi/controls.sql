-- Read-only. First query must yield no differences across all six reporting scopes.
WITH source AS (
    SELECT c.id, p.label AS payer, d.label AS department, c.initial,
           date_trunc('month',c.submitted)::date AS m,
           date_trunc('quarter',c.submitted)::date AS q,
           c.confirmed-c.patient_due AS due, coalesce(x.paid,0) AS net, c.estimate
    FROM phase2_s42_n50000.claims c
    JOIN phase2_s42_n50000.contracts k ON k.id=c.contract
    JOIN phase2_s42_n50000.payers p ON p.id=k.payer
    JOIN phase2_s42_n50000.providers v ON v.id=c.provider
    JOIN phase2_s42_n50000.departments d ON d.id=v.department
    LEFT JOIN (
        SELECT claim,sum(amount) AS paid FROM phase2_s42_n50000.payments
        WHERE posted<=DATE '2025-12-31' GROUP BY claim
    ) x ON c.id=x.claim
), expected AS (
    SELECT CASE grouping(payer,department,m,q)
             WHEN 15 THEN 'executive' WHEN 7 THEN 'payer' WHEN 11 THEN 'department'
             WHEN 13 THEN 'month' WHEN 14 THEN 'quarter' WHEN 5 THEN 'payer month'
           END AS scope,payer,department,coalesce(m,q) AS period,count(*) AS claims,
           count(*) FILTER(WHERE initial='denied') AS denied,
           count(*) FILTER(WHERE initial<>'pending') AS decided,
           sum(due) AS payer_due,sum(net) AS net,sum(estimate) AS estimated,
           sum(greatest(due-net,0)) AS outstanding
    FROM source GROUP BY GROUPING SETS ((),(payer),(department),(m),(q),(payer,m))
), reference AS (
    SELECT scope,payer,department,period,claims,denied,decided,payer_due,net,estimated,outstanding
    FROM phase3.scorecard
)
(TABLE expected EXCEPT ALL TABLE reference)
UNION ALL (TABLE reference EXCEPT ALL TABLE expected);

-- Match the DAX validation result by payer and submission month.
SELECT payer,to_char(period,'YYYY-MM') AS month,claims,denied,payer_due,net,outstanding
FROM phase3.scorecard WHERE scope='payer month' ORDER BY payer,period;

-- Direct claim-grain checks, including a combined filter and a multi-reason union.
SELECT count(*) AS claims,sum(net) AS cash,sum(outstanding) AS outstanding
FROM phase3.claim_detail
WHERE payer='Elm' AND department='Imaging' AND cohort_month='2025-06-01';

SELECT count(*),sum(estimate) FROM phase3.claim_detail c WHERE EXISTS (
 SELECT 1 FROM phase2_s42_n50000.denials d WHERE d.claim=c.claim_id
 AND reason IN ('Eligibility','Coding')
);

SELECT * FROM phase3.executive;
SELECT * FROM phase3.ar_aging;
SELECT * FROM phase3.performance ORDER BY scope,payer,department;
SELECT unit,period,claims,cohort_net,posted_net FROM phase3.trends ORDER BY unit,period;

-- Phase 4.1. Review membership is a union at claim grain.
SELECT count(*) FILTER (WHERE status='denied') AS current_denials,
       count(*) FILTER (WHERE status='denied' OR outstanding>0) AS review_claims,
       count(days_to_first_payment) AS paid_claims
FROM phase3.claim_detail;

SELECT payer, dense_rank() OVER (ORDER BY outstanding DESC) AS balance_rank,
       net / NULLIF(sum(net) OVER (), 0) AS selected_share, outstanding
FROM phase3.performance
WHERE scope='payer' AND payer IN ('Elm','Oak');

SELECT claim_id, initial, status, outstanding, estimate, balance_class
FROM phase3.claim_detail WHERE claim_id IN (7,8,30,35) ORDER BY claim_id;

SELECT posted_net, cohort_net FROM phase3.trends
WHERE unit='month' AND period=DATE '2025-12-01';
