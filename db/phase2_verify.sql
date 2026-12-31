-- Independent read-only cross-check for the default seed and size in psql.
BEGIN READ ONLY;
SET LOCAL search_path TO phase2_s42_n50000;
WITH service AS (
    SELECT claim, sum(charge) AS charges, sum(fee) AS fees FROM lines GROUP BY claim
), cash AS (
    SELECT claim, sum(amount) AS paid, sum(amount) FILTER (WHERE amount<0) AS debits
    FROM payments GROUP BY claim
)
SELECT count(*) AS claims, sum(billed) AS billed, sum(confirmed) AS confirmed,
       sum(estimate) AS estimates, sum(patient_due) AS patient,
       sum(confirmed-patient_due) AS payer, sum(paid) AS net, sum(debits) AS reversed,
       count(*) FILTER (WHERE billed IS DISTINCT FROM charges
           OR coalesce(confirmed,estimate,fees) IS DISTINCT FROM fees) AS line_errors
FROM claims c LEFT JOIN service s ON s.claim=c.id LEFT JOIN cash p ON p.claim=c.id;

SELECT reason, count(*), sum(amount) FROM quarantine GROUP BY ROLLUP(reason);
SELECT id, seed, status, details->>'inputs' AS inputs, details->>'accepted' AS accepted,
       details->>'difference' AS difference FROM attempts ORDER BY id;
COMMIT;
