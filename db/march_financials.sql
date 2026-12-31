-- Fixed first-decision controls, independent of current operational status.
WITH cash AS (
    SELECT claim_id, sum(amount) AS paid
    FROM payments
    WHERE posted_on <= DATE '2026-03-31'
    GROUP BY claim_id
), terms AS (
    SELECT c.claim_id, c.allowed, c.estimated_allowed, c.patient_responsibility,
           CASE WHEN c.first_decision = 'Approved'
                THEN c.allowed - c.patient_responsibility END AS payer_due,
           coalesce(cash.paid, 0) AS paid
    FROM claims c LEFT JOIN cash USING (claim_id)
    WHERE c.batch_id = %(batch)s
      AND c.submitted_on BETWEEN DATE '2026-03-01' AND DATE '2026-03-31'
)
-- The NULL claim ID identifies the cohort total. Unknown liability stays NULL.
SELECT claim_id, sum(allowed), sum(estimated_allowed), sum(patient_responsibility),
       sum(payer_due), sum(paid), sum(greatest(payer_due - paid, 0))
           FILTER (WHERE payer_due IS NOT NULL)
FROM terms
GROUP BY GROUPING SETS ((claim_id), ())
