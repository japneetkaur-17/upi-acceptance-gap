"""Step 4. Write the dashboard (docs/index.html, served by GitHub Pages) and the README charts."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from common import ROOT, PROC, FIG, connect

BLUE, GREY, INK = "#257de0", "#a9ada6", "#191919"
SHORT = ["Main: 3-year", "2-year", "4-year", "2020-23", "Drop shrunk registers", "Trim extremes", "Density under 40",
         "Density 40-60", "Density 60-80", "Density over 80", "Placebo", "Drop Manipur", "States, shop pay"]


def payload():
    con = connect(read_only=True)
    trend = con.sql("""SELECT quarter_label AS l, 1000.0*SUM(registered_merchants)/SUM(registered_users) AS d,
        SUM(txn_count)/SUM(registered_users) AS u FROM v_metrics GROUP BY quarter_id, quarter_label ORDER BY quarter_id""").df()
    con.close()
    d = pd.read_csv(PROC / "district_latest.csv").sort_values(["state", "district"])
    dist = [[r.state, r.district, round(r.registered_users / 1e6, 3), round(r.txns_per_user, 2),
             round(r.state_txns_per_user, 2), round(r.merchants_per_1000_users, 2), round(r.usage_gap_txns / 1e6, 3),
             r.play, round(r.usage_index, 3), round(r.merchants_per_1000_users / r.state_merchant_density, 3)]
            for r in d.itertuples()]
    act = d[d.play == "Activate users"].usage_gap_txns.sort_values(ascending=False)
    t = pd.read_csv(PROC / "robustness.csv")
    tests = [dict(test=r.test, short=s, e=r.merchant_elasticity, lo=r.ci_low, hi=r.ci_high, n=r.districts)
             for r, s in zip(t.itertuples(), SHORT, strict=True)]
    return dict(res=json.loads((PROC / "results.json").read_text()), trend=trend.round(2).to_dict("records"),
                dist=dist, tests=tests, top20=round(100 * act.head(20).sum() / act.sum()),
                plays=["Activate users", "Test merchants first", "Watch capacity", "Maintain", "Too few peers"])


def figures(p):
    FIG.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": GREY, "text.color": INK})
    t = pd.DataFrame(p["trend"])
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    for a, k, title in [(ax[0], "d", "Merchants per 1,000 users"), (ax[1], "u", "Payments per user, per quarter")]:
        a.plot(range(len(t)), t[k], color=BLUE, lw=2)
        a.set_title(title, loc="left", fontweight="bold")
        a.set_xticks(range(0, len(t), 8), [x[:4] for x in t.l[::8]])
        a.set_ylim(0)
        a.grid(axis="y", color="#e6e8e3")
        a.annotate(f"{t[k].iloc[-1]:.0f}", (len(t) - 1, t[k].iloc[-1]), xytext=(6, -4), textcoords="offset points", fontweight="bold")
    fig.tight_layout(); fig.savefig(FIG / "trend.png", dpi=150); plt.close(fig)

    r, st = p["res"], p["res"]["state_method"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3))
    data = [("All payments, 737 districts", r["avg_txns_per_merchant"], r["marginal_txns_per_merchant"], r["marginal_merchant_ci"]),
            ("Shop payments only, 30 states", st["avg_retail_per_merchant"], st["marginal_per_merchant"],
             [c * st["avg_retail_per_merchant"] for c in st["ci"]])]
    for a, (title, avg, nxt, ci) in zip(axes, data):
        a.barh(["Average merchant", "Next merchant"], [avg, nxt], color=[GREY, BLUE], height=.5)
        a.plot(ci, [1, 1], color=INK, lw=2)
        a.text(avg + 10, 0, f"{avg:.0f}", va="center", fontweight="bold")
        a.text(ci[1] + 10, 1, f"{nxt:.0f}", va="center", fontweight="bold")
        a.set_title(title, loc="left", fontweight="bold"); a.set_xlim(0, 880); a.invert_yaxis()
        a.set_xlabel("Payments per quarter (black line = 95% range)")
    fig.tight_layout(); fig.savefig(FIG / "average_vs_next.png", dpi=150); plt.close(fig)


def main():
    p = payload()
    html = (ROOT / "src" / "dashboard_template.html").read_text(encoding="utf-8")
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "index.html").write_text(html.replace("/*DATA*/", json.dumps(p, separators=(",", ":"))), encoding="utf-8")
    figures(p)


if __name__ == "__main__":
    main()
