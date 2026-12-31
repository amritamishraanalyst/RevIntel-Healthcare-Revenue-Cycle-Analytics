-- Fixed observation window for the immutable Phase 2 snapshot.
CREATE OR REPLACE VIEW reporting_dates AS
SELECT DATE '2024-01-01' AS starts, DATE '2025-12-31' AS cutoff;

CREATE OR REPLACE VIEW posted_cash AS
SELECT p.* FROM payments p CROSS JOIN reporting_dates
WHERE posted BETWEEN starts AND cutoff;

-- One row per submission. No service join is needed for validated header charges.
CREATE OR REPLACE VIEW claim_detail AS
WITH history AS (
    SELECT d.claim, count(*) AS reason_count, min(a.filed) AS filed,
           min(a.resolved) FILTER (WHERE a.resolved <= cutoff) AS resolved,
           max(CASE WHEN a.filed IS NULL THEN NULL
                    WHEN a.resolved <= cutoff THEN a.outcome ELSE 'pending' END) AS outcome
    FROM denials d CROSS JOIN reporting_dates
    LEFT JOIN appeals a ON a.denial=d.id AND a.filed <= cutoff
    WHERE d.occurred <= cutoff
    GROUP BY d.claim
), cash AS (
    SELECT claim, count(*) AS postings, min(posted) FILTER (WHERE amount>0) AS first_paid,
           sum(greatest(amount,0)) AS gross, sum(least(amount,0)) AS reversals,
           sum(amount) AS net, sum(amount) FILTER (WHERE posted>=resolved) AS after_resolution
    FROM posted_cash LEFT JOIN history USING (claim) GROUP BY claim
), base AS (
    SELECT c.id AS claim_id, c.submitted, cutoff, cutoff-c.submitted AS age_days,
           date_trunc('month',c.submitted)::date AS cohort_month,
           date_trunc('quarter',c.submitted)::date AS cohort_quarter,
           p.label AS payer, u.label AS department, c.initial, c.status,
           c.billed, c.confirmed, c.estimate, c.patient_due,
           c.confirmed-c.patient_due AS payer_due,
           coalesce(x.postings,0) AS postings, coalesce(x.gross,0) AS gross,
           coalesce(x.reversals,0) AS reversals, coalesce(x.net,0) AS net,
           x.first_paid, x.first_paid-c.submitted AS days_to_first_payment,
           coalesce(h.reason_count,0) AS reason_count, h.filed, h.resolved, h.outcome,
           h.resolved-h.filed AS resolution_days,
           CASE WHEN h.outcome='overturned' THEN coalesce(x.after_resolution,0) END AS post_appeal_net
    FROM claims c CROSS JOIN reporting_dates
    JOIN contracts k ON k.id=c.contract JOIN payers p ON p.id=k.payer
    JOIN providers v ON v.id=c.provider JOIN departments u ON u.id=v.department
    LEFT JOIN history h ON h.claim=c.id LEFT JOIN cash x ON x.claim=c.id
    WHERE c.submitted BETWEEN reporting_dates.starts AND cutoff
), balances AS (
    SELECT *, payer_due-net AS difference,
           CASE WHEN payer_due IS NOT NULL THEN greatest(payer_due-net,0) END AS outstanding
    FROM base
)
SELECT *,
       CASE WHEN status='pending' THEN 'pending decision'
            WHEN status='denied' THEN 'denied estimate'
            WHEN difference IS NULL THEN 'unknown terms'
            WHEN difference<0 THEN 'credit'
            WHEN difference=0 THEN 'balanced'
            WHEN postings=0 THEN 'awaiting first payment'
            WHEN reversals<0 THEN 'balance with reversal'
            ELSE 'partially paid' END AS balance_class,
       CASE WHEN difference>0 AND net>0 AND reversals=0 THEN difference END AS potential_underpayment,
       CASE WHEN outstanding>0 THEN
           CASE WHEN age_days<=30 THEN '0-30' WHEN age_days<=60 THEN '31-60'
                WHEN age_days<=90 THEN '61-90' WHEN age_days<=120 THEN '91-120'
                ELSE '121+' END
       END AS aging_band
FROM balances;

CREATE OR REPLACE VIEW ar_aging AS
SELECT aging_band, count(*) AS claims, sum(outstanding) AS outstanding,
       sum(outstanding) FILTER (WHERE postings=0) AS awaiting_first
FROM claim_detail WHERE outstanding>0 GROUP BY aging_band;

-- Non-additive across reasons. A multi-reason decision is not a repeat denial.
CREATE OR REPLACE VIEW denial_patterns AS
SELECT c.payer, c.department, d.reason, count(*) AS affected_claims,
       count(*) FILTER (WHERE c.reason_count>1) AS multiple_reasons,
       count(*) FILTER (WHERE c.status='denied') AS still_denied,
       sum(c.estimate) AS associated_estimate,
       count(DISTINCT c.cohort_month) AS affected_months
FROM claim_detail c JOIN denials d ON d.claim=c.claim_id AND d.occurred<=c.cutoff
GROUP BY c.payer,c.department,d.reason;
