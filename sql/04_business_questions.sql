-- Q1. Is merchant coverage keeping up with users and payments?
SELECT quarter_label,
       ROUND(1000.0 * SUM(registered_merchants) / SUM(registered_users), 1) AS merchants_per_1000_users,
       ROUND(SUM(txn_count) / SUM(registered_users), 1)                     AS txns_per_user,
       ROUND(SUM(txn_count) / SUM(registered_merchants), 0)                 AS txns_per_merchant
FROM v_metrics WHERE quarter = 3 GROUP BY quarter_id, quarter_label ORDER BY quarter_id;

-- Q2. Which states lead and lag on usage, and does merchant density explain the order?
SELECT state,
       ROUND(SUM(txn_count) / SUM(registered_users), 1) AS txns_per_user,
       RANK() OVER (ORDER BY SUM(txn_count) / SUM(registered_users) DESC) AS usage_rank,
       RANK() OVER (ORDER BY SUM(registered_merchants) / SUM(registered_users) DESC) AS merchant_density_rank
FROM v_metrics WHERE quarter_id = (SELECT MAX(quarter_id) FROM dim_quarter)
GROUP BY state HAVING SUM(registered_users) > 5000000 ORDER BY usage_rank;

-- Q3. In how many districts did merchant density FALL over 3 years while usage per user ROSE?
WITH w AS (
  SELECT m.*, LAG(merchants_per_1000_users, 12) OVER p AS dens_3y, LAG(txns_per_user, 12) OVER p AS tpu_3y
  FROM v_metrics m JOIN v_eligible USING (district_id)
  WINDOW p AS (PARTITION BY district_id ORDER BY quarter_id))
SELECT COUNT(*) AS districts,
       COUNT(*) FILTER (WHERE merchants_per_1000_users < dens_3y) AS density_fell,
       COUNT(*) FILTER (WHERE merchants_per_1000_users < dens_3y AND txns_per_user > tpu_3y) AS density_fell_usage_rose
FROM w WHERE quarter_id = (SELECT MAX(quarter_id) FROM dim_quarter) AND dens_3y IS NOT NULL;

-- Q4. How are districts split across the four plays?
SELECT play, COUNT(*) AS districts,
       ROUND(SUM(registered_users) / 1e6, 1) AS users_mn,
       ROUND(SUM(usage_gap_txns) / 1e6, 0)   AS usage_gap_mn_txns
FROM v_benchmarked WHERE quarter_id = (SELECT MAX(quarter_id) FROM dim_quarter)
GROUP BY play ORDER BY usage_gap_mn_txns DESC;

-- Q5. Which districts should an activation campaign look at first?
SELECT state, district, ROUND(registered_users / 1e6, 2) AS users_mn,
       ROUND(txns_per_user, 1) AS txns_per_user, ROUND(state_txns_per_user, 1) AS state_median,
       ROUND(merchants_per_1000_users, 1) AS merchants_per_1000,
       ROUND(usage_gap_txns / 1e6, 1) AS gap_mn_txns
FROM v_benchmarked
WHERE quarter_id = (SELECT MAX(quarter_id) FROM dim_quarter) AND play = 'Activate users'
ORDER BY usage_gap_txns DESC LIMIT 20;

-- Q6. How concentrated is the gap? (Pareto: does a short list cover most of it?)
WITH r AS (
  SELECT ROW_NUMBER() OVER (ORDER BY usage_gap_txns DESC) AS rnk,
         SUM(usage_gap_txns) OVER (ORDER BY usage_gap_txns DESC ROWS UNBOUNDED PRECEDING) / SUM(usage_gap_txns) OVER () AS cum_share
  FROM v_benchmarked WHERE quarter_id = (SELECT MAX(quarter_id) FROM dim_quarter) AND play = 'Activate users')
SELECT rnk AS top_n_districts, ROUND(100 * cum_share, 1) AS pct_of_gap FROM r WHERE rnk IN (5, 10, 20, 50, 100) ORDER BY rnk;

-- Q7. Do gaps close on their own? (Where were last year's 'Activate users' districts a year later?)
WITH a AS (SELECT district_id, play FROM v_benchmarked WHERE quarter_id = (SELECT MAX(quarter_id) - 4 FROM dim_quarter)),
     b AS (SELECT district_id, play FROM v_benchmarked WHERE quarter_id = (SELECT MAX(quarter_id) FROM dim_quarter))
SELECT b.play AS play_one_year_later, COUNT(*) AS districts,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM a JOIN b USING (district_id) WHERE a.play = 'Activate users' GROUP BY 1 ORDER BY 2 DESC;
