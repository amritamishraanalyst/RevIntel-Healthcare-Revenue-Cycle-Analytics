-- Daily operational view of a fixed cohort, by effective business date.
CREATE OR REPLACE FUNCTION worklist_on(as_of date)
RETURNS TABLE (
    queue_rank bigint, claim_id integer, payer text, department text, initial text, status text,
    category text, reason text, outstanding numeric, denied_estimate numeric, exposure numeric,
    potential numeric, settlement_ref text, age_days integer, deadline date, notice_ref text,
    priority integer, explanation text, next_action text, owner_name text, review_status text,
    reviewed_amount numeric, linked_cash numeric, confirmed_recovery numeric
) LANGUAGE sql STABLE STRICT SET search_path FROM CURRENT AS $$
WITH latest AS (
    SELECT DISTINCT ON (a.claim_id) a.claim_id, a.stage, a.owner_name
    FROM actions a WHERE a.happened<=as_of
    ORDER BY a.claim_id, a.happened DESC, a.sequence_id DESC
), cash AS (
    SELECT s.claim_id, sum(s.amount) AS linked, sum(s.amount) FILTER (WHERE s.confirmed) AS confirmed
    FROM signed_outcomes s WHERE s.posted<=as_of GROUP BY s.claim_id
), queue AS (
    SELECT c.*, l.owner_name, coalesce(l.stage,'open') AS stage, x.linked, x.confirmed,
           CASE WHEN l.stage IS NULL OR l.stage='assigned'
                THEN priority_code(c.deadline,as_of) END AS bucket
    FROM cases c LEFT JOIN latest l USING (claim_id) LEFT JOIN cash x USING (claim_id)
    WHERE as_of>=c.cutoff
)
SELECT CASE WHEN bucket IS NOT NULL THEN
           row_number() OVER (ORDER BY bucket, exposure DESC, claim_id) END,
       claim_id,payer,department,initial,status,balance_class,
       CASE WHEN status='denied' THEN reasons ELSE balance_class END,
       outstanding,estimate,exposure,potential,settlement_ref,as_of-submitted,deadline,notice_ref,
       bucket,
       CASE bucket WHEN 1 THEN 'Due today through day 7'
                   WHEN 2 THEN 'Due beyond day 7'
                   WHEN 3 THEN 'Deadline unknown'
                   WHEN 4 THEN 'Expired before review date'
                   ELSE 'Outside first-review queue' END ||
           CASE WHEN bucket IS NOT NULL THEN
               format(' | %s | USD %s | tie ID %s',coalesce(deadline::text,'no notice'),exposure,claim_id)
           ELSE '' END,
       CASE WHEN stage='closed' THEN 'No further review'
            WHEN stage='reviewed' THEN 'Reconcile response and linked postings'
            WHEN bucket=4 THEN 'Check exception eligibility before further action'
            WHEN bucket=3 THEN 'Obtain dated notice and verify review window'
            WHEN status='denied' AND outcome='pending' THEN 'Follow up existing appeal'
            WHEN status='denied' AND outcome='upheld' THEN 'Check escalation rights after upheld denial'
            WHEN status='denied' THEN 'Validate denial reasons and appeal documentation'
            WHEN balance_class='balance with reversal' THEN 'Trace reversal and replacement remittance'
            WHEN balance_class='awaiting first payment' THEN 'Check adjudication and payment status'
            WHEN potential IS NOT NULL THEN 'Submit supported variance for correction'
            ELSE 'Check installments and obtain final remittance' END,
       owner_name,stage,CASE WHEN stage IN ('reviewed','closed') THEN exposure END,linked,confirmed
FROM queue
$$;

CREATE OR REPLACE VIEW worklist AS SELECT * FROM worklist_on(current_date);
CREATE OR REPLACE VIEW recovery_control AS
SELECT review_status,category,count(*) AS cases,sum(outstanding) AS snapshot_open,
       sum(denied_estimate) AS denied_estimates,sum(potential) AS supported,
       sum(reviewed_amount) AS reviewed,sum(linked_cash) AS linked,
       sum(confirmed_recovery) AS confirmed
FROM worklist GROUP BY review_status,category;

-- A reviewed case consumes one slot even if it was closed on the same day.
CREATE OR REPLACE FUNCTION daily_queue(as_of date, capacity integer)
RETURNS SETOF worklist LANGUAGE sql STABLE STRICT SET search_path FROM CURRENT AS $$
SELECT w.* FROM worklist_on(as_of) w WHERE w.queue_rank IS NOT NULL
ORDER BY w.queue_rank
LIMIT greatest(0, capacity - (SELECT count(*) FROM actions WHERE stage='reviewed' AND happened=as_of))
$$;
