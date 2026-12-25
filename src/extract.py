"""Step 1. Download PhonePe Pulse and flatten ~5,000 nested JSON files into 4 tidy CSVs."""
import json
import subprocess
import pandas as pd
from common import RAW, PROC, PULSE_COMMIT


def download():
    if RAW.exists():
        return
    RAW.mkdir(parents=True)
    run = lambda *a: subprocess.run(["git", "-C", str(RAW), *a], check=True)
    run("init", "-q")
    run("remote", "add", "origin", "https://github.com/PhonePe/pulse.git")
    run("fetch", "-q", "--depth", "1", "origin", PULSE_COMMIT)
    run("checkout", "-q", "FETCH_HEAD")


def tidy(slug):
    """'tamil-nadu' -> 'Tamil Nadu', 'pune district' -> 'Pune'"""
    name = slug.replace("-", " ").strip()
    name = name.removesuffix(" district")
    return " ".join(w if w in ("and", "&") else w.capitalize() for w in name.split())


def read_map(kind):
    """kind = transaction | user | merchant. Returns one row per district per quarter."""
    rows = []
    for f in sorted((RAW / "data/map" / kind / "hover/country/india/state").glob("*/*/*.json")):
        state, year, quarter = f.parts[-3], int(f.parts[-2]), int(f.stem)
        data = json.loads(f.read_text())["data"]
        if kind == "transaction":
            for r in data["hoverDataList"] or []:
                m = r["metric"][0]
                rows.append((tidy(state), tidy(r["name"]), year, quarter, m["count"], m["amount"]))
        else:
            for name, v in (data["hoverData"] or {}).items():
                rows.append((tidy(state), tidy(name), year, quarter, v["registeredCount"]))
    cols = {"transaction": ["txn_count", "txn_value"], "user": ["registered_users"],
            "merchant": ["registered_merchants"]}[kind]
    return pd.DataFrame(rows, columns=["state", "district", "year", "quarter", *cols])


def read_national_category():
    rows = []
    for f in sorted((RAW / "data/aggregated/transaction/country/india").glob("20*/*.json")):
        for r in json.loads(f.read_text())["data"]["transactionData"]:
            rows.append((int(f.parts[-2]), int(f.stem), r["name"], r["paymentInstruments"][0]["count"]))
    return pd.DataFrame(rows, columns=["year", "quarter", "category", "txn_count"])


def read_state_category():
    """Payment type (P2P / Retail / Utility) is only published by state, not by district."""
    rows = []
    for f in sorted((RAW / "data/aggregated/transaction/country/india/state").glob("*/*/*.json")):
        for r in json.loads(f.read_text())["data"]["transactionData"] or []:
            rows.append((tidy(f.parts[-3]), int(f.parts[-2]), int(f.stem), r["name"], r["paymentInstruments"][0]["count"]))
    return pd.DataFrame(rows, columns=["state", "year", "quarter", "category", "txn_count"])


def main():
    download()
    PROC.mkdir(parents=True, exist_ok=True)
    for kind, name in [("transaction", "stg_transactions"), ("user", "stg_users"), ("merchant", "stg_merchants")]:
        df = read_map(kind)
        df.to_csv(PROC / f"{name}.csv", index=False)
        print(f"{name}: {len(df):,} rows")
    read_national_category().to_csv(PROC / "stg_national_category.csv", index=False)
    read_state_category().to_csv(PROC / "stg_state_category.csv", index=False)


if __name__ == "__main__":
    main()
