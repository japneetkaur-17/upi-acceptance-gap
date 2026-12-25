-- Every row is one test. `failures` must be 0 for a 'hard' test; 'info' tests are documented, not fixed.
CREATE OR REPLACE TABLE dq_results AS
SELECT 'Duplicate district-quarters' AS test, 'hard' AS kind,
       COUNT(*) - COUNT(DISTINCT (district_id, quarter_id)) AS failures FROM fact_district_quarter
UNION ALL
SELECT 'Negative or zero users', 'hard', COUNT(*) FROM fact_district_quarter WHERE registered_users <= 0
UNION ALL
SELECT 'Quarters where district transactions differ from the published national total by >0.01%', 'hard', COUNT(*)
FROM (SELECT quarter_id, SUM(txn_count) AS n FROM fact_district_quarter GROUP BY 1) f
JOIN (SELECT year * 4 + quarter AS quarter_id, SUM(txn_count) AS n FROM stg_national_category GROUP BY 1) c USING (quarter_id)
WHERE ABS(f.n / c.n - 1) > 0.0001
UNION ALL
SELECT 'Latest-quarter districts with a missing metric', 'hard', COUNT(*)
FROM fact_district_quarter
WHERE quarter_id = (SELECT MAX(quarter_id) FROM dim_quarter)
  AND (txn_count IS NULL OR registered_merchants IS NULL)
UNION ALL
SELECT 'Older district-quarters with no merchant record', 'info', COUNT(*)
FROM fact_district_quarter WHERE registered_merchants IS NULL
UNION ALL
-- Merchants are a life-to-date count, so a fall means the register was corrected, not that shops closed.
SELECT 'Merchant count fell >2% in a quarter (impossible for a life-to-date count)', 'info', COUNT(*)
FROM (SELECT registered_merchants / LAG(registered_merchants) OVER (PARTITION BY district_id ORDER BY quarter_id) - 1 AS chg
      FROM fact_district_quarter WHERE registered_merchants >= 100) WHERE chg < -0.02;
