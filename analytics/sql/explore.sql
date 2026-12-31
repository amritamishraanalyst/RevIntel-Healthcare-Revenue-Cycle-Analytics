SELECT * FROM phase3.executive;
SELECT balance_class,count(*),sum(outstanding),sum(net) FROM phase3.claim_detail GROUP BY 1;
SELECT * FROM phase3.ar_aging ORDER BY outstanding DESC;
SELECT scope,payer,department,claims,denied,round(100*denial_rate,2),round(mean_payment_days,2),paid_claims,net,outstanding,round(100*net_share,2),potential_underpayment FROM phase3.performance ORDER BY scope,balance_rank;
SELECT reason,sum(affected_claims),sum(associated_estimate) FROM phase3.denial_patterns GROUP BY reason;
SELECT * FROM phase3.appeal_effectiveness WHERE scope='payer';
SELECT * FROM phase3.trends WHERE period>='2025-10-01' ORDER BY unit,period;
SELECT count(*) FROM phase3.claim_detail WHERE reason_count>1;
SELECT payer,department,reason,affected_claims,affected_months FROM phase3.denial_patterns ORDER BY affected_claims DESC LIMIT 5;
SELECT count(*),sum(outstanding) FROM phase3.claim_detail WHERE postings=0 AND outstanding>0 AND cohort_month='2025-12-01';
-- Manual cross-check. Compare these last two rows, calculated through different paths.
SELECT claims,denied,decided,payer_due,net,outstanding FROM phase3.scorecard WHERE scope='payer month' AND payer='Elm' AND period='2025-06-01';
WITH sample AS (
 SELECT c.* FROM phase2_s42_n50000.claims c
 JOIN phase2_s42_n50000.contracts k ON k.id=c.contract
 JOIN phase2_s42_n50000.payers p ON p.id=k.payer
 WHERE p.label='Elm' AND c.submitted BETWEEN DATE '2025-06-01' AND DATE '2025-06-30'
), paid AS (
 SELECT claim,sum(amount) AS cash FROM phase2_s42_n50000.payments
 WHERE posted<=DATE '2025-12-31' GROUP BY claim
)
SELECT count(*),count(*) FILTER(WHERE initial='denied'),count(*) FILTER(WHERE initial<>'pending'),
       sum(confirmed-patient_due),sum(cash),sum(greatest(confirmed-patient_due-coalesce(cash,0),0))
FROM sample LEFT JOIN paid ON claim=id;
