"""Step 2. Load the CSVs into DuckDB, run the SQL model, stop if a hard data-quality test fails."""
from common import ROOT, PROC, connect


def main():
    con = connect()
    for name in ["stg_transactions", "stg_users", "stg_merchants", "stg_national_category", "stg_state_category"]:
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM read_csv_auto('{(PROC / (name + '.csv')).as_posix()}')")
    for f in ["01_schema.sql", "02_quality_checks.sql", "03_metrics.sql"]:
        con.execute((ROOT / "sql" / f).read_text())
    dq = con.sql("SELECT * FROM dq_results").df()
    print(dq.to_string(index=False))
    dq.to_csv(PROC / "dq_results.csv", index=False)
    bad = dq[(dq.kind == "hard") & (dq.failures > 0)]
    if len(bad):
        raise SystemExit("Hard data-quality test failed - fix before analysing.")
    # Star-schema export for Power BI
    pbi = ROOT / "powerbi" / "data"
    pbi.mkdir(parents=True, exist_ok=True)
    for t in ["dim_district", "dim_quarter", "fact_district_quarter"]:
        con.sql(f"SELECT * FROM {t} ORDER BY 1, 2").write_csv(str(pbi / f"{t}.csv"))
    con.sql("""SELECT district_id, play, peers, state_txns_per_user, state_merchant_density, usage_index, usage_gap_txns
               FROM v_benchmarked WHERE quarter_id = (SELECT MAX(quarter_id) FROM dim_quarter)
               ORDER BY 1""").write_csv(str(pbi / "district_play_latest.csv"))
    con.close()


if __name__ == "__main__":
    main()
