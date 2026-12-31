CREATE TABLE IF NOT EXISTS claims (
    claim_id text PRIMARY KEY,
    batch_id text NOT NULL,
    submitted_on date NOT NULL,
    first_decision text NOT NULL CHECK (first_decision IN ('Approved','Denied','Pending')),
    current_status text NOT NULL CHECK (current_status IN ('Approved','Denied','Pending')),
    allowed numeric(14,2) CHECK (allowed BETWEEN 0 AND 999999999999.99),
    estimated_allowed numeric(14,2) CHECK (estimated_allowed BETWEEN 0 AND 999999999999.99),
    patient_responsibility numeric(14,2) CHECK (patient_responsibility BETWEEN 0 AND 999999999999.99),
    CHECK (allowed IS NULL OR estimated_allowed IS NULL),
    CHECK (patient_responsibility <= allowed)
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id text PRIMARY KEY,
    batch_id text NOT NULL,
    claim_id text NOT NULL REFERENCES claims,
    posted_on date NOT NULL,
    amount numeric(14,2) NOT NULL CHECK (amount <> 0 AND amount <> 'NaN')
);

CREATE TABLE IF NOT EXISTS denials (
    denial_id text PRIMARY KEY,
    batch_id text NOT NULL,
    claim_id text NOT NULL REFERENCES claims,
    reason text NOT NULL CHECK (btrim(reason) <> ''),
    review_deadline date,
    review_status text NOT NULL CHECK (review_status IN ('Open','Closed'))
);

CREATE TABLE IF NOT EXISTS payment_quarantine (
    payment_id text PRIMARY KEY,
    batch_id text NOT NULL,
    claim_id text NOT NULL,
    posted_on date NOT NULL,
    amount numeric(14,2) NOT NULL CHECK (amount <> 0 AND amount <> 'NaN'),
    failure_reason text NOT NULL CHECK (btrim(failure_reason) <> '')
);
