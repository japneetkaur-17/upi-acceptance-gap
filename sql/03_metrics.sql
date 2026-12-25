-- Metric layer. Python, Excel and the dashboard all read these views, so each KPI has one definition.
CREATE OR REPLACE VIEW v_metrics AS
SELECT
    f.*, d.state, d.district, q.year, q.quarter, q.quarter_label,
    f.txn_count            / f.registered_users     AS txns_per_user,
    1000.0 * f.registered_merchants / f.registered_users AS merchants_per_1000_users,
    f.txn_count            / NULLIF(f.registered_merchants, 0) AS txns_per_merchant,
    f.txn_value            / NULLIF(f.txn_count, 0) AS avg_ticket
FROM fact_district_quarter f
JOIN dim_district d USING (district_id)
JOIN dim_quarter  q USING (quarter_id);

-- Very small districts make ratios unstable, so they are left out of the analysis (not out of the totals).
CREATE OR REPLACE VIEW v_eligible AS
SELECT district_id FROM fact_district_quarter
WHERE quarter_id = (SELECT MAX(quarter_id) FROM dim_quarter)
  AND registered_users >= 20000 AND registered_merchants >= 100;

-- Compare each district with its OWN state: language, income and rival-app strength differ by state.
CREATE OR REPLACE VIEW v_benchmarked AS
WITH bench AS (
    SELECT state, quarter_id,
           COUNT(*)                          AS peers,
           MEDIAN(txns_per_user)             AS state_txns_per_user,
           MEDIAN(merchants_per_1000_users)  AS state_merchant_density
    FROM v_metrics JOIN v_eligible USING (district_id)
    GROUP BY 1, 2)
SELECT m.*, b.peers, b.state_txns_per_user, b.state_merchant_density,
       m.txns_per_user / b.state_txns_per_user AS usage_index,
       GREATEST(b.state_txns_per_user - m.txns_per_user, 0) * m.registered_users AS usage_gap_txns,
       CASE
         WHEN b.peers < 8 THEN 'Too few peers'
         WHEN m.txns_per_user <  b.state_txns_per_user AND m.merchants_per_1000_users >= b.state_merchant_density THEN 'Activate users'
         WHEN m.txns_per_user <  b.state_txns_per_user THEN 'Test merchants first'
         WHEN m.merchants_per_1000_users < b.state_merchant_density THEN 'Watch capacity'
         ELSE 'Maintain'
       END AS play
FROM v_metrics m
JOIN v_eligible USING (district_id)
JOIN bench b ON b.state = m.state AND b.quarter_id = m.quarter_id;
