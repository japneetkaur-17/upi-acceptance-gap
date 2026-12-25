"""Step 3. What is one more merchant worth, compared with one more user?

Main model (one row per district, change over 3 years, Q3 2023 -> Q3 2026):
    change in log(transactions) = a * change in log(users) + b * change in log(merchants) + state effects
`b` is an elasticity: if merchants grow 10%, transactions grow about b*10%, holding user growth and state fixed.
This is an ASSOCIATION, not proof of cause. The README explains the pilot that would test cause.
"""
import json
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from common import PROC, connect

SEED = 7
LATEST = 2026 * 4 + 3


def load():
    con = connect(read_only=True)
    df = con.sql("SELECT m.* FROM v_metrics m JOIN v_eligible USING (district_id)").df()
    bench = con.sql("SELECT * FROM v_benchmarked").df()
    con.close()
    return df, bench


def change(df, start, end):
    """Log change of each metric for each district between two quarters."""
    a = df[df.quarter_id == start].set_index("district_id")
    b = df[df.quarter_id == end].set_index("district_id")
    both = a.index.intersection(b.index)
    a, b = a.loc[both], b.loc[both]
    out = pd.DataFrame({
        "state": a.state,
        "d_txn": np.log(b.txn_count / a.txn_count),
        "d_users": np.log(b.registered_users / a.registered_users),
        "d_merch": np.log(b.registered_merchants / a.registered_merchants),
        "start_density": a.merchants_per_1000_users})
    return out.replace([np.inf, -np.inf], np.nan).dropna()


def fit(d, y="d_txn"):
    """OLS with state effects; standard errors clustered by state (districts in a state move together)."""
    d = d.reset_index(drop=True)
    return smf.ols(f"{y} ~ d_users + d_merch + C(state)", d).fit(
        cov_type="cluster", cov_kwds={"groups": d.state.astype("category").cat.codes})


def row(name, d, y="d_txn"):
    m = fit(d, y)
    lo, hi = m.conf_int().loc["d_merch"]
    return dict(test=name, districts=len(d), merchant_elasticity=m.params["d_merch"], ci_low=lo, ci_high=hi,
                p_value=m.pvalues["d_merch"], user_elasticity=m.params["d_users"])


def bootstrap(d, tpu, tpm, n=2000):
    """Resample whole states to get a range for the merchant-vs-user break-even ratio."""
    x = d.copy()
    for c in ["d_txn", "d_users", "d_merch"]:          # removing state means = state effects
        x[c] -= x.groupby("state")[c].transform("mean")
    parts = [g[["d_users", "d_merch", "d_txn"]].to_numpy(dtype=float) for _, g in x.groupby("state")]
    rng, out = np.random.default_rng(SEED), []
    for _ in range(n):
        s = np.vstack([parts[i] for i in rng.integers(0, len(parts), len(parts))])
        b = np.linalg.lstsq(s[:, :2], s[:, 2], rcond=None)[0]
        out.append((b[1] * tpm, b[0] * tpu, b[1] * tpm / (b[0] * tpu)))
    return np.percentile(np.array(out), [2.5, 97.5], axis=0)


def state_check():
    """Second method, stricter outcome: merchant ("Retail") payments only.

    Payment type is published by state, not district, so this has only ~30 data points. Manipur is left out
    of the main version: its internet was shut down in the starting quarter (Q3 2023), so its growth is a
    rebound, and one state should not decide the answer. The result with Manipur is reported too.
    """
    con = connect(read_only=True)
    s = con.sql("""SELECT m.state, m.quarter_id, SUM(m.registered_users) AS u, SUM(m.registered_merchants) AS mer, ANY_VALUE(c.txn_count) AS retail
        FROM v_metrics m JOIN stg_state_category c ON c.state = m.state AND c.year = m.year AND c.quarter = m.quarter AND c.category = 'Retail'
        GROUP BY 1, 2""").df()
    con.close()
    a, b = (s[s.quarter_id == q].set_index("state") for q in (LATEST - 12, LATEST))
    b = b.reindex(a.index)
    d = np.log(b[["retail", "u", "mer"]] / a[["retail", "u", "mer"]])[b.u > 5e5].dropna()

    def run(x):
        m = smf.ols("retail ~ u + mer", x).fit(cov_type="HC1")
        return m.params["mer"], m.params["u"], *m.conf_int().loc["mer"], m.pvalues["mer"]
    e, eu, lo, hi, p = run(d.drop(index="Manipur"))
    w = run(d)
    per_m, per_u = b.retail.sum() / b.mer.sum(), b.retail.sum() / b.u.sum()
    return dict(states=len(d) - 1, merchant_elasticity=e, ci=[lo, hi], p=p, user_elasticity=eu,
                avg_retail_per_merchant=per_m, avg_retail_per_user=per_u,
                marginal_per_merchant=e * per_m, marginal_per_user=eu * per_u,
                breakeven_ratio=e * per_m / (eu * per_u),
                with_manipur=dict(merchant_elasticity=w[0], user_elasticity=w[1], ci=[w[2], w[3]]))


def gap_closure(bench, start):
    """Of districts >=10% below their state median, how much of the gap closed one year later?"""
    a = bench[(bench.quarter_id == start) & (bench.peers >= 8)].set_index("district_id")
    b = bench[bench.quarter_id == start + 4].set_index("district_id")
    a = a[a.usage_index < 0.9]
    return ((b.usage_index.reindex(a.index) - a.usage_index) / (1 - a.usage_index)).dropna()


def pilot(df, bench):
    """Pair similar 'Activate users' districts in a state; use last year's noise to size a randomised pilot."""
    g = change(df, LATEST - 4, LATEST)[["d_txn"]]
    p = change(df, LATEST - 8, LATEST - 4)[["d_txn"]].rename(columns={"d_txn": "prior"})
    b = bench[(bench.quarter_id == LATEST - 4) & (bench.play == "Activate users")].set_index("district_id")
    b = b.join(g, how="inner").join(p, how="inner").sort_values(["state", "registered_users"])
    diffs = []
    for _, s in b.groupby("state"):
        for i in range(0, len(s) - 1, 2):
            diffs.append(s.d_txn.iloc[i] - s.d_txn.iloc[i + 1])
    sd = float(np.std(diffs, ddof=1))
    return dict(available_pairs=len(diffs), sd_pair_difference=sd,
                min_detectable_lift={str(n): 2.8 * sd / np.sqrt(n) for n in (20, 30, 40, 60)})


def main():
    df, bench = load()
    now = df[df.quarter_id == LATEST]
    tpu = now.txn_count.sum() / now.registered_users.sum()
    tpm = now.txn_count.sum() / now.registered_merchants.sum()

    d = change(df, LATEST - 12, LATEST)
    main_fit = row("Main: 3-year change", d)
    m = fit(d)
    tests = [
        main_fit,
        row("2-year change", change(df, LATEST - 8, LATEST)),
        row("4-year change", change(df, LATEST - 16, LATEST)),
        row("Earlier 3 years (2020-23)", change(df, LATEST - 24, LATEST - 12)),
        row("Drop districts whose register shrank", d[d.d_merch >= 0]),
        row("Trim top and bottom 2% of merchant growth", d[d.d_merch.between(*d.d_merch.quantile([.02, .98]))]),
        row("Start density under 40", d[d.start_density < 40]),
        row("Start density 40-60", d[d.start_density.between(40, 60)]),
        row("Start density 60-80", d[d.start_density.between(60, 80, inclusive="right")]),
        row("Start density over 80", d[d.start_density > 80]),
    ]
    # Placebo: merchant growth AFTER 2023 cannot cause payment growth BEFORE 2023.
    past = change(df, LATEST - 24, LATEST - 12)
    pl = past[["state", "d_txn", "d_users"]].join(d[["d_merch"]], how="inner")
    tests.append(row("Placebo: future merchants vs past payments", pl))
    tests.append(row("Drop Manipur", d[d.state != "Manipur"]))
    sm = state_check()
    tests.append(dict(test="Second method: states, merchant payments only", districts=sm["states"], merchant_elasticity=sm["merchant_elasticity"],
                      ci_low=sm["ci"][0], ci_high=sm["ci"][1], p_value=sm["p"], user_elasticity=sm["user_elasticity"]))
    tests = pd.DataFrame(tests)
    tests.to_csv(PROC / "robustness.csv", index=False)

    lo, hi = bootstrap(d, tpu, tpm)
    mm, mu = main_fit["merchant_elasticity"] * tpm, main_fit["user_elasticity"] * tpu
    closes = {str(s // 4 if s % 4 else s // 4 - 1): gap_closure(bench, s) for s in (LATEST - 12, LATEST - 8, LATEST - 4)}
    allc = pd.concat(closes.values())
    cur = bench[bench.quarter_id == LATEST]
    act = cur[cur.play == "Activate users"]
    prev = bench[bench.quarter_id == LATEST - 4].set_index("district_id").usage_index
    ci_u = m.conf_int().loc["d_users"]
    res = dict(
        districts_in_model=len(d), r_squared=m.rsquared,
        merchant_elasticity=main_fit["merchant_elasticity"], merchant_ci=[main_fit["ci_low"], main_fit["ci_high"]],
        merchant_p=main_fit["p_value"],
        user_elasticity=main_fit["user_elasticity"], user_ci=[ci_u[0], ci_u[1]],
        avg_txns_per_merchant=tpm, avg_txns_per_user=tpu,
        marginal_txns_per_merchant=mm, marginal_merchant_ci=[lo[0], hi[0]],
        marginal_txns_per_user=mu, marginal_user_ci=[lo[1], hi[1]],
        breakeven_ratio=mm / mu, breakeven_ci=[lo[2], hi[2]],
        activate_districts=len(act), activate_users=float(act.registered_users.sum()),
        activate_gap=float(act.usage_gap_txns.sum()), activate_gap_share=float(act.usage_gap_txns.sum() / now.txn_count.sum()),
        gap_closed_median=float(allc.median()), gap_closed_p75=float(allc.quantile(.75)),
        gap_closed_median_by_start={k: float(v.median()) for k, v in closes.items()},
        usage_rank_persistence=float(cur.set_index("district_id").usage_index.corr(prev, method="spearman")),
        realistic_gain=float(act.usage_gap_txns.sum() * allc.quantile(.75)),
        state_method=sm,
        pilot=pilot(df, bench))
    # Small table the Power BI report reads, so its break-even figures always match this model.
    pd.DataFrame([
        ("Districts, all payments", "Average merchant", 1, tpm, None, None),
        ("Districts, all payments", "Next merchant", 2, mm, lo[0], hi[0]),
        ("Districts, all payments", "Next user", 3, mu, lo[1], hi[1]),
        ("States, shop payments", "Average merchant", 1, sm["avg_retail_per_merchant"], None, None),
        ("States, shop payments", "Next merchant", 2, sm["marginal_per_merchant"],
         sm["ci"][0] * sm["avg_retail_per_merchant"], sm["ci"][1] * sm["avg_retail_per_merchant"]),
        ("States, shop payments", "Next user", 3, sm["marginal_per_user"], None, None),
    ], columns=["method", "item", "item_order", "payments_per_quarter", "ci_low", "ci_high"]
    ).to_csv(PROC.parents[1] / "powerbi" / "data" / "model_results.csv", index=False)
    (PROC / "results.json").write_text(json.dumps(res, indent=2))
    cur.to_csv(PROC / "district_latest.csv", index=False)
    print(json.dumps(res, indent=2))
    print(tests.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
