"""Fetch FDIC BankFind data: top 20 US banks by assets + their quarterly financials.

Caches every raw API response to data/raw/ so the rest of the pipeline
builds offline. Rerun anytime to refresh (new quarter = new data).

API: https://api.fdic.gov/banks (BankFind Suite, public domain, no key).
Note: the old base banks.data.fdic.gov/api now 301-redirects here.
"""

import json
import sys
import time
from pathlib import Path

import requests

BASE = "https://api.fdic.gov/banks"
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

# Financial fields (verified against the live API 2026-07-22):
#   REPDTE   report date yyyymmdd
#   ASSET    total assets ($ thousands)          DEP      total deposits
#   EQ       total equity capital                NETINC   net income
#   LNLSGR   gross loans and leases              LNLSNET  net loans and leases
#   NCLNLS   noncurrent loans and leases ($)     LNATRES  loan loss allowance ($)
#   ROA/ROAQ return on assets, YTD / quarterly   ROE/ROEQ return on equity
#   NIMY/NIMYQ net interest margin               EEFFR    efficiency ratio (YTD only)
#   NCLNLSR  noncurrent loans / gross loans      LNATRESR allowance / gross loans
#   LNLSDEPR net loans / deposits
# Not offered by the API: coverage ratio (compute LNATRES/NCLNLS), EEFFRQ, NCVR.
FIN_FIELDS = (
    "REPDTE,ASSET,DEP,EQ,NETINC,LNLSGR,LNLSNET,NCLNLS,LNATRES,"
    "ROA,ROAQ,ROE,ROEQ,NIMY,NIMYQ,EEFFR,NCLNLSR,LNATRESR,LNLSDEPR"
)

INST_FIELDS = "NAME,CERT,ASSET,CITY,STALP"


def get(endpoint: str, params: dict) -> dict:
    r = requests.get(f"{BASE}/{endpoint}", params=params, timeout=60)
    r.raise_for_status()
    return r.json()


def save(name: str, payload: dict) -> None:
    path = RAW / name
    path.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    print(f"  saved {path.name} ({path.stat().st_size:,} bytes)")


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)

    print("1/2 institutions: top 20 active banks by total assets")
    inst = get("institutions", {
        "filters": "ACTIVE:1",
        "sort_by": "ASSET",
        "sort_order": "DESC",
        "limit": 20,
        "fields": INST_FIELDS,
    })
    save("institutions_top20.json", inst)
    banks = [row["data"] for row in inst["data"]]
    for b in banks:
        print(f"  CERT {b['CERT']:>6}  {b['NAME']}")

    print("2/2 financials: all quarters per bank (filter to 2015+ happens in transform)")
    for b in banks:
        cert = b["CERT"]
        fin = get("financials", {
            "filters": f"CERT:{cert}",
            "fields": FIN_FIELDS,
            "sort_by": "REPDTE",
            "sort_order": "ASC",
            "limit": 400,
        })
        save(f"financials_{cert}.json", fin)
        time.sleep(0.4)  # be polite to a free public API

    print("done")


if __name__ == "__main__":
    sys.exit(main())
