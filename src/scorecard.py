"""Build output/scorecard.xlsx - the styled one-sheet quarterly scorecard.

Latest quarter, 20 banks x KPI columns: the sheet a risk team would email
around. Same pipeline, second output (the Excel byproduct next to
dashboard.html).

Styling is Verdigris Ledger (design/, validated at step 4), adapted for
Excel: Segoe UI instead of the embedded webfont, tint fills for the
better/worse-than-median marks, and the 5-step heat ramp on the NPL column
(ink text on the 2 light steps, near-white on the 3 dark ones).
"""

from datetime import date
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from dashboard import short_name

ROOT = Path(__file__).resolve().parent.parent
PANEL = ROOT / "data" / "processed" / "panel.csv"
OUT = ROOT / "output" / "scorecard.xlsx"

# Verdigris Ledger roles (see design/ export and dashboard.py :root)
BAND_TOP = "263B34"
BAND_BOT = "1F312B"
INK = "1F2E29"
MUTED = "5C6B64"
ON_DARK = "F4F6F2"
ON_DARK_SUB = "A7B8B0"
RAIL = "F3F5F1"
LINE = "DDE3DB"
ACCENT = "008068"
GOOD_FILL, GOOD_TEXT = "E3F0EA", "0C4038"
BAD_FILL, BAD_TEXT = "F7E7E1", "7C3018"
RAMP = ["83B7A6", "549A87", "2E7D6C", "175E53", "0C4038"]  # NPL light -> dark
RAMP_TEXT = [INK, INK, ON_DARK, ON_DARK, ON_DARK]

# column key, header, panel field, format, width, better (+1 higher / -1 lower / 0 context)
COLS = [
    ("rank", "#", None, "0", 5, 0),
    ("bank", "Bank", None, None, 34, 0),
    ("assets", "Assets $B", "assets_b", "#,##0", 11, 0),
    ("roa", "ROA", "roa", '0.00"%"', 9, 1),
    ("roe", "ROE", "roe", '0.0"%"', 9, 1),
    ("nim", "NIM", "nim", '0.00"%"', 9, 1),
    ("eff", "Efficiency", "efficiency", '0.0"%"', 11, -1),
    ("npl", "NPL", "npl_ratio", '0.00"%"', 9, -1),
    ("cov", "Coverage", "coverage", '#,##0"%"', 11, 1),
    ("dep", "Deposits $B", "deposits_b", "#,##0", 12, 0),
    ("ltd", "Loans/dep.", "loan_to_deposit", '0.0"%"', 11, 0),
]
MEDIAN_COL = {"roa": "roa_peer_median", "roe": "roe_peer_median",
              "nim": "nim_peer_median", "eff": "efficiency_peer_median",
              "npl": "npl_ratio_peer_median", "cov": "coverage_peer_median"}

thin = Side(style="thin", color=LINE)
band_side = Side(style="medium", color=BAND_TOP)


def fill(hex6: str) -> PatternFill:
    return PatternFill("solid", start_color=hex6, end_color=hex6)


def main() -> None:
    df = pd.read_csv(PANEL)
    latest_q = df["quarter"].max()
    d = df[df["quarter"] == latest_q].sort_values("assets", ascending=False).copy()
    d["assets_b"] = d["assets"] / 1e6
    d["deposits_b"] = d["deposits"] / 1e6
    d["bank"] = d["NAME"].map(short_name)

    med = d.iloc[0]  # peer-median columns repeat per quarter
    npl_vals = d["npl_ratio"].dropna()
    npl_lo, npl_span = npl_vals.min(), max(npl_vals.max() - npl_vals.min(), 1e-9)

    wb = Workbook()
    ws = wb.active
    ws.title = f"Scorecard {latest_q}"
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = ACCENT
    n = len(COLS)

    # Title band (rows 1-2)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n)
    c = ws.cell(row=1, column=1, value="US Bank Health Scorecard")
    c.font = Font(name="Segoe UI", size=15, bold=True, color=ON_DARK)
    c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=n)
    c = ws.cell(row=2, column=1,
                value=f"FDIC BankFind Suite - quarterly call report data - "
                      f"top 20 US banks by total assets - {latest_q}")
    c.font = Font(name="Segoe UI", size=9.5, color=ON_DARK_SUB)
    c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for col in range(1, n + 1):
        ws.cell(row=1, column=col).fill = fill(BAND_TOP)
        ws.cell(row=2, column=col).fill = fill(BAND_BOT)
    ws.row_dimensions[1].height = 26
    ws.row_dimensions[2].height = 16
    ws.row_dimensions[3].height = 6

    # Header row (row 4)
    hdr = 4
    for i, (_, title, *_rest) in enumerate(COLS, start=1):
        c = ws.cell(row=hdr, column=i, value=title)
        c.font = Font(name="Segoe UI", size=9.5, bold=True, color=INK)
        c.fill = fill(RAIL)
        c.alignment = Alignment(horizontal="left" if i == 2 else "right",
                                vertical="center")
        c.border = Border(bottom=band_side, top=thin)
    ws.row_dimensions[hdr].height = 20
    for i, (_k, _t, _f, _fmt, width, _b) in enumerate(COLS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width

    # Bank rows
    for rank, row in enumerate(d.itertuples(), start=1):
        r = hdr + rank
        ws.row_dimensions[r].height = 17
        for i, (key, _t, field, fmt, _w, better) in enumerate(COLS, start=1):
            if key == "rank":
                c = ws.cell(row=r, column=i, value=rank)
                c.font = Font(name="Segoe UI", size=9, color=MUTED)
                c.alignment = Alignment(horizontal="center", vertical="center")
            elif key == "bank":
                c = ws.cell(row=r, column=i, value=row.bank)
                c.font = Font(name="Segoe UI", size=10, color=INK)
                c.alignment = Alignment(horizontal="left", vertical="center")
            else:
                v = getattr(row, field)
                if pd.isna(v):
                    c = ws.cell(row=r, column=i, value="n/a")
                    c.font = Font(name="Segoe UI", size=9, italic=True, color=MUTED)
                    c.alignment = Alignment(horizontal="right", vertical="center")
                else:
                    c = ws.cell(row=r, column=i, value=round(float(v), 2))
                    c.number_format = fmt
                    c.alignment = Alignment(horizontal="right", vertical="center")
                    if key == "npl":
                        step = min(4, int((v - npl_lo) / npl_span * 5))
                        c.fill = fill(RAMP[step])
                        c.font = Font(name="Segoe UI", size=10, color=RAMP_TEXT[step])
                    elif better and not pd.isna(med[MEDIAN_COL[key]]):
                        good = (v - med[MEDIAN_COL[key]]) * better >= 0
                        c.fill = fill(GOOD_FILL if good else BAD_FILL)
                        c.font = Font(name="Segoe UI", size=10,
                                      color=GOOD_TEXT if good else BAD_TEXT)
                    else:
                        c.font = Font(name="Segoe UI", size=10, color=INK)
            c.border = Border(bottom=thin)

    # Peer median row
    r = hdr + len(d) + 1
    ws.row_dimensions[r].height = 19
    med_vals = {"assets": d["assets_b"].median(), "dep": d["deposits_b"].median(),
                "ltd": d["loan_to_deposit"].median()}
    for i, (key, _t, _f, fmt, _w, _b) in enumerate(COLS, start=1):
        c = ws.cell(row=r, column=i)
        if key == "bank":
            c.value = "Peer median (top 20)"
            c.alignment = Alignment(horizontal="left", vertical="center")
        elif key in MEDIAN_COL or key in med_vals:
            v = med_vals.get(key, med.get(MEDIAN_COL.get(key)))
            c.value = round(float(v), 2)
            c.number_format = fmt
            c.alignment = Alignment(horizontal="right", vertical="center")
        c.font = Font(name="Segoe UI", size=10, bold=True, color=INK)
        c.fill = fill("E9ECE6")
        c.border = Border(top=band_side, bottom=thin)

    # Footnotes
    notes = [
        "Fill key: teal = better than peer median, rust = worse. "
        "NPL column shaded light to dark by level (lower is better).",
        "ROA, ROE, NIM, efficiency are FDIC YTD-annualized conventions. "
        "Coverage = loan loss allowance / noncurrent loans.",
        f"Source: FDIC BankFind Suite API (public domain). Generated "
        f"{date.today().isoformat()} by scorecard.py - us-bank-health-python-dashboard.",
    ]
    for j, txt in enumerate(notes):
        rr = r + 2 + j
        ws.merge_cells(start_row=rr, start_column=2, end_row=rr, end_column=n)
        c = ws.cell(row=rr, column=2, value=txt)
        c.font = Font(name="Segoe UI", size=8.5, color=MUTED)
        c.alignment = Alignment(horizontal="left", vertical="center")

    ws.freeze_panes = "C5"
    ws.print_options.horizontalCentered = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"wrote {OUT} ({OUT.stat().st_size/1024:.0f} KB), quarter {latest_q}")


if __name__ == "__main__":
    main()
