-- Independent controls for the default delivery. Run in psql after Phase 5 install.
BEGIN READ ONLY;
SET LOCAL search_path TO phase2_s42_n50000, pg_temp;

DO $$
DECLARE
    totals record;
BEGIN
    WITH cash AS (
        SELECT claim, sum(amount) AS net FROM payments
        WHERE posted <= DATE '2025-12-31' GROUP BY claim
    ), facts AS (
        SELECT c.*, p.net,
               CASE WHEN c.status='approved'
                    THEN c.confirmed-c.patient_due-coalesce(p.net,0) END AS balance
        FROM claims c LEFT JOIN cash p ON p.claim=c.id
    )
    SELECT count(*) AS claims, count(decided) AS decisions,
           count(*) FILTER (WHERE initial='denied') AS denials,
           count(*) FILTER (WHERE status='denied' OR balance>0) AS cases,
           sum(net) AS net, sum(balance) FILTER (WHERE balance>0) AS open_usd,
           sum(balance) FILTER (WHERE balance>0 AND net IS NULL) AS awaiting,
           sum(estimate) FILTER (WHERE status='denied') AS estimates
    INTO totals FROM facts;

    IF totals IS DISTINCT FROM ROW(50000::bigint,49210::bigint,5313::bigint,9435::bigint,
                                   36362335.10,1627203.91,1196934.37,3990366.44) THEN
        RAISE EXCEPTION 'Source control mismatch %', totals;
    END IF;
    RAISE NOTICE 'Initial denial rate % percent, awaiting % percent of outstanding',
        round(100.0*totals.denials/totals.decisions,2),
        round(100.0*totals.awaiting/totals.open_usd,2);

    IF (SELECT (count(*),sum(net),sum(outstanding),sum(estimate)) FROM phase3.claim_detail)
        IS DISTINCT FROM ROW(50000::bigint,36362335.10,1627203.91,3990366.44)
        OR (SELECT (count(*),count(potential),sum(potential)) FROM phase5.cases)
        IS DISTINCT FROM ROW(9435::bigint,2204::bigint,142296.36)
        OR EXISTS (SELECT FROM phase5.deadline_audit WHERE eligible_on IS NULL
                   OR deadline<eligible_on OR (deadline IS NULL)<>(notice_ref IS NULL)) THEN
        RAISE EXCEPTION 'Reporting, deadline or supported potential mismatch';
    END IF;
END $$;
SELECT disposition,count(*) FROM phase5.deadline_audit GROUP BY disposition ORDER BY disposition;
SELECT * FROM phase5.compare(100,30);
COMMIT;
