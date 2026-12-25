-- Star schema: 2 dimensions + 1 fact table.
-- Grain of the fact table: one row per district per quarter.
CREATE OR REPLACE TABLE dim_quarter AS
SELECT DISTINCT
    year * 4 + quarter                        AS quarter_id,
    year, quarter,
    year || '-Q' || quarter                   AS quarter_label,
    make_date(year, (quarter - 1) * 3 + 1, 1) AS quarter_start
FROM stg_transactions;

CREATE OR REPLACE TABLE dim_district AS
SELECT
    ROW_NUMBER() OVER (ORDER BY state, district) AS district_id,
    state, district
FROM (SELECT DISTINCT state, district FROM stg_transactions
      UNION
      SELECT DISTINCT state, district FROM stg_users);

CREATE OR REPLACE TABLE fact_district_quarter AS
SELECT
    d.district_id,
    u.year * 4 + u.quarter AS quarter_id,
    t.txn_count, t.txn_value,
    u.registered_users,
    m.registered_merchants
FROM stg_users u
JOIN dim_district d USING (state, district)
LEFT JOIN stg_transactions t USING (state, district, year, quarter)
LEFT JOIN stg_merchants    m USING (state, district, year, quarter);
