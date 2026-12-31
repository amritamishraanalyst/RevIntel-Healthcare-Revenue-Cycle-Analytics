-- Select one scope before aggregation. Each scope independently covers the cohort.
CREATE OR REPLACE VIEW scorecard AS
WITH totals AS (
    SELECT CASE grouping(payer,department,cohort_month,cohort_quarter)
               WHEN 15 THEN 'executive' WHEN 7 THEN 'payer' WHEN 11 THEN 'department'
               WHEN 13 THEN 'month' WHEN 14 THEN 'quarter' WHEN 5 THEN 'payer month'
           END AS scope, payer, department, coalesce(cohort_month,cohort_quarter) AS period,
           count(*) AS claims, count(*) FILTER (WHERE initial<>'pending') AS decided,
           count(*) FILTER (WHERE initial='denied') AS denied,
           count(*) FILTER (WHERE initial='approved') AS approved,
           count(*) FILTER (WHERE initial='pending') AS pending,
           count(*) FILTER (WHERE status='denied') AS current_denied,
           count(*) FILTER (WHERE status='approved') AS current_approved,
           count(*) FILTER (WHERE status='pending') AS current_pending,
           sum(billed) AS billed, sum(confirmed) AS confirmed, sum(estimate) AS estimated,
           sum(patient_due) AS patient_due, sum(payer_due) AS payer_due,
           sum(gross) AS gross, sum(reversals) AS reversals, sum(net) AS net,
           sum(difference) AS difference, sum(outstanding) AS outstanding,
           count(*) FILTER (WHERE balance_class='awaiting first payment') AS awaiting_count,
           sum(outstanding) FILTER (WHERE balance_class='awaiting first payment') AS awaiting_first,
           count(potential_underpayment) AS partial_candidates,
           sum(potential_underpayment) AS potential_underpayment,
           count(first_paid) AS paid_claims, avg(days_to_first_payment) AS mean_payment_days,
           count(filed) AS appeals, count(resolved) AS resolved,
           count(*) FILTER (WHERE outcome='overturned') AS overturned,
           count(*) FILTER (WHERE outcome='upheld') AS upheld,
           count(*) FILTER (WHERE outcome='pending') AS pending_appeals,
           avg(resolution_days) AS mean_resolution_days,
           sum(post_appeal_net) AS post_appeal_net, min(age_days) AS min_followup_days
    FROM claim_detail
    GROUP BY GROUPING SETS ((), (payer), (department), (cohort_month),
                            (cohort_quarter), (payer,cohort_month))
)
SELECT *, denied::numeric/nullif(decided,0) AS denial_rate,
       approved::numeric/nullif(decided,0) AS approval_rate,
       net/nullif(payer_due,0) AS collection_ratio,
       appeals::numeric/nullif(denied,0) AS filing_rate,
       overturned::numeric/nullif(resolved,0) AS success_rate
FROM totals;

CREATE OR REPLACE VIEW executive AS SELECT * FROM scorecard WHERE scope='executive';

CREATE OR REPLACE VIEW performance AS
SELECT *, net/nullif(sum(net) OVER (PARTITION BY scope),0) AS net_share,
       dense_rank() OVER (PARTITION BY scope ORDER BY outstanding DESC NULLS LAST) AS balance_rank,
       CASE WHEN denial_rate IS NOT NULL THEN
           dense_rank() OVER (PARTITION BY scope ORDER BY denial_rate DESC NULLS LAST)
       END AS denial_rank
FROM scorecard WHERE scope IN ('payer','department');

CREATE OR REPLACE VIEW appeal_effectiveness AS
SELECT scope, payer, department, denied, appeals, filing_rate, resolved, overturned,
       upheld, pending_appeals, success_rate, mean_resolution_days, post_appeal_net
FROM scorecard WHERE scope IN ('executive','payer','department');

-- A calendar spine makes prior-period comparisons safe across empty periods.
CREATE OR REPLACE VIEW trends AS
WITH calendar AS (
    SELECT DISTINCT unit, date_trunc(unit,day)::date AS period
    FROM reporting_dates CROSS JOIN (VALUES ('month'),('quarter')) grain(unit)
    CROSS JOIN LATERAL generate_series(starts::timestamp,cutoff::timestamp,interval '1 month') day
), receipts AS (
    SELECT coalesce(m,q) AS period, CASE WHEN grouping(m)=0 THEN 'month' ELSE 'quarter' END AS unit,
           sum(amount) AS posted_net
    FROM (SELECT date_trunc('month',posted)::date AS m,
                 date_trunc('quarter',posted)::date AS q, amount FROM posted_cash) x
    GROUP BY GROUPING SETS ((m),(q))
), periods AS (
    SELECT t.unit,t.period,coalesce(s.claims,0) AS claims,s.denied,s.denial_rate,
           s.payer_due,s.net AS cohort_net,s.outstanding,s.min_followup_days,
           coalesce(r.posted_net,0) AS posted_net
    FROM calendar t LEFT JOIN receipts r USING(unit,period)
    LEFT JOIN scorecard s ON s.scope=t.unit AND s.period=t.period
)
SELECT *, posted_net-lag(posted_net) OVER w AS posted_change,
       posted_net-lag(posted_net, CASE WHEN unit='month' THEN 12 ELSE 4 END) OVER w AS posted_yoy,
       claims-lag(claims) OVER w AS volume_change,
       denial_rate-lag(denial_rate) OVER w AS denial_rate_change,
       CASE WHEN row_number() OVER w>=3 THEN
           avg(posted_net) OVER (w ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)
       END AS rolling_three_net
FROM periods WINDOW w AS (PARTITION BY unit ORDER BY period);
