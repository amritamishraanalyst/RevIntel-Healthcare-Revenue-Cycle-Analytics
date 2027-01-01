-- Installation runs in a dedicated schema with an independently checked snapshot.
CREATE OR REPLACE FUNCTION priority_code(due date, as_of date)
RETURNS integer LANGUAGE sql IMMUTABLE AS $$
 SELECT CASE WHEN due IS NULL THEN 3 WHEN due < as_of THEN 4
             WHEN due <= as_of + 7 THEN 1 ELSE 2 END
$$;

-- Reproducible synthetic inputs, independent streams keyed by source claim ID.
CREATE OR REPLACE FUNCTION sample_bucket(stream text, id integer)
RETURNS integer LANGUAGE sql IMMUTABLE STRICT AS $$
 SELECT get_byte(decode(md5('revintel-v1/' || stream || '/' || id), 'hex'), 0)
$$;

CREATE TEMP TABLE intake ON COMMIT DROP AS
WITH reasons AS (
    SELECT claim, min(occurred) AS denied_on, string_agg(DISTINCT reason, ', ' ORDER BY reason) AS reasons
    FROM denials WHERE occurred <= DATE '2025-12-31' GROUP BY claim
), eligible AS (
    SELECT c.*, r.reasons, r.denied_on, sample_bucket('notice',claim_id) AS notice,
           sample_bucket('remittance',claim_id) AS remit
    FROM pg_temp.baseline c LEFT JOIN reasons r ON r.claim=c.claim_id
    WHERE status='denied' OR (status='approved' AND outstanding>0)
)
SELECT claim_id, payer, department, submitted, cutoff, initial, status, balance_class,
       denied_on, reasons, filed, resolved, outcome, outstanding, estimate,
       coalesce(outstanding, estimate) AS exposure,
       CASE WHEN notice >= 48 AND cutoff + (notice % 52 - 6) >= submitted
            THEN cutoff + (notice % 52 - 6) END AS deadline,
       CASE WHEN notice >= 48 AND cutoff + (notice % 52 - 6) >= submitted
            THEN 'SYN-NOTICE-' || claim_id END AS notice_ref,
       CASE WHEN balance_class='partially paid' AND remit < 128
            THEN 'SYN-FINAL-' || claim_id END AS settlement_ref,
       CASE WHEN balance_class='partially paid' AND remit < 128
            THEN round(outstanding * (50 + remit % 51) / 100, 2) END AS potential
FROM eligible;

CREATE TABLE IF NOT EXISTS cases (
    LIKE pg_temp.intake,
    PRIMARY KEY (claim_id),
    CHECK (exposure IS NOT NULL AND exposure > 0),
    CHECK ((outstanding IS NULL) <> (estimate IS NULL)),
    CHECK ((potential IS NULL) = (settlement_ref IS NULL)),
    CHECK (potential > 0 AND potential <= exposure),
    CHECK ((deadline IS NULL) = (notice_ref IS NULL))
);

-- Immutable intake. A changed or incomplete delivery must not erase workflow.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM cases) THEN
        INSERT INTO cases SELECT * FROM pg_temp.intake;
    END IF;
    IF EXISTS (SELECT FROM cases c FULL JOIN pg_temp.intake i USING (claim_id)
               WHERE c.* IS DISTINCT FROM i.*) THEN
        RAISE EXCEPTION 'Recovery intake differs from snapshot or evidence';
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS actions (
    event_id text PRIMARY KEY CHECK (btrim(event_id)<>''),
    sequence_id bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
    claim_id integer NOT NULL REFERENCES cases,
    happened date NOT NULL,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    actor text NOT NULL CHECK (btrim(actor)<>''),
    owner_name text NOT NULL CHECK (btrim(owner_name)<>''),
    stage text NOT NULL CHECK (stage IN ('assigned','reviewed','closed')),
    note text NOT NULL CHECK (btrim(note)<>''),
    UNIQUE (event_id, claim_id)
);
CREATE INDEX IF NOT EXISTS case_history ON actions(claim_id, happened DESC, sequence_id DESC);
CREATE UNIQUE INDEX IF NOT EXISTS one_review ON actions(claim_id) WHERE stage='reviewed';

CREATE TABLE IF NOT EXISTS receipts (
    payment_id text PRIMARY KEY CHECK (btrim(payment_id)<>''),
    claim_id integer NOT NULL,
    intervention text NOT NULL,
    posted date NOT NULL,
    amount numeric NOT NULL CHECK (amount<>0 AND abs(amount)<1e12 AND amount=round(amount,2)),
    link_ref text UNIQUE NOT NULL CHECK (btrim(link_ref)<>''),
    confirmation_ref text UNIQUE CHECK (btrim(confirmation_ref)<>''),
    reverses text UNIQUE REFERENCES receipts,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (intervention,claim_id) REFERENCES actions(event_id,claim_id),
    CHECK ((amount<0)=(reverses IS NOT NULL)),
    CHECK (amount>0 OR confirmation_ref IS NULL)
);

CREATE OR REPLACE FUNCTION guard_history() RETURNS trigger
LANGUAGE plpgsql SET search_path FROM CURRENT AS $$
DECLARE
    prior actions%ROWTYPE;
    source cases%ROWTYPE;
    original receipts%ROWTYPE;
    total numeric;
BEGIN
    IF TG_OP <> 'INSERT' OR TG_TABLE_NAME='cases' THEN
        RAISE EXCEPTION 'Immutable intake or history';
    END IF;
    SELECT * INTO STRICT source FROM cases WHERE claim_id=NEW.claim_id FOR UPDATE;
    IF TG_TABLE_NAME='actions' THEN
        SELECT * INTO prior FROM actions WHERE claim_id=NEW.claim_id
          ORDER BY happened DESC,sequence_id DESC LIMIT 1;
        IF NEW.happened < coalesce(prior.happened,source.cutoff)
           OR NOT (CASE coalesce(prior.stage,'open')
                WHEN 'open' THEN NEW.stage='assigned'
                WHEN 'assigned' THEN NEW.stage IN ('assigned','reviewed')
                WHEN 'reviewed' THEN NEW.stage='closed'
                ELSE false END)
           OR (NEW.stage<>'assigned' AND NEW.owner_name<>prior.owner_name) THEN
            RAISE EXCEPTION 'Invalid transition, owner or action date';
        END IF;
    ELSE
        SELECT * INTO STRICT prior FROM actions
        WHERE event_id=NEW.intervention AND claim_id=NEW.claim_id AND stage='reviewed';
        IF NEW.posted<=prior.happened THEN RAISE EXCEPTION 'Receipt must follow intervention'; END IF;
        -- Otherwise a backdated replacement could exceed the limit before a later void.
        IF EXISTS (SELECT FROM receipts WHERE claim_id=NEW.claim_id AND posted>NEW.posted) THEN
            RAISE EXCEPTION 'Out-of-order receipt';
        END IF;
        IF NEW.amount<0 THEN
            SELECT * INTO STRICT original FROM receipts WHERE payment_id=NEW.reverses;
            IF original.intervention<>NEW.intervention OR original.amount<>-NEW.amount
               OR original.posted>NEW.posted THEN RAISE EXCEPTION 'Invalid reversal'; END IF;
        END IF;
        SELECT coalesce(sum(amount),0)+NEW.amount INTO total FROM receipts WHERE claim_id=NEW.claim_id;
        IF NEW.confirmation_ref IS NOT NULL AND source.potential IS NULL THEN
            RAISE EXCEPTION 'No supporting settlement';
        END IF;
        IF total > coalesce(source.potential, source.exposure) THEN
            RAISE EXCEPTION 'Cash exceeds supported limit';
        END IF;
    END IF;
    RETURN NEW;
END $$;

CREATE INDEX IF NOT EXISTS case_postings ON receipts(claim_id,posted);
CREATE OR REPLACE TRIGGER prevent_new_intake AFTER INSERT ON cases
FOR EACH ROW EXECUTE FUNCTION guard_history();
CREATE OR REPLACE TRIGGER protect_cases BEFORE UPDATE OR DELETE ON cases
FOR EACH ROW EXECUTE FUNCTION guard_history();
CREATE OR REPLACE TRIGGER validate_action BEFORE INSERT OR UPDATE OR DELETE ON actions
FOR EACH ROW EXECUTE FUNCTION guard_history();
CREATE OR REPLACE TRIGGER validate_receipt BEFORE INSERT OR UPDATE OR DELETE ON receipts
FOR EACH ROW EXECUTE FUNCTION guard_history();

CREATE OR REPLACE VIEW signed_outcomes AS
SELECT r.*, coalesce(r.confirmation_ref,o.confirmation_ref) IS NOT NULL AS confirmed
FROM receipts r LEFT JOIN receipts o ON o.payment_id=r.reverses;

CREATE OR REPLACE VIEW adjudications AS
SELECT claim_id, denied_on AS event_date, 'initial denial' AS event, reasons AS detail
FROM cases WHERE denied_on IS NOT NULL
UNION ALL SELECT claim_id, filed, 'appeal filed', NULL FROM cases WHERE filed IS NOT NULL
UNION ALL SELECT claim_id, resolved, 'appeal decision', outcome FROM cases WHERE resolved IS NOT NULL
UNION ALL SELECT claim_id, cutoff, 'decision at cutoff', status FROM cases
UNION ALL SELECT claim_id, cutoff, 'synthetic final remittance', settlement_ref
FROM cases WHERE settlement_ref IS NOT NULL;
