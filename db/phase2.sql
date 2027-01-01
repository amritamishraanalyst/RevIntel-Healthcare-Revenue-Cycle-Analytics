-- One immutable synthetic delivery per schema. Bootstrap independently of the load.
CREATE TABLE IF NOT EXISTS attempts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    seed bigint NOT NULL, started timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished timestamptz, status text NOT NULL DEFAULT 'running', details jsonb
);
-- Nullable for attempts made before session ownership was recorded.
ALTER TABLE attempts ADD COLUMN IF NOT EXISTS owner_pid integer,
                     ADD COLUMN IF NOT EXISTS owner_started timestamptz;
CREATE TABLE IF NOT EXISTS batches (
    id int PRIMARY KEY CHECK (id = 1), seed bigint NOT NULL, loaded timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS payers (id int PRIMARY KEY, label text NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS departments (id int PRIMARY KEY, label text NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS patients (id int PRIMARY KEY, payer int NOT NULL REFERENCES payers);
CREATE TABLE IF NOT EXISTS providers (id int PRIMARY KEY, department int NOT NULL REFERENCES departments);
CREATE TABLE IF NOT EXISTS procedures (
    id int PRIMARY KEY, department int NOT NULL REFERENCES departments,
    price numeric NOT NULL CHECK(price > 0)
);
CREATE TABLE IF NOT EXISTS contracts (
    id int PRIMARY KEY, payer int NOT NULL REFERENCES payers, starts date NOT NULL,
    ends date NOT NULL CHECK(ends >= starts), pct int NOT NULL CHECK(pct BETWEEN 1 AND 100)
);
CREATE TABLE IF NOT EXISTS claims (
    id int PRIMARY KEY, patient int NOT NULL REFERENCES patients,
    provider int NOT NULL REFERENCES providers, contract int NOT NULL REFERENCES contracts,
    service date NOT NULL, submitted date NOT NULL CHECK(submitted >= service),
    decided date CHECK(decided >= submitted AND decided <= DATE '2025-12-31'),
    initial text NOT NULL CHECK(initial IN ('approved','pending','denied')),
    status text NOT NULL CHECK(status IN ('approved','pending','denied')),
    billed numeric NOT NULL CHECK(billed > 0), confirmed numeric, estimate numeric, patient_due numeric,
    CHECK ((initial = 'pending') = (decided IS NULL)),
    CHECK ((status = 'approved') = (confirmed IS NOT NULL)),
    CHECK ((status = 'denied') = (estimate IS NOT NULL)),
    CHECK ((status = 'approved') = (patient_due IS NOT NULL)),
    CHECK (patient_due BETWEEN 0 AND confirmed),
    CHECK (submitted BETWEEN DATE '2024-01-01' AND DATE '2025-12-31')
);
CREATE TABLE IF NOT EXISTS lines (
    id int PRIMARY KEY, claim int NOT NULL REFERENCES claims,
    procedure_id int NOT NULL REFERENCES procedures, units int NOT NULL CHECK(units > 0),
    charge numeric NOT NULL CHECK(charge > 0), fee numeric NOT NULL CHECK(fee > 0)
);
CREATE TABLE IF NOT EXISTS denials (
    id int PRIMARY KEY, claim int NOT NULL REFERENCES claims, occurred date NOT NULL,
    reason text NOT NULL CHECK(reason IN ('Authorization','Eligibility','Documentation','Coding')),
    UNIQUE(claim, reason)
);
CREATE TABLE IF NOT EXISTS appeals (
    id int PRIMARY KEY, denial int UNIQUE NOT NULL REFERENCES denials,
    filed date NOT NULL, resolved date CHECK(resolved >= filed AND resolved <= DATE '2025-12-31'),
    outcome text NOT NULL CHECK(outcome IN ('overturned','upheld','pending')),
    CHECK ((outcome='pending') = (resolved IS NULL))
);
CREATE TABLE IF NOT EXISTS actions (
    id int PRIMARY KEY, claim int NOT NULL REFERENCES claims, occurred date NOT NULL,
    kind text NOT NULL CHECK(kind IN ('review','appeal')), UNIQUE(claim, kind)
);
CREATE TABLE IF NOT EXISTS payments (
    id int PRIMARY KEY, claim int NOT NULL REFERENCES claims, posted date NOT NULL,
    amount numeric NOT NULL CHECK(amount <> 0 AND amount = round(amount,2))
);
CREATE TABLE IF NOT EXISTS quarantine (
    batch int NOT NULL DEFAULT 1 REFERENCES batches, id int, claim int, posted date,
    amount numeric, reason text NOT NULL
);
CREATE INDEX IF NOT EXISTS lines_claim ON lines(claim);
CREATE INDEX IF NOT EXISTS payments_claim ON payments(claim, posted);
CREATE INDEX IF NOT EXISTS quarantine_id ON quarantine(id);
