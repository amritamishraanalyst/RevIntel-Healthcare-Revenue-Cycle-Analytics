-- March 2026 acceptance snapshot; one output row per submitted claim.
WITH cash AS (
    SELECT claim_id, count(*) AS transactions, sum(amount) AS paid
    FROM payments
    WHERE posted_on <= DATE '2026-03-31'
    GROUP BY claim_id
), balances AS (
    SELECT c.claim_id, c.first_decision, c.current_status,
           coalesce(cash.transactions, 0) AS transactions,
           coalesce(cash.paid, 0) AS paid,
           CASE WHEN c.current_status = 'Approved'
                THEN c.allowed - c.patient_responsibility - coalesce(cash.paid, 0)
           END AS gap
    FROM claims c LEFT JOIN cash USING (claim_id)
    WHERE c.batch_id = %(batch)s
      AND c.submitted_on BETWEEN DATE '2026-03-01' AND DATE '2026-03-31'
)
SELECT b.*, CASE
    WHEN EXISTS (SELECT 1 FROM denials d WHERE d.claim_id = b.claim_id
                 AND d.review_status = 'Open') THEN 'Denial review'
    WHEN current_status = 'Pending' THEN 'Pending'
    WHEN gap > 0 THEN 'Underpayment'
    WHEN gap = 0 THEN 'Balanced'
    ELSE 'Review'
END AS route
FROM balances b ORDER BY claim_id
