"""Build output/dashboard.html - a single self-contained interactive page.

Reads data/processed/panel.csv (from transform.py). Embeds the data as JSON
and the full plotly.js bundle inline: no server, no CDN, works from file://
and inside an iframe on the portfolio site.

Design note: all colors live in CSS variables in :root and the JS PALETTE
object, so the step-4 Claude Design transcription only touches those two
blocks. Current palette is a neutral placeholder.
"""

import base64
import json
from datetime import date
from pathlib import Path

import pandas as pd
from plotly.offline import get_plotlyjs

ROOT = Path(__file__).resolve().parent.parent
PANEL = ROOT / "data" / "processed" / "panel.csv"
OUT = ROOT / "output" / "dashboard.html"
FONT = ROOT / "assets" / "fonts" / "IBMPlexSans-latin-var.woff2"


def font_css() -> str:
    """Embed IBM Plex Sans (variable, latin) as the single allowed webfont.

    The self-contained rule allows ONE embedded webfont; if the file is
    missing the page silently falls back to the Segoe UI system stack.
    """
    if not FONT.exists():
        return ""
    b64 = base64.b64encode(FONT.read_bytes()).decode()
    return ("@font-face{font-family:'IBM Plex Sans';font-style:normal;"
            "font-weight:100 700;font-display:swap;"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}")

SUFFIXES = [", National Association", " National Association", ", SSB",
            " and Trust Company", " & Trust Company"]


def short_name(name: str) -> str:
    for s in SUFFIXES:
        name = name.replace(s, "")
    if name.startswith("The "):
        name = name[4:]
    return name


def nan_to_none(v):
    return None if pd.isna(v) else round(float(v), 4)


def main() -> None:
    df = pd.read_csv(PANEL)
    df["assets_b"] = df["assets"] / 1e6  # $ thousands -> $ billions
    df["year"] = df["quarter"].str[:4].astype(int)
    df["short"] = df["NAME"].map(short_name)

    latest_q = df["quarter"].max()
    latest = df[df["quarter"] == latest_q].sort_values("assets", ascending=False)

    banks = [
        {"c": int(r.CERT), "name": r.NAME, "short": r.short, "assets_b": round(r.assets_b, 1)}
        for r in latest.itertuples()
    ]

    rows = [
        {
            "c": int(r.CERT), "q": r.quarter, "t": str(r.date)[:10], "y": int(r.year),
            "roa": nan_to_none(r.roa), "roe": nan_to_none(r.roe), "nim": nan_to_none(r.nim),
            "eff": nan_to_none(r.efficiency), "npl": nan_to_none(r.npl_ratio),
            "cov": nan_to_none(r.coverage), "ab": nan_to_none(r.assets_b),
        }
        for r in df.itertuples()
    ]

    med_cols = {"roa": "roa_peer_median", "roe": "roe_peer_median", "nim": "nim_peer_median",
                "eff": "efficiency_peer_median", "npl": "npl_ratio_peer_median",
                "cov": "coverage_peer_median"}
    medians = {}
    for q, grp in df.groupby("quarter"):
        first = grp.iloc[0]
        medians[q] = {k: nan_to_none(first[col]) for k, col in med_cols.items()}
        medians[q]["t"] = str(first["date"])[:10]

    # Heatmap matrix: mean NPL per bank-year, banks ordered biggest first
    order = [b["short"] for b in banks]
    heat_pivot = (df.pivot_table(index="short", columns="year", values="npl_ratio", aggfunc="mean")
                    .reindex(order))
    heat = {
        "years": [int(y) for y in heat_pivot.columns],
        "banks": order,
        "z": [[nan_to_none(v) for v in row] for row in heat_pivot.values],
    }

    payload = {
        "banks": banks,
        "rows": rows,
        "medians": medians,
        "heat": heat,
        "latest": latest_q,
        "years": sorted(df["year"].unique().tolist()),
        "generated": date.today().isoformat(),
    }

    html = TEMPLATE.replace("__PLOTLYJS__", get_plotlyjs())
    html = html.replace("__FONTCSS__", font_css())
    html = html.replace("__PAYLOAD__", json.dumps(payload, separators=(",", ":")))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size/1e6:.1f} MB), data through {latest_q}")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>US Bank Health Scorecard</title>
<style>
__FONTCSS__
:root{
  /* Verdigris Ledger - Claude Design 2026-07-22, validated at step 4.
     Deviations from the design export (all validator-driven):
     accent #12756B -> #008068 (OKLCH chroma floor), tertiary #8A968F ->
     #66746D (AA 4.5:1), badge gradient starts at #0E5F58 not #12756B (AA),
     heat ramp trimmed to its 5 darkest steps (light-end 2:1 floor). */
  --canvas:#E9ECE6; --panel:#FBFCFA; --rail:#F3F5F1; --line:#DDE3DB;
  --ink:#1F2E29; --muted:#5C6B64; --muted2:#66746D;
  --accent:#008068; --accent-deep:#0C4038; --violet:#7A5FC7;
  --good:#008068; --bad:#B0492F;
  --band-top:#263B34; --band-bot:#1F312B;
  --on-dark:#F4F6F2; --on-dark-sub:#A7B8B0; --accent-soft:#BFE3DB;
  --badge-top:#0E5F58; --badge-bot:#0C4038;
  --ctrl-border:#C9D3C9;
  --shadow:0 1px 2px rgba(23,38,33,.05),0 6px 18px rgba(23,38,33,.07);
  --shadow-card:0 1px 2px rgba(23,38,33,.06);
  --shadow-band:0 1px 2px rgba(23,38,33,.20),0 6px 18px rgba(23,38,33,.18);
  --shadow-badge:0 1px 2px rgba(23,38,33,.10),0 6px 16px rgba(14,95,88,.25);
}
*{box-sizing:border-box;margin:0}
body{background:var(--canvas);color:var(--ink);
  font-family:"IBM Plex Sans","Segoe UI",Aptos,system-ui,sans-serif;padding:16px}
.wrap{max-width:1500px;margin:0 auto}
header{background:linear-gradient(180deg,var(--band-top) 0%,var(--band-bot) 100%);
  border-radius:14px;box-shadow:var(--shadow-band);
  padding:12px 24px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.mark{width:28px;height:28px;flex:0 0 28px;border-radius:8px;background:var(--accent);
  color:var(--on-dark);font-size:14px;font-weight:700;
  display:flex;align-items:center;justify-content:center}
header h1{font-size:20px;font-weight:700;letter-spacing:-0.01em;color:var(--on-dark)}
header .src{color:var(--on-dark-sub);font-size:12px;margin-top:2px}
.titles{flex:1;min-width:260px}
.chip{background:rgba(18,117,107,.35);border:1px solid rgba(122,196,183,.45);
  border-radius:999px;padding:6px 12px;font-size:12px;font-weight:600;
  color:var(--accent-soft);white-space:nowrap;display:flex;align-items:center;gap:8px}
.chip .dot{width:7px;height:7px;border-radius:50%;background:#7AC4B7;flex:0 0 7px}
.kpis{display:grid;grid-template-columns:repeat(5,1fr) 1.15fr;gap:14px;margin:16px 0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;
  box-shadow:var(--shadow-card);padding:14px 16px}
.card .lbl{font-size:11px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;
  color:var(--muted)}
.card .val{font-size:26px;font-weight:700;margin-top:4px;font-variant-numeric:tabular-nums}
.card .sub{font-size:11px;color:var(--muted2);margin-top:2px}
.card .delta{font-size:11.5px;font-weight:600;margin-top:2px}
.delta .up{color:var(--good)} .delta .down{color:var(--bad)}
.delta .vs{color:var(--muted2);font-weight:500;font-size:11px}
.badge{background:linear-gradient(180deg,var(--badge-top) 0%,var(--badge-bot) 100%);
  border:none;box-shadow:var(--shadow-badge)}
.badge .lbl{color:var(--accent-soft)}
.badge .val{color:var(--on-dark)}
.badge .sub{color:var(--accent-soft)}
.main{display:grid;grid-template-columns:190px 1fr;gap:16px}
.rail{background:var(--rail);border:1px solid var(--line);border-radius:14px;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.8),0 1px 2px rgba(23,38,33,.05);
  padding:16px 14px;align-self:start;display:flex;flex-direction:column;gap:16px}
.rail label{font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;
  color:var(--muted);display:block;margin-bottom:4px}
.rail select{width:100%;padding:8px 10px;border:1px solid var(--ctrl-border);
  border-radius:8px;box-shadow:0 1px 2px rgba(23,38,33,.05);
  background:var(--panel);color:var(--ink);font-size:12.5px;font-family:inherit}
.rail .hint{font-size:11px;color:var(--muted);line-height:1.5}
.charts{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;
  box-shadow:var(--shadow);padding:14px 18px}
.panel h3{font-size:14px;font-weight:600;margin:0 0 2px}
.panel .note{font-size:11px;color:var(--muted2);margin-bottom:4px}
.plot{width:100%;height:320px}
footer{margin-top:16px;font-size:11.5px;color:var(--muted);text-align:right}
@media (max-width:1000px){.kpis{grid-template-columns:repeat(3,1fr)}
  .main{grid-template-columns:1fr}.charts{grid-template-columns:1fr}}
</style>
<script>__PLOTLYJS__</script>
</head>
<body>
<div class="wrap">
<header>
  <div class="mark">&#9670;</div>
  <div class="titles">
    <h1>US Bank Health Scorecard</h1>
    <div class="src">FDIC BankFind Suite API - quarterly call report data,
      top 20 US banks by total assets (insured charters, not holding companies)</div>
  </div>
  <div class="chip"><span class="dot"></span><span id="chip"></span></div>
</header>

<div class="kpis" id="kpis"></div>

<div class="main">
  <div class="rail">
    <div>
      <label for="selBank">Bank</label>
      <select id="selBank"></select>
    </div>
    <div>
      <label for="selMetric">Trend metric</label>
      <select id="selMetric"></select>
    </div>
    <div>
      <label>Years</label>
      <select id="selFrom" style="margin-bottom:6px"></select>
      <select id="selTo"></select>
    </div>
    <div class="hint">Tip: click a bar in the ranking chart to select that bank.</div>
  </div>

  <div class="charts">
    <div class="panel"><h3>Top 20 by total assets</h3>
      <div class="note" id="noteRank"></div><div class="plot" id="plotRank"></div></div>
    <div class="panel"><h3 id="titleTrend">Trend vs peer median</h3>
      <div class="note" id="noteTrend"></div><div class="plot" id="plotTrend"></div></div>
    <div class="panel"><h3>Who runs lean and earns</h3>
      <div class="note" id="noteScatter"></div><div class="plot" id="plotScatter"></div></div>
    <div class="panel"><h3>Credit quality map</h3>
      <div class="note">Noncurrent loans / gross loans, % - yearly average</div>
      <div class="plot" id="plotHeat"></div></div>
  </div>
</div>

<footer>Built with Python (pandas + Plotly) from FDIC public domain data.
  Pipeline: github.com/Johnsinvi - us-bank-health-python-dashboard</footer>
</div>

<script>
const P = __PAYLOAD__;

const PALETTE = { /* Verdigris Ledger - validated 2026-07-22 (CVD + AA) */
  bank:"#008068", median:"#7A5FC7", ghost:"#D4DBD2", dot:"#A9BDB6",
  hi:"#008068", deep:"#0C4038",
  peer:"rgba(122,95,199,0.55)", peerLine:"rgba(90,68,155,0.6)",
  grid:"#E4E9E2", ink:"#1F2E29", muted:"#5C6B64",
  heat:[[0,"#83B7A6"],[0.25,"#549A87"],[0.5,"#2E7D6C"],[0.75,"#175E53"],[1,"#0C4038"]]
};

const METRICS = {
  roa:{label:"ROA", full:"Return on assets", dec:2, better:1},
  roe:{label:"ROE", full:"Return on equity", dec:1, better:1},
  nim:{label:"NIM", full:"Net interest margin", dec:2, better:1},
  eff:{label:"Efficiency", full:"Efficiency ratio", dec:1, better:-1},
  npl:{label:"NPL", full:"Noncurrent loans / loans", dec:2, better:-1},
  cov:{label:"Coverage", full:"Allowance / noncurrent loans", dec:0, better:1}
};
const CARD_KEYS = ["roa","roe","nim","eff","npl"];

const byCert = {};
P.rows.forEach(r => { (byCert[r.c] = byCert[r.c] || []).push(r); });
Object.values(byCert).forEach(a => a.sort((x,y) => x.t < y.t ? -1 : 1));
const bankName = {}; P.banks.forEach(b => bankName[b.c] = b.short);

const state = { bank:"ALL", metric:"roa",
  from:P.years[0], to:P.years[P.years.length-1] };

function fmt(v, dec){ return v==null ? "n/a" :
  v.toLocaleString("en-US",{minimumFractionDigits:dec,maximumFractionDigits:dec}); }

/* ---------- controls ---------- */
const selBank = document.getElementById("selBank");
selBank.innerHTML = '<option value="ALL">All banks (peer median)</option>' +
  P.banks.map(b => `<option value="${b.c}">${b.short}</option>`).join("");
const selMetric = document.getElementById("selMetric");
selMetric.innerHTML = Object.entries(METRICS)
  .map(([k,m]) => `<option value="${k}">${m.label} - ${m.full}</option>`).join("");
const selFrom = document.getElementById("selFrom"), selTo = document.getElementById("selTo");
selFrom.innerHTML = P.years.map(y => `<option>${y}</option>`).join("");
selTo.innerHTML = P.years.map(y => `<option>${y}</option>`).join("");
selTo.value = state.to;
selBank.onchange = () => { state.bank = selBank.value; renderAll(); };
selMetric.onchange = () => { state.metric = selMetric.value; renderTrend(); };
selFrom.onchange = () => { state.from = +selFrom.value; clampYears(); };
selTo.onchange = () => { state.to = +selTo.value; clampYears(); };
function clampYears(){
  if (state.from > state.to){ [state.from, state.to] = [state.to, state.from];
    selFrom.value = state.from; selTo.value = state.to; }
  renderTrend(); renderHeat();
}

document.getElementById("chip").textContent =
  "Data through " + P.latest + " - built " + P.generated;

const CFG = {displayModeBar:false, responsive:true};
const AXIS = {gridcolor:PALETTE.grid, zeroline:false, linecolor:PALETTE.grid,
  tickfont:{size:11, color:PALETTE.muted}};
function baseLayout(extra){
  return Object.assign({paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"rgba(0,0,0,0)",
    font:{family:"IBM Plex Sans, Segoe UI, Aptos, sans-serif", color:PALETTE.ink},
    margin:{l:8,r:8,t:8,b:8}, showlegend:false}, extra);
}

/* ---------- KPI cards ---------- */
function renderCards(){
  const el = document.getElementById("kpis");
  const isAll = state.bank === "ALL";
  const med = P.medians[P.latest];
  const row = isAll ? null :
    byCert[state.bank].filter(r => r.q === P.latest).pop() || null;
  let html = "";
  CARD_KEYS.forEach(k => {
    const m = METRICS[k];
    const v = isAll ? med[k] : (row ? row[k] : null);
    let deltaHtml = "";
    if (!isAll && v != null && med[k] != null){
      const d = v - med[k];
      const good = d * m.better >= 0;
      deltaHtml = `<div class="delta"><span class="${good ? "up" : "down"}">` +
        `${d >= 0 ? "+" : ""}${fmt(d, m.dec)} pp</span> <span class="vs">vs median</span></div>`;
    }
    html += `<div class="card"><div class="lbl">${m.label}</div>` +
      `<div class="val">${fmt(v, m.dec)}%</div>` +
      (deltaHtml || `<div class="sub">${isAll ? "peer median" : m.full}</div>`) + `</div>`;
  });
  const top = P.banks[0];
  html += `<div class="card badge"><div class="lbl">Largest bank</div>` +
    `<div class="val" style="font-size:17px">${top.short}</div>` +
    `<div class="sub">$${fmt(top.assets_b, 0)} B assets - ${P.latest}</div></div>`;
  el.innerHTML = html;
}

/* ---------- ranking bar ---------- */
function renderRank(){
  document.getElementById("noteRank").textContent =
    "$ billions, " + P.latest + " - insured charter level";
  const banks = [...P.banks].reverse();
  const colors = banks.map(b =>
    String(b.c) === state.bank ? PALETTE.hi : PALETTE.dot);
  Plotly.newPlot("plotRank", [{
    type:"bar", orientation:"h",
    y:banks.map(b => b.short), x:banks.map(b => b.assets_b),
    marker:{color:colors},
    customdata:banks.map(b => b.c),
    hovertemplate:"%{y}: $%{x:,.0f} B<extra></extra>"
  }], baseLayout({
    xaxis:Object.assign({}, AXIS, {tickformat:",.0f"}),
    yaxis:Object.assign({}, AXIS, {tickfont:{size:10, color:PALETTE.muted}}),
    margin:{l:170,r:8,t:8,b:24}
  }), CFG);
  document.getElementById("plotRank").on("plotly_click", ev => {
    const cert = ev.points[0].customdata;
    state.bank = String(cert); selBank.value = state.bank; renderAll();
  });
}

/* ---------- trend ---------- */
function inRange(r){ return r.y >= state.from && r.y <= state.to; }
function renderTrend(){
  const k = state.metric, m = METRICS[k];
  document.getElementById("titleTrend").textContent = m.full + " vs peer median";
  document.getElementById("noteTrend").textContent =
    "%, quarterly, " + state.from + "-" + state.to +
    (k === "cov" ? " - blank quarters = zero noncurrent loans" : "");
  const traces = [];
  P.banks.forEach(b => {
    if (String(b.c) === state.bank) return;
    const rs = byCert[b.c].filter(inRange);
    traces.push({type:"scatter", mode:"lines", x:rs.map(r => r.t), y:rs.map(r => r[k]),
      line:{color:PALETTE.ghost, width:1}, hoverinfo:"skip"});
  });
  const meds = Object.values(P.medians)
    .filter(md => { const y = +md.t.slice(0,4); return y >= state.from && y <= state.to; })
    .sort((a,b) => a.t < b.t ? -1 : 1);
  traces.push({type:"scatter", mode:"lines", x:meds.map(md => md.t), y:meds.map(md => md[k]),
    line:{color:PALETTE.median, width:2, dash:"dash"}, name:"Peer median",
    hovertemplate:"median %{y:.2f}%<extra>%{x}</extra>"});
  if (state.bank !== "ALL"){
    const rs = byCert[state.bank].filter(inRange);
    traces.push({type:"scatter", mode:"lines", x:rs.map(r => r.t), y:rs.map(r => r[k]),
      line:{color:PALETTE.bank, width:2.5}, name:bankName[state.bank],
      hovertemplate:"%{y:.2f}%<extra>" + bankName[state.bank] + " %{x}</extra>"});
  }
  Plotly.newPlot("plotTrend", traces, baseLayout({
    xaxis:Object.assign({}, AXIS, {type:"date"}),
    yaxis:Object.assign({}, AXIS, {ticksuffix:"%"}),
    margin:{l:48,r:8,t:8,b:24}
  }), CFG);
}

/* ---------- scatter ---------- */
function renderScatter(){
  document.getElementById("noteScatter").textContent =
    "Efficiency ratio vs ROE, bubble = assets, " + P.latest +
    " - lean banks sit left, profitable banks sit high";
  const pts = P.banks.map(b => {
    const r = byCert[b.c].filter(x => x.q === P.latest).pop() || {};
    return {b, eff:r.eff, roe:r.roe, ab:r.ab};
  }).filter(p => p.eff != null && p.roe != null);
  const maxAb = Math.max(...pts.map(p => p.ab));
  Plotly.newPlot("plotScatter", [{
    type:"scatter", mode:"markers+text",
    x:pts.map(p => p.eff), y:pts.map(p => p.roe),
    text:pts.map(p => p.b.short), textposition:"top center",
    textfont:{size:9, color:PALETTE.muted},
    marker:{
      size:pts.map(p => p.ab), sizemode:"area",
      sizeref:2 * maxAb / (38 * 38), sizemin:4,
      color:pts.map(p => String(p.b.c) === state.bank ? PALETTE.hi : PALETTE.peer),
      line:{color:pts.map(p => String(p.b.c) === state.bank ? PALETTE.deep : PALETTE.peerLine),
        width:pts.map(p => String(p.b.c) === state.bank ? 2 : 1)}},
    hovertemplate:"%{text}<br>efficiency %{x:.1f}% - ROE %{y:.1f}%<extra></extra>"
  }], baseLayout({
    xaxis:Object.assign({}, AXIS, {ticksuffix:"%", title:{text:"efficiency ratio (lower = leaner)", font:{size:11, color:PALETTE.muted}}}),
    yaxis:Object.assign({}, AXIS, {ticksuffix:"%", title:{text:"ROE", font:{size:11, color:PALETTE.muted}}}),
    margin:{l:48,r:8,t:8,b:40}
  }), CFG);
}

/* ---------- heatmap ---------- */
function renderHeat(){
  const idx = P.heat.years
    .map((y,i) => ({y,i})).filter(o => o.y >= state.from && o.y <= state.to);
  const years = idx.map(o => o.y);
  const banks = [...P.heat.banks].reverse();
  const z = [...P.heat.z].reverse().map(row => idx.map(o => row[o.i]));
  Plotly.newPlot("plotHeat", [{
    type:"heatmap", x:years.map(String), y:banks, z:z,
    colorscale:PALETTE.heat, xgap:2, ygap:2,
    colorbar:{thickness:10, tickfont:{size:10, color:PALETTE.muted}, ticksuffix:"%"},
    hovertemplate:"%{y} - %{x}: %{z:.2f}%<extra></extra>"
  }], baseLayout({
    xaxis:Object.assign({}, AXIS, {side:"bottom"}),
    yaxis:Object.assign({}, AXIS, {tickfont:{size:10, color:PALETTE.muted}}),
    margin:{l:170,r:8,t:8,b:24}
  }), CFG);
}

function renderAll(){ renderCards(); renderRank(); renderTrend(); renderScatter(); renderHeat(); }
renderAll();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
