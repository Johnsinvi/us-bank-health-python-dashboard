"""Transform cached FDIC raw JSON into the tidy quarterly panel.

Input : data/raw/institutions_top20.json + financials_<CERT>.json (from fetch.py)
Output: data/processed/panel.csv  - one row per bank-quarter, 2015-Q1 onward,
        with the 6 scorecard KPIs, context columns, and peer medians.

Validation anchors (script fails loudly if broken):
  A1: JPMorgan Chase ranks #1 by assets in the latest quarter.
  A2: NPL ratio recomputed from components (NCLNLS/LNLSGR) matches the
      API's NCLNLSR within 0.01 pp for every row that has both.
  A3: the peer-median NPL ratio in 2020-Q4 exceeds 2019-Q4 (credit shock
      must be visible, else the panel is broken).
"""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

KPI_COLS = ["roa", "roe", "nim", "efficiency", "npl_ratio", "coverage"]


def load_banks() -> pd.DataFrame:
    rows = [r["data"] for r in json.loads((RAW / "institutions_top20.json").read_text(encoding="utf-8"))["data"]]
    banks = pd.DataFrame(rows)[["CERT", "NAME", "CITY", "STALP", "ASSET"]]
    return banks.rename(columns={"ASSET": "assets_latest"})


def load_financials(certs: list) -> pd.DataFrame:
    frames = []
    for cert in certs:
        rows = [r["data"] for r in json.loads((RAW / f"financials_{cert}.json").read_text(encoding="utf-8"))["data"]]
        df = pd.DataFrame(rows)
        df["CERT"] = cert
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def main() -> None:
    banks = load_banks()
    fin = load_financials(banks["CERT"].tolist())

    fin["date"] = pd.to_datetime(fin["REPDTE"], format="%Y%m%d")
    fin = fin[fin["date"] >= "2015-01-01"].copy()
    fin["quarter"] = fin["date"].dt.to_period("Q").astype(str)  # e.g. 2020Q4

    panel = fin.rename(columns={
        "ROA": "roa", "ROE": "roe", "NIMY": "nim", "EEFFR": "efficiency",
        "NCLNLSR": "npl_ratio", "LNATRESR": "allowance_to_loans",
        "LNLSDEPR": "loan_to_deposit", "ASSET": "assets", "DEP": "deposits",
        "EQ": "equity", "NETINC": "net_income", "LNLSGR": "loans_gross",
        "NCLNLS": "noncurrent_loans", "LNATRES": "allowance",
        "ROAQ": "roa_q", "ROEQ": "roe_q", "NIMYQ": "nim_q",
    })

    # Coverage ratio is not served by the API: allowance / noncurrent loans.
    # Guard the division: a bank with zero noncurrent loans has infinite
    # coverage; leave it empty rather than inventing a number.
    panel["coverage"] = (panel["allowance"] / panel["noncurrent_loans"].where(panel["noncurrent_loans"] > 0)) * 100

    panel = panel.merge(banks[["CERT", "NAME"]], on="CERT")

    # Peer medians per quarter for every KPI (the dashboard's grey reference line)
    for col in KPI_COLS:
        panel[f"{col}_peer_median"] = panel.groupby("quarter")[col].transform("median")

    # --- validation anchors ---
    latest_q = panel["quarter"].max()
    latest = panel[panel["quarter"] == latest_q]
    top_by_assets = latest.sort_values("assets", ascending=False).iloc[0]["NAME"]
    assert "JPMorgan" in top_by_assets, f"A1 FAILED: #1 by assets is {top_by_assets}"

    both = panel.dropna(subset=["noncurrent_loans", "loans_gross", "npl_ratio"])
    recomputed = both["noncurrent_loans"] / both["loans_gross"] * 100
    max_diff = (recomputed - both["npl_ratio"]).abs().max()
    assert max_diff < 0.01, f"A2 FAILED: NPL recompute differs by {max_diff:.4f} pp"

    npl_2019 = panel.loc[panel["quarter"] == "2019Q4", "npl_ratio"].median()
    npl_2020 = panel.loc[panel["quarter"] == "2020Q4", "npl_ratio"].median()
    assert npl_2020 > npl_2019, f"A3 FAILED: NPL median 2020Q4 {npl_2020:.2f} <= 2019Q4 {npl_2019:.2f}"

    keep = (["CERT", "NAME", "quarter", "date", "assets", "deposits", "equity", "net_income",
             "loans_gross", "noncurrent_loans", "allowance", "loan_to_deposit",
             "allowance_to_loans", "roa_q", "roe_q", "nim_q"]
            + KPI_COLS + [f"{c}_peer_median" for c in KPI_COLS])
    panel = panel[keep].sort_values(["CERT", "date"])

    OUT.mkdir(parents=True, exist_ok=True)
    panel.to_csv(OUT / "panel.csv", index=False)

    print(f"panel: {len(panel):,} rows, {panel['CERT'].nunique()} banks, "
          f"{panel['quarter'].nunique()} quarters ({panel['quarter'].min()} to {latest_q})")
    print(f"A1 ok: #1 by assets = {top_by_assets}")
    print(f"A2 ok: NPL recompute max diff = {max_diff:.6f} pp")
    print(f"A3 ok: peer median NPL 2019Q4 {npl_2019:.3f} -> 2020Q4 {npl_2020:.3f}")
    missing = panel[KPI_COLS].isna().sum()
    print("missing KPI cells:\n", missing.to_string())


if __name__ == "__main__":
    main()
