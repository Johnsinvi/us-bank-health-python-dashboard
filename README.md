# US Bank Health Scorecard

Quarterly health scorecard for the top 20 US banks by total assets, built as one
reproducible Python pipeline on public FDIC data. A single run produces two outputs:

- **`output/dashboard.html`** - interactive dashboard (Plotly). One self-contained
  file: no server, no CDN, works from `file://` and inside an iframe.
- **`output/scorecard.xlsx`** - the styled quarterly sheet a risk team would email
  around (openpyxl): peer-median tinting, NPL heat ramp, print-ready.

The point of the double output: Python **automating** Excel, not replacing it.
The same tidy panel feeds both.

## Pipeline

```
FDIC BankFind Suite API  (api.fdic.gov/banks, no key required)
        |
  src/fetch.py       pulls /institutions (top 20 by assets) + /financials per bank
        |            caches every raw JSON response to data/raw/
  src/transform.py   pandas ETL -> data/processed/panel.csv
        |            (20 banks x 45 quarters, 2015Q1-2026Q1: 6 KPIs,
        |             context columns, per-quarter peer medians)
        +-- src/dashboard.py  ->  output/dashboard.html
        +-- src/scorecard.py  ->  output/scorecard.xlsx
```

The raw cache means the repo builds **offline** after one fetch. The refresh story
is one command per quarter: rerun `fetch.py` and the new quarter flows through
both outputs.

## Quick start

```
py -m pip install pandas requests plotly openpyxl
py src/fetch.py
py src/transform.py
py src/dashboard.py
py src/scorecard.py
```

Python 3.14, pandas 3.x. Outputs land in `output/`.

## The KPI set

The six ratios bank scorecards are actually built on:

| KPI | Definition | What it tells |
|---|---|---|
| ROA | Net income / avg total assets | Overall profitability of the balance sheet |
| ROE | Net income / avg equity | Return to shareholders |
| NIM | Net interest income / avg earning assets | The core lending spread |
| Efficiency ratio | Noninterest expense / revenue | Cost to produce $1 of revenue (lower is better) |
| NPL ratio | Noncurrent loans / total loans | Credit quality |
| Coverage ratio | Loan loss allowance / noncurrent loans | Reserve cushion against bad loans |

Context columns: total assets, deposits, loan-to-deposit ratio.

## What the data shows

- **The rate cycle, in NIM.** The peer median net interest margin fell from 2.94%
  (2019Q4) to 2.18% (2021Q4) in the zero-rate era, then recovered to ~3.0% by
  2023Q4 as the Fed hiked. 2026Q1: 3.06%.
- **The 2020 credit shock.** Median NPL rose 0.82% -> 0.96% during 2020 while
  median ROE fell 11.7% -> 6.6%. The credit-quality heatmap visibly darkens in
  the 2020 column.
- **Business models show up as outliers.** Charles Schwab Bank runs an 18%
  efficiency ratio (brokerage-fed deposits, minimal branch cost) against a peer
  median of 55%. Capital One's card-heavy book keeps it in the darkest NPL cells,
  peaking at 1.95% in 2024Q4.

## Validation

Rule: **trust the FDIC's precomputed ratios** (they handle averaging and edge
cases), but prove the plumbing. Three anchors run in the pipeline:

1. JPMorgan Chase ranks #1 by total assets ($4.0T) - the panel is ordered right.
2. NPL recomputed from raw components (noncurrent loans / gross loans) matches
   the FDIC's `NCLNLSR` field to 0.000000 pp - the field mapping is right.
3. The peer median NPL rises 2019Q4 -> 2020Q4 - the known credit shock is
   visible, so the time series is aligned right.

## Data notes and caveats

- Entities are **FDIC-insured bank charters, not holding companies** (Goldman
  Sachs Bank USA, not the group). Charter-level and consolidated figures differ.
- The top 20 is **fixed as of the latest quarter**; history follows the surviving
  charter through mergers (Truist's CERT carries pre-2019 BB&T history).
- Coverage ratio is undefined (n/a) for 15 bank-quarters where noncurrent loans
  were zero (notably State Street 2019Q4-2022Q4). The division is guarded, not
  imputed.
- Ratio convention: primary columns are **YTD-annualized** (the FDIC Quarterly
  Banking Profile standard); quarterly variants are kept as extra columns.
- The documented API base `banks.data.fdic.gov/api` redirects; the pipeline calls
  `api.fdic.gov/banks` directly.

## Design

The visual direction is **Verdigris Ledger** (teal x violet on warm sage-gray,
IBM Plex Sans), designed in Claude Design and validated before transcription:
the series pair passes colorblind-simulation separation checks, all text passes
WCAG AA contrast, and the heatmap ramp is a single-hue lightness ramp readable
without color vision. Where a validator check failed the original design values,
the shipped colors deviate minimally - the deviations are documented in the
`:root` block of `src/dashboard.py`. The dashboard embeds one 45 KB variable
webfont to stay a single file; the Excel scorecard uses the system font stack.

## Data license

FDIC BankFind Suite data is a work of the US government - public domain.
