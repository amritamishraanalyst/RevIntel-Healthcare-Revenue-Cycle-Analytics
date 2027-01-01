-- Independent counterfactuals. No live actions or later payments enter scheduling.
CREATE OR REPLACE FUNCTION schedule(policy text, capacity integer, days integer)
RETURNS TABLE (id integer, reviewed_on date)
LANGUAGE plpgsql STABLE SET search_path FROM CURRENT AS $$
DECLARE
    today date;
    done integer[] := '{}';
    batch integer[];
BEGIN
    IF policy IS NULL OR policy NOT IN ('deadline','oldest','largest')
       OR capacity IS NULL OR capacity<1 OR days IS NULL OR days NOT BETWEEN 1 AND 365 THEN
        RAISE EXCEPTION 'Invalid policy, daily capacity or horizon';
    END IF;
    FOR offset_day IN 0..days-1 LOOP
        today := DATE '2026-01-01' + offset_day;
        batch := ARRAY(
            SELECT c.claim_id FROM cases c
            WHERE NOT EXISTS (SELECT FROM unnest(done) d WHERE d=c.claim_id)
            ORDER BY CASE WHEN policy='deadline' THEN priority_code(c.deadline,today) END,
                     CASE WHEN policy='oldest' THEN c.submitted END,
                     CASE WHEN policy<>'oldest' THEN c.exposure END DESC, c.claim_id
            LIMIT capacity
        );
        EXIT WHEN cardinality(batch)=0;
        RETURN QUERY SELECT item,today FROM unnest(batch) item;
        done := done || batch;
    END LOOP;
END $$;

-- One hypothetical receipt per responding intervention and at most one full reversal.
-- The same response and lag streams apply in all arms. Dates beyond the horizon stay hidden.
CREATE OR REPLACE FUNCTION scenario(policy text, capacity integer, days integer)
RETURNS TABLE (claim_id integer, reviewed_on date, missed boolean, reviewed_amount numeric,
               intervention text, payment_id text, posted date, amount numeric,
               reversed_on date, linked_net numeric, confirmed_net numeric)
LANGUAGE sql STABLE SET search_path FROM CURRENT AS $$
WITH plan AS MATERIALIZED (
    SELECT c.*, s.reviewed_on, DATE '2025-12-31'+days AS stop
    FROM cases c LEFT JOIN schedule(policy,capacity,days) s ON s.id=c.claim_id
), response AS (
    SELECT *, reviewed_on + 1 + sample_bucket('lag',claim_id)%14 AS pay_day,
           CASE WHEN reviewed_on IS NOT NULL AND (deadline IS NULL OR reviewed_on<=deadline)
                     AND status='approved' AND sample_bucket('response',claim_id)<128
                THEN coalesce(potential,round(outstanding/2,2)) END AS receipt
    FROM plan
), observed AS (
    SELECT *, CASE WHEN pay_day<=stop THEN receipt END AS paid,
           CASE WHEN receipt IS NOT NULL AND pay_day+3<=stop AND sample_bucket('void',claim_id)<26
                THEN pay_day+3 END AS void_day
    FROM response
)
SELECT claim_id, reviewed_on,
       CASE WHEN deadline BETWEEN DATE '2026-01-01' AND stop
            THEN reviewed_on IS NULL OR reviewed_on>deadline ELSE false END,
       CASE WHEN reviewed_on IS NOT NULL THEN exposure END,
       CASE WHEN reviewed_on IS NOT NULL THEN policy || '-review-' || claim_id END,
       CASE WHEN paid IS NOT NULL THEN policy || '-payment-' || claim_id END,
       CASE WHEN paid IS NOT NULL THEN pay_day END, paid, void_day,
       CASE WHEN void_day IS NOT NULL THEN 0 ELSE paid END,
       CASE WHEN settlement_ref IS NOT NULL AND sample_bucket('confirmation',claim_id)<192
            THEN CASE WHEN void_day IS NOT NULL THEN 0 ELSE paid END END
FROM observed
$$;

CREATE OR REPLACE FUNCTION compare(capacity integer, days integer)
RETURNS TABLE (strategy text, reviewed bigint, missed bigint, reviewed_usd numeric,
               linked_net numeric, confirmed_net numeric, backlog bigint)
LANGUAGE sql STABLE SET search_path FROM CURRENT AS $$
SELECT p.policy, count(s.reviewed_on), count(*) FILTER (WHERE s.missed),
       sum(s.reviewed_amount), sum(s.linked_net), sum(s.confirmed_net),
       count(*)-count(s.reviewed_on)
FROM (VALUES ('deadline'),('oldest'),('largest')) p(policy)
CROSS JOIN LATERAL scenario(p.policy,capacity,days) s
GROUP BY p.policy ORDER BY p.policy
$$;

-- Audit the scenario without adding a single posting to the operational ledger.
CREATE OR REPLACE FUNCTION scenario_cash(policy text, capacity integer, days integer)
RETURNS TABLE (claim_id integer, intervention text, payment_id text, posted date,
               signed_usd numeric, reverses text, settlement_ref text, confirmation_ref text)
LANGUAGE sql STABLE SET search_path FROM CURRENT AS $$
WITH evidence AS (
    SELECT s.*, c.settlement_ref,
           CASE WHEN s.confirmed_net IS NOT NULL THEN 'SYN-PROOF-' || s.payment_id END AS proof
    FROM scenario(policy,capacity,days) s JOIN cases c USING (claim_id)
    WHERE s.payment_id IS NOT NULL
)
SELECT claim_id,intervention,payment_id,posted,amount,NULL,settlement_ref,proof FROM evidence
UNION ALL
SELECT claim_id,intervention,'void-' || payment_id,reversed_on,-amount,payment_id,settlement_ref,proof
FROM evidence WHERE reversed_on IS NOT NULL
$$;
