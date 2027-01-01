-- Phase 5.1. Runs inside install's transaction with the immutable Phase 5
-- candidate rows in pg_temp.intake. Never move a notice to a convenient date.
CREATE OR REPLACE FUNCTION valid_deadline(proposed date, eligible date)
RETURNS date LANGUAGE sql IMMUTABLE STRICT AS $$
    SELECT CASE WHEN proposed >= eligible THEN proposed END
$$;

-- The table lock protects the one-time change from concurrent case writers.
-- An error rolls back DDL, trigger state and data together.
LOCK TABLE cases IN ACCESS EXCLUSIVE MODE;
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_attribute WHERE attrelid='cases'::regclass
                   AND attname='eligible_on' AND NOT attisdropped) THEN
        IF EXISTS (SELECT FROM cases c FULL JOIN pg_temp.intake i USING (claim_id)
                   WHERE c.* IS DISTINCT FROM i.*) THEN
            RAISE EXCEPTION 'Recovery intake differs from legacy snapshot or evidence';
        END IF;
    END IF;
END $$;

ALTER TABLE pg_temp.intake ADD COLUMN eligible_on date, ADD COLUMN proposed_deadline date;
WITH postings AS (
    SELECT claim, min(posted) FILTER (WHERE amount>0) AS first_positive,
           min(posted) FILTER (WHERE amount<0) AS first_reversal
    FROM posted_cash GROUP BY claim
), events AS (
    SELECT i.claim_id, i.submitted, i.cutoff,
           CASE i.balance_class
             WHEN 'denied estimate' THEN i.denied_on
             WHEN 'awaiting first payment' THEN
                 CASE WHEN i.initial='approved' THEN c.decided
                      WHEN i.initial='denied' AND i.outcome='overturned' THEN i.resolved END
             WHEN 'partially paid' THEN p.first_positive
             WHEN 'balance with reversal' THEN p.first_reversal
           END AS event_date
    FROM pg_temp.intake i LEFT JOIN claims c ON c.id=i.claim_id
    LEFT JOIN postings p ON p.claim=i.claim_id
)
UPDATE pg_temp.intake i
SET eligible_on=CASE WHEN e.event_date BETWEEN e.submitted AND e.cutoff THEN e.event_date END,
    proposed_deadline=i.deadline
FROM events e WHERE e.claim_id=i.claim_id;

UPDATE pg_temp.intake SET deadline=NULL, notice_ref=NULL
WHERE valid_deadline(proposed_deadline,eligible_on) IS NULL AND deadline IS NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_attribute WHERE attrelid='cases'::regclass
                   AND attname='eligible_on' AND NOT attisdropped) THEN
        ALTER TABLE cases ADD COLUMN eligible_on date, ADD COLUMN proposed_deadline date;
        ALTER TABLE cases DISABLE TRIGGER protect_cases;
        UPDATE cases c SET eligible_on=i.eligible_on, proposed_deadline=i.proposed_deadline,
                           deadline=i.deadline, notice_ref=i.notice_ref
        FROM pg_temp.intake i WHERE c.claim_id=i.claim_id;
        ALTER TABLE cases ENABLE TRIGGER protect_cases;
        ALTER TABLE cases ADD CONSTRAINT valid_chronology CHECK (
            (eligible_on IS NULL OR eligible_on BETWEEN submitted AND cutoff)
            AND deadline IS NOT DISTINCT FROM valid_deadline(proposed_deadline,eligible_on)
        );
    END IF;
    IF EXISTS (SELECT FROM cases c FULL JOIN pg_temp.intake i USING (claim_id)
               WHERE c.* IS DISTINCT FROM i.*) THEN
        RAISE EXCEPTION 'Recovery intake differs from snapshot or evidence';
    END IF;
    IF (SELECT (count(*),count(potential),sum(potential)) FROM cases)
       IS DISTINCT FROM ROW(9435::bigint,2204::bigint,142296.36::numeric) THEN
        RAISE EXCEPTION 'Unexpected case or settlement controls';
    END IF;
END $$;

CREATE OR REPLACE VIEW deadline_audit AS
SELECT claim_id,balance_class,eligible_on,proposed_deadline,deadline,notice_ref,
       CASE WHEN eligible_on IS NULL THEN 'missing qualifying event'
            WHEN proposed_deadline IS NULL THEN 'no source notice'
            WHEN proposed_deadline<eligible_on THEN 'notice before eligibility'
            ELSE 'accepted' END AS disposition
FROM cases;
