"""Standalone Zero-CDN 5-Tab Institutional Cockpit + Prop Trader Seat Simulator."""

from __future__ import annotations

import json
from pathlib import Path


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>NODEX — Nodal Power Trading Desk, C++20 SCED &amp; Prop Seat Simulator</title>
<style>
  :root {
    --bg: #080c14;
    --panel: #0f1623;
    --panel-alt: #131c2e;
    --border: #1e293b;
    --text: #e2e8f0;
    --muted: #8492a6;
    --cyan: #22d3ee;
    --emerald: #10b981;
    --amber: #f59e0b;
    --rose: #f43f5e;
    --violet: #a78bfa;
    --blue: #3b82f6;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
    line-height: 1.45;
    -webkit-font-smoothing: antialiased;
  }
  .mono {
    font-family: ui-monospace, "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
    font-variant-numeric: tabular-nums;
  }
  header {
    background: linear-gradient(180deg, #0d1422 0%, #080c14 100%);
    border-bottom: 1px solid var(--border);
    padding: 15px 24px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
  }
  .brand { display: flex; align-items: center; gap: 13px; }
  .logo {
    width: 36px; height: 36px; border-radius: 8px;
    background: linear-gradient(135deg, #0ea5e9, #10b981);
    display: grid; place-items: center;
    font-weight: 800; font-size: 16px; color: #041019;
  }
  h1 { font-size: 17px; font-weight: 700; letter-spacing: 0.3px; }
  .subtitle { font-size: 11.5px; color: var(--muted); }
  .tabs { display: flex; gap: 7px; flex-wrap: wrap; }
  .tab-btn {
    background: var(--panel);
    color: var(--muted);
    border: 1px solid var(--border);
    padding: 7px 12px;
    border-radius: 7px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.15s ease;
  }
  .tab-btn:hover { color: var(--text); border-color: #334155; }
  .tab-btn.active {
    background: rgba(34, 211, 238, 0.13);
    color: var(--cyan);
    border-color: rgba(34, 211, 238, 0.48);
  }
  main { max-width: 1500px; margin: 0 auto; padding: 16px 24px 40px; }
  .kpi-strip {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 11px;
    margin-bottom: 16px;
  }
  .kpi-card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 11px 13px;
  }
  .kpi-label { font-size: 10.5px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.6px; }
  .kpi-val { font-size: 20px; font-weight: 700; margin-top: 3px; }
  .kpi-sub { font-size: 11px; color: var(--muted); margin-top: 2px; }
  .tab-pane { display: none; }
  .tab-pane.active { display: block; }
  .grid-2 { display: grid; grid-template-columns: 1.5fr 1fr; gap: 15px; }
  .grid-even { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }
  @media (max-width: 1080px) { .grid-2, .grid-even { grid-template-columns: 1fr; } }
  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 15px;
    margin-bottom: 15px;
  }
  .card-title {
    font-size: 12.5px;
    font-weight: 700;
    letter-spacing: 0.4px;
    text-transform: uppercase;
    color: #cbd5e1;
    margin-bottom: 10px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
  }
  .controls {
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    align-items: center;
    padding: 10px 12px;
    background: var(--panel-alt);
    border: 1px solid var(--border);
    border-radius: 8px;
    margin-bottom: 12px;
  }
  .ctrl-group { display: flex; flex-direction: column; gap: 3px; min-width: 155px; }
  .ctrl-group label { font-size: 11px; color: var(--muted); display: flex; justify-content: space-between; gap: 8px; }
  input[type=range] { accent-color: var(--cyan); cursor: pointer; }
  select {
    background: #0b111d; color: var(--text); border: 1px solid #2b3a55;
    padding: 6px 10px; border-radius: 6px; font-size: 12px;
  }
  .btn {
    background: #172236;
    color: var(--text);
    border: 1px solid #2b3a55;
    padding: 6px 10px;
    border-radius: 6px;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
  }
  .btn:hover { border-color: var(--cyan); color: var(--cyan); }
  .btn.active { background: rgba(34, 211, 238, 0.16); border-color: var(--cyan); color: var(--cyan); }
  .btn-primary {
    background: linear-gradient(135deg, #0891b2, #059669);
    border: none; color: #031118; font-weight: 800; padding: 9px 16px; font-size: 12px;
  }
  .btn-primary:hover { filter: brightness(1.1); color: #031118; }
  canvas { display: block; width: 100%; border-radius: 8px; background: #060a11; border: 1px solid #162032; }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th, td { padding: 6.5px 8px; border-bottom: 1px solid #182234; text-align: right; }
  th:first-child, td:first-child { text-align: left; }
  th { color: var(--muted); font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.4px; font-weight: 600; }
  tr:hover td { background: rgba(255, 255, 255, 0.02); }
  .pos { color: var(--emerald); }
  .neg { color: var(--rose); }
  .warn { color: var(--amber); }
  .cy { color: var(--cyan); }
  .badge {
    display: inline-block; padding: 2px 7px; border-radius: 4px;
    font-size: 10px; font-weight: 700; letter-spacing: 0.4px;
  }
  .badge-cyan { background: rgba(34,211,238,0.14); color: var(--cyan); }
  .badge-rose { background: rgba(244,63,94,0.16); color: var(--rose); }
  .badge-emerald { background: rgba(16,185,129,0.15); color: var(--emerald); }
  .scroll-table { max-height: 310px; overflow-y: auto; }
  .legend-row { display: flex; flex-wrap: wrap; gap: 14px; font-size: 11px; color: var(--muted); margin-top: 8px; }
  .dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 5px; }
  svg { width: 100%; height: auto; display: block; }
  .tooltip-box { font-size: 11px; color: var(--muted); margin-top: 6px; min-height: 18px; }
  .brief-box {
    background: #0b111d; border-left: 3px solid var(--cyan); padding: 10px 13px;
    border-radius: 0 7px 7px 0; font-size: 12.5px; color: #cbd5e1; margin-bottom: 12px;
  }
  .score-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 12px; }
  .score-box { background: var(--panel-alt); border: 1px solid var(--border); border-radius: 8px; padding: 10px; }
</style>
</head>
<body>
<header>
  <div class="brand">
    <div class="logo">NX</div>
    <div>
      <h1>NODEX <span style="font-weight:400;color:var(--muted)">// Nodal Power Desk, C++20 SCED &amp; Prop Trader Simulator</span></h1>
      <div class="subtitle">Zero-Alloc Lazy-Cut Dual Simplex &bull; Woodbury N-1 LODF &bull; Power Greeks &bull; RTC+B BESS Tolling</div>
    </div>
  </div>
  <div class="tabs">
    <button class="tab-btn active" data-tab="tab-grid">1. Live Grid &amp; N-1</button>
    <button class="tab-btn" data-tab="tab-bess">2. BESS Tolling &amp; Bellman</button>
    <button class="tab-btn" data-tab="tab-ftr">3. FTR Tails &amp; Greeks</button>
    <button class="tab-btn" data-tab="tab-tearsheet">4. 120d OOS &amp; NYISO</button>
    <button class="tab-btn" data-tab="tab-trader">5. Prop Trader Seat</button>
  </div>
</header>

<main>
  <div class="kpi-strip" id="kpi-strip"></div>

  <!-- TAB 1: LIVE GRID & N-1 SIMULATOR -->
  <section id="tab-grid" class="tab-pane active">
    <div class="controls">
      <div class="ctrl-group">
        <label><span>System Load Mult</span><span class="mono cy" id="lbl-load">1.05x</span></label>
        <input id="sl-load" type="range" min="0.55" max="1.50" step="0.01" value="1.05" />
      </div>
      <div class="ctrl-group">
        <label><span>West Wind CF</span><span class="mono cy" id="lbl-wind">45%</span></label>
        <input id="sl-wind" type="range" min="0.05" max="1.00" step="0.01" value="0.45" />
      </div>
      <div class="ctrl-group">
        <label><span>Henry Hub Gas Mult</span><span class="mono cy" id="lbl-gas">1.00x</span></label>
        <input id="sl-gas" type="range" min="0.60" max="2.40" step="0.02" value="1.00" />
      </div>
      <div style="display:flex;gap:7px;flex-wrap:wrap;margin-left:auto">
        <button class="btn" id="pre-neg">West Wind Neg-LMP</button>
        <button class="btn" id="pre-heat">Houston AI Peak</button>
        <button class="btn" id="pre-n1">N-1 North&rarr;Houston Trip</button>
        <button class="btn" id="pre-reset">Clear N-1 Outage</button>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-title">
          <span>24-Bus / 38-Line DC-OPF Topology &mdash; Click Any Non-Bridge Line to Trip N-1</span>
          <span class="mono" id="solve-badge" style="font-size:11px;color:var(--cyan)"></span>
        </div>
        <canvas id="grid-canvas" height="500"></canvas>
        <div class="legend-row">
          <span><span class="dot" style="background:#22d3ee"></span>LMP &lt; $0 (Curtailment)</span>
          <span><span class="dot" style="background:#10b981"></span>$0&ndash;$45 (Normal)</span>
          <span><span class="dot" style="background:#f59e0b"></span>$45&ndash;$150 (Congested)</span>
          <span><span class="dot" style="background:#f43f5e"></span>&gt; $150 (Peaker / Scarcity)</span>
          <span style="margin-left:auto" class="mono" id="outage-status">Active Contingency: N-0 Base Case</span>
        </div>
      </div>

      <div>
        <div class="card">
          <div class="card-title">
            <span>Binding Thermal Constraints (Shadow Prices)</span>
            <span class="badge badge-cyan mono" id="cuts-badge">0 cuts</span>
          </div>
          <div class="scroll-table" style="max-height:175px">
            <table>
              <thead><tr><th>Line</th><th>Flow (MW)</th><th>Limit</th><th>Loading</th><th>Shadow &mu;</th></tr></thead>
              <tbody id="binding-tbody"></tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-title">
            <span>Nodal LMPs &amp; Congestion Decomposition</span>
            <span class="mono" id="sys-lambda" style="font-size:11px;color:var(--muted)"></span>
          </div>
          <div class="scroll-table" style="max-height:275px">
            <table>
              <thead><tr><th>Bus</th><th>Zone</th><th>Energy &lambda;</th><th>Cong</th><th>LMP ($/MWh)</th></tr></thead>
              <tbody id="lmp-tbody"></tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- TAB 2: BESS BELLMAN & TOLLING STRUCTURER -->
  <section id="tab-bess" class="tab-pane">
    <div class="grid-even">
      <div class="card">
        <div class="card-title">
          <span>Bellman Shadow Value Surface &part;V/&part;SoC ($/MWh)</span>
          <div style="display:flex;gap:6px" id="regime-btns">
            <button class="btn active" data-reg="0">Curtailment</button>
            <button class="btn" data-reg="1">Normal</button>
            <button class="btn" data-reg="2">Congested</button>
            <button class="btn" data-reg="3">Scarcity</button>
          </div>
        </div>
        <canvas id="bellman-heatmap" height="320"></canvas>
        <div class="tooltip-box mono" id="hm-tooltip">Hover cells to inspect marginal battery shadow value dV/dE ($/MWh) across Hour &times; SoC.</div>
      </div>

      <div class="card">
        <div class="card-title">
          <span>Net Merchant Tolling Alpha &amp; Duration Curve (100MW BESS)</span>
          <span class="badge badge-emerald mono" id="oracle-cap-badge"></span>
        </div>
        <div id="bess-bench-svg"></div>
        <div style="margin-top:8px" id="bess-bench-table"></div>
        <div style="margin-top:12px" id="bess-duration-table"></div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        <span>OOS High-Volatility Scarcity Week Replay (Bus 15 Houston AI2)</span>
        <span class="mono" id="week-replay-meta" style="font-size:11px;color:var(--muted)"></span>
      </div>
      <div id="week-replay-svg"></div>
    </div>
  </section>

  <!-- TAB 3: FTR N-1 TAIL MATRIX & POWER GREEKS -->
  <section id="tab-ftr" class="tab-pane">
    <div class="grid-2">
      <div class="card">
        <div class="card-title">
          <span>FTR Path Valuation: C++20 N-1 MC vs Market Auction vs Naive DA Mean</span>
          <span class="badge badge-cyan mono" id="ftr-mc-badge"></span>
        </div>
        <div class="scroll-table" style="max-height:330px">
          <table>
            <thead>
              <tr>
                <th>Path</th><th>Auction</th><th>C++ N-1 Fair</th><th>Naive DA</th>
                <th>Realized OOS</th><th>Skew</th><th>99% Short CVaR</th><th>CVaR LP MW</th>
              </tr>
            </thead>
            <tbody id="ftr-path-tbody"></tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-title">
          <span>N-1 Contingency Payoff Tail Skewness</span>
          <div style="display:flex;gap:6px">
            <button class="btn active" id="hist-p0">W_PAN&rarr;H_AI2</button>
            <button class="btn" id="hist-p1">N_DAL&rarr;H_AI2</button>
          </div>
        </div>
        <div id="ftr-hist-svg"></div>
        <div style="margin-top:10px" id="ftr-monthly-table"></div>
      </div>
    </div>

    <div class="grid-even">
      <div class="card">
        <div class="card-title">
          <span>Desk Power Greeks &amp; Dynamic Henry Hub Gas Cross-Hedge</span>
          <span class="badge badge-emerald mono" id="gas-hedge-badge"></span>
        </div>
        <div id="greeks-table"></div>
      </div>
      <div class="card">
        <div class="card-title"><span>Single-Line N-1 Tie Contingency Jump Matrix (Stressed Peak)</span></div>
        <div class="scroll-table" style="max-height:240px" id="n1-jump-table"></div>
      </div>
    </div>
  </section>

  <!-- TAB 4: 120D OOS TEARSHEET & NYISO EMPIRICAL -->
  <section id="tab-tearsheet" class="tab-pane">
    <div class="grid-even">
      <div class="card">
        <div class="card-title">
          <span>120-Day Walk-Forward Cumulative Net Trading PnL ($)</span>
          <span class="badge badge-emerald mono" id="comb-sharpe-badge"></span>
        </div>
        <div id="cum-pnl-svg"></div>
      </div>

      <div class="card">
        <div class="card-title">
          <span>Endogenous SCED Virtual Capacity &amp; Alpha Decay Curve</span>
          <span class="badge badge-cyan mono" id="ferc-badge"></span>
        </div>
        <div id="cap-curve-svg"></div>
        <div class="tooltip-box">Virtual INC/DEC bids re-clear the Day-Ahead SCED LP simultaneously; oversized MW flips net edge negative.</div>
      </div>
    </div>

    <div class="grid-even">
      <div class="card">
        <div class="card-title"><span>Walk-Forward Desk Tearsheet (Net of BESS Tolling Lease)</span></div>
        <div id="tearsheet-table"></div>
        <div style="margin-top:12px" id="sleeve-corr-table"></div>
      </div>

      <div class="card">
        <div class="card-title"><span id="nyiso-card-title">C++20 Speedup &amp; NYISO Empirical Backtest</span></div>
        <div id="bench-and-nyiso"></div>
        <div style="margin-top:12px" id="nyiso-zones-table"></div>
      </div>
    </div>
  </section>

  <!-- TAB 5: INTERACTIVE PROP TRADER SEAT -->
  <section id="tab-trader" class="tab-pane">
    <div class="card">
      <div class="card-title">
        <span>Prop Power Trader Seat Simulator &mdash; Pre-Market Risk Allocation &amp; Live Clearing</span>
        <div style="display:flex;gap:8px;align-items:center">
          <select id="tr-scenario"></select>
          <button class="btn btn-primary" id="tr-run">Clear DA &amp; RT Auctions</button>
        </div>
      </div>
      <div class="brief-box" id="tr-brief"></div>

      <div class="controls">
        <div class="ctrl-group" style="min-width:205px">
          <label><span>FTR N_TEM&rarr;H_AI1 (MW)</span><span class="mono cy" id="tr-lbl-ftr">+25 MW</span></label>
          <input id="tr-ftr" type="range" min="-40" max="40" step="5" value="25" />
        </div>
        <div class="ctrl-group" style="min-width:235px">
          <label><span>H_AI2 Virtual (+INC / -DEC MW)</span><span class="mono cy" id="tr-lbl-virt">-15 MW (DEC)</span></label>
          <input id="tr-virt" type="range" min="-35" max="35" step="5" value="-15" />
        </div>
        <div class="ctrl-group" style="min-width:205px">
          <label><span>HH Gas Cross-Hedge ($/MMBtu beta)</span><span class="mono cy" id="tr-lbl-gas">50% Hedge</span></label>
          <input id="tr-gas" type="range" min="0" max="100" step="10" value="50" />
        </div>
        <div class="ctrl-group" style="min-width:190px">
          <label><span>BESS 100MW Bidding Posture</span></label>
          <select id="tr-bess">
            <option value="rtcb">RTC+B Bellman Shadow Curve</option>
            <option value="det">Deterministic DA Energy Only</option>
            <option value="hold">Scarcity Hold (Max Reserve)</option>
          </select>
        </div>
      </div>

      <div class="tooltip-box mono" id="tr-impact-preview" style="margin-bottom:12px"></div>
      <div class="score-grid" id="tr-scoreboard"></div>
      <div id="tr-breakdown"></div>
    </div>
  </section>
</main>

<script id="nodex-data" type="application/json">__PAYLOAD_JSON__</script>
<script>
(() => {
  const DATA = JSON.parse(document.getElementById("nodex-data").textContent);

  document.querySelectorAll(".tab-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
      document.querySelectorAll(".tab-pane").forEach(p => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(btn.dataset.tab).classList.add("active");
      if (btn.dataset.tab === "tab-grid") drawGrid();
      if (btn.dataset.tab === "tab-bess") renderBellmanHeatmap();
    });
  });

  const fmt$ = v => (v < 0 ? "-$" : "$") + Math.abs(v).toLocaleString("en-US", { maximumFractionDigits: 0 });
  const fmtDec = (v, d = 2) => (v < 0 ? "-$" : "$") + Math.abs(v).toFixed(d);

  const mc = DATA.metrics.combined;
  const mf = DATA.metrics.ftr_structural;
  const mn = DATA.metrics.ftr_naive;
  const md = DATA.metrics.dart_virtuals;
  const mbn = DATA.metrics.bess_bellman_net;
  const mbg = DATA.metrics.bess_bellman_gross;
  const bmk = DATA.benchmarks;
  const gr = DATA.greeks;

  const kpis = [
    { label: "Combined Desk (Net of Toll)", val: fmt$(mc.total_pnl), sub: `Sharpe ${mc.sharpe} | Calmar ${mc.calmar} | Win ${mc.win_rate_pct}%`, cls: "pos" },
    { label: "FTR N-1 Structural Book", val: fmt$(mf.total_pnl), sub: `Sharpe ${mf.sharpe} vs Naive ${fmt$(mn.total_pnl)} (${mn.sharpe})`, cls: "cy" },
    { label: "Endogenous DART Virtuals", val: fmt$(md.total_pnl), sub: `+$${DATA.dart.avg_edge_per_mwh.toFixed(2)}/MWh net | ${DATA.dart.total_mwh_traded.toLocaleString()} MWh`, cls: "pos" },
    { label: "BESS Net Tolling Alpha", val: fmt$(mbn.total_pnl), sub: `Sharpe ${mbn.sharpe} @ $${DATA.bess.toll_kw_month.toFixed(2)}/kW-mo (${DATA.bess.oracle_capture_pct.toFixed(1)}% Gross Oracle)`, cls: "pos" },
    { label: "Power Greeks & Cross-Hedge", val: `-${gr.vol_reduction_pct.toFixed(1)}% Vol`, sub: `Load Gamma +${fmt$(gr.load_gamma_100mw2)} | Gas \u0394 ${fmt$(gr.gas_delta_per_mmbtu)}/MMBtu`, cls: "cy" },
    { label: "C++20 SCED & N-1 MC", val: `${(bmk.sced_n1_congested_ns / 1000).toFixed(1)} \u00b5s`, sub: `${bmk.speedup_vs_highs.toFixed(0)}x vs HiGHS | 100k MC ${bmk.ftr_mc_100k_ms.toFixed(0)} ms`, cls: "cy" },
  ];
  document.getElementById("kpi-strip").innerHTML = kpis.map(k => `
    <div class="kpi-card">
      <div class="kpi-label">${k.label}</div>
      <div class="kpi-val mono ${k.cls}">${k.val}</div>
      <div class="kpi-sub">${k.sub}</div>
    </div>`).join("");

  // ===================== IN-BROWSER EXACT DC-OPF SOLVER =====================
  const G = DATA.grid;
  function computeEffPtdf(outageLine) {
    const N = G.n_buses, L = G.n_lines;
    const eff = Array.from({ length: L }, () => new Float64Array(N));
    if (outageLine < 0 || outageLine >= L || G.is_bridge[outageLine]) {
      for (let l = 0; l < L; l++) for (let i = 0; i < N; i++) eff[l][i] = G.ptdf[l][i];
      return eff;
    }
    for (let l = 0; l < L; l++) {
      if (l === outageLine) continue;
      const lodf = G.lodf[l][outageLine];
      for (let i = 0; i < N; i++) eff[l][i] = G.ptdf[l][i] + lodf * G.ptdf[outageLine][i];
    }
    return eff;
  }

  function solveLiveSced(outageLine, loadMult, windPct, gasMult, virtBus = -1, virtSignedMw = 0) {
    const tStart = performance.now();
    const N = G.n_buses, L = G.n_lines, NG = G.n_gens;
    const effPtdf = computeEffPtdf(outageLine);
    const demand = G.base_demand.map(d => d * loadMult);
    if (virtBus >= 0 && virtSignedMw < 0) demand[virtBus] += -virtSignedMw; // DEC adds demand

    const orig = [], busOf = [], uAll = [], cAct = [];
    for (let g = 0; g < NG; g++) {
      let cap = G.gen_cap[g];
      let cost = G.gen_cost[g];
      if (G.gen_type[g] === 1) cap *= windPct;
      else if (G.gen_type[g] === 2) cap *= 0.72;
      else if (G.gen_type[g] === 3) cost *= gasMult;
      if (cap > 1e-9) {
        orig.push(g); busOf.push(G.gen_bus[g]); uAll.push(cap); cAct.push(cost);
      }
    }
    if (virtBus >= 0 && virtSignedMw > 0) {
      orig.push(NG); busOf.push(virtBus); uAll.push(virtSignedMw); cAct.push(-80.0); // INC adds supply
    }
    for (let i = 0; i < N; i++) {
      if (demand[i] > 1e-9) {
        orig.push(NG + 1 + i); busOf.push(i); uAll.push(demand[i]); cAct.push(5000.0 + 1e-6 * i);
      }
    }
    const totalDemand = demand.reduce((a, b) => a + b, 0);
    const K = uAll.length;
    const order = Array.from({ length: K }, (_, i) => i).sort((a, b) => cAct[a] - cAct[b] || a - b);
    const flipped = new Array(K + 128).fill(false);
    let rem = totalDemand, mStar = order[K - 1], mRhs = 0;
    for (const a of order) {
      if (rem <= uAll[a] + 1e-10) { mStar = a; mRhs = Math.max(0, Math.min(rem, uAll[a])); break; }
      flipped[a] = true; rem -= uAll[a];
    }

    const x = new Float64Array(K);
    for (let a = 0; a < K; a++) x[a] = (a === mStar) ? mRhs : (flipped[a] ? uAll[a] : 0);

    const calcFlows = () => {
      const inj = Float64Array.from(demand, d => -d);
      for (let a = 0; a < K; a++) inj[busOf[a]] += x[a];
      const fl = new Float64Array(L);
      let maxV = 0, maxL = -1, maxSgn = 1;
      for (let l = 0; l < L; l++) {
        if (l === outageLine) continue;
        let f = 0;
        const row = effPtdf[l];
        for (let i = 0; i < N; i++) f += row[i] * inj[i];
        fl[l] = f;
        const vp = f - G.fmax[l], vn = -f - G.fmax[l];
        if (vp > maxV) { maxV = vp; maxL = l; maxSgn = 1; }
        if (vn > maxV) { maxV = vn; maxL = l; maxSgn = -1; }
      }
      return { fl, maxV, maxL, maxSgn };
    };

    let state = calcFlows();
    const cuts = [];
    if (state.maxV > 1e-7) {
      const ptdfD = effPtdf.map(r => r.reduce((acc, v, i) => acc + v * demand[i], 0));
      const PM = effPtdf.map(r => Array.from({ length: K }, (_, a) => r[busOf[a]]));
      const T = [new Array(K + 96).fill(0)];
      const rhs = [mRhs];
      const basis = [mStar];
      const cbar = new Array(K + 96).fill(0);
      let tot = K;
      for (let a = 0; a < K; a++) {
        if (a === mStar) T[0][a] = 1;
        else {
          T[0][a] = flipped[a] ? -1 : 1;
          const raw = cAct[a] - cAct[mStar];
          cbar[a] = flipped[a] ? -raw : raw;
          if (cbar[a] < 0 && cbar[a] > -1e-12) cbar[a] = 0;
        }
      }
      while (state.maxV > 1e-7 && cuts.length < 64) {
        const lAdd = state.maxL, sgn = state.maxSgn;
        const row = new Array(K + 96).fill(0);
        let rVal = G.fmax[lAdd] + sgn * ptdfD[lAdd];
        for (let a = 0; a < K; a++) {
          const ax = sgn * PM[lAdd][a];
          if (flipped[a]) { rVal -= ax * uAll[a]; row[a] = -ax; }
          else row[a] = ax;
        }
        for (let r = 0; r < basis.length; r++) {
          const bv = basis[r], cff = row[bv];
          if (Math.abs(cff) > 1e-14) {
            for (let j = 0; j < tot; j++) row[j] -= cff * T[r][j];
            rVal -= cff * rhs[r];
          }
        }
        const sIdx = tot++;
        uAll[sIdx] = Infinity; row[sIdx] = 1; cbar[sIdx] = 0;
        T.push(row); rhs.push(rVal); basis.push(sIdx);
        cuts.push({ l: lAdd, sgn, sIdx });

        for (let it = 0; it < 400; it++) {
          for (let r = 0; r < basis.length; r++) {
            const bv = basis[r];
            if (bv < K && rhs[r] > uAll[bv] + 1e-9) {
              flipped[bv] = !flipped[bv];
              rhs[r] = uAll[bv] - rhs[r];
              for (let j = 0; j < tot; j++) T[r][j] = -T[r][j];
              T[r][bv] = 1;
            }
          }
          let minR = -1, minVal = -1e-9;
          for (let r = 0; r < basis.length; r++) if (rhs[r] < minVal) { minVal = rhs[r]; minR = r; }
          if (minR === -1) break;
          let bestJ = -1, bestRatio = Infinity;
          for (let j = 0; j < tot; j++) {
            if (T[minR][j] < -1e-9 && !basis.includes(j)) {
              const ratio = Math.max(0, cbar[j]) / (-T[minR][j]);
              if (ratio < bestRatio - 1e-12 || (Math.abs(ratio - bestRatio) <= 1e-12 && (bestJ === -1 || j < bestJ))) {
                bestRatio = ratio; bestJ = j;
              }
            }
          }
          if (bestJ === -1) break;
          const invP = 1 / T[minR][bestJ];
          for (let j = 0; j < tot; j++) T[minR][j] *= invP;
          T[minR][bestJ] = 1; rhs[minR] *= invP;
          for (let r = 0; r < basis.length; r++) {
            if (r === minR) continue;
            const f = T[r][bestJ];
            if (Math.abs(f) > 1e-15) {
              for (let j = 0; j < tot; j++) T[r][j] -= f * T[minR][j];
              T[r][bestJ] = 0; rhs[r] -= f * rhs[minR];
            }
          }
          const fc = cbar[bestJ];
          if (Math.abs(fc) > 1e-15) {
            for (let j = 0; j < tot; j++) cbar[j] -= fc * T[minR][j];
            cbar[bestJ] = 0;
          }
          basis[minR] = bestJ;
        }
        const y = new Float64Array(K);
        for (let r = 0; r < basis.length; r++) if (basis[r] < K) y[basis[r]] = rhs[r];
        for (let a = 0; a < K; a++) x[a] = flipped[a] ? uAll[a] - y[a] : y[a];
        state = calcFlows();
      }
      const bgen = basis.find(bv => bv < K);
      let lam = cAct[bgen];
      const lineMu = new Float64Array(L);
      for (const ct of cuts) {
        const mu = Math.max(0, cbar[ct.sIdx]);
        lineMu[ct.l] += ct.sgn * mu;
        lam += mu * ct.sgn * PM[ct.l][bgen];
      }
      const lmp = new Float64Array(N);
      for (let i = 0; i < N; i++) {
        let cong = 0;
        for (const ct of cuts) cong += Math.max(0, cbar[ct.sIdx]) * ct.sgn * effPtdf[ct.l][i];
        lmp[i] = lam - cong;
      }
      return { lmp, lam, flows: state.fl, lineMu, cuts: cuts.length, ms: performance.now() - tStart };
    }
    const lam = cAct[mStar];
    return { lmp: new Float64Array(N).fill(lam), lam, flows: state.fl, lineMu: new Float64Array(L), cuts: 0, ms: performance.now() - tStart };
  }

  // ===================== TAB 1 RENDERING =====================
  let activeOutage = -1, liveRes = null, flowPhase = 0;
  const slLoad = document.getElementById("sl-load");
  const slWind = document.getElementById("sl-wind");
  const slGas = document.getElementById("sl-gas");
  const canvas = document.getElementById("grid-canvas");
  const ctx = canvas.getContext("2d");

  function updateGridSim() {
    const lm = parseFloat(slLoad.value), wm = parseFloat(slWind.value), gm = parseFloat(slGas.value);
    document.getElementById("lbl-load").textContent = `${lm.toFixed(2)}x`;
    document.getElementById("lbl-wind").textContent = `${Math.round(wm * 100)}%`;
    document.getElementById("lbl-gas").textContent = `${gm.toFixed(2)}x`;
    liveRes = solveLiveSced(activeOutage, lm, wm, gm);
    document.getElementById("solve-badge").textContent = `JS Dual Simplex: ${liveRes.ms.toFixed(2)} ms`;
    document.getElementById("cuts-badge").textContent = `${liveRes.cuts} lazy cuts`;
    document.getElementById("sys-lambda").textContent = `System Energy \u03bb = $${liveRes.lam.toFixed(2)}/MWh`;
    document.getElementById("outage-status").innerHTML = activeOutage >= 0
      ? `<span class="neg">ACTIVE N-1 TRIP: Line ${activeOutage} (${G.line_names[activeOutage]})</span>`
      : "Active Contingency: N-0 Base Case";

    const bindRows = [];
    for (let l = 0; l < G.n_lines; l++) {
      const fl = liveRes.flows[l], lim = G.fmax[l], pct = Math.abs(fl) / lim * 100, mu = liveRes.lineMu[l];
      if (pct >= 72 || Math.abs(mu) > 1e-4 || l === activeOutage) bindRows.push({ l, fl, lim, pct, mu });
    }
    bindRows.sort((a, b) => Math.abs(b.mu) - Math.abs(a.mu) || b.pct - a.pct);
    document.getElementById("binding-tbody").innerHTML = bindRows.length
      ? bindRows.map(r => {
          const isOut = r.l === activeOutage;
          const cls = isOut || Math.abs(r.mu) > 1e-3 ? "neg" : "warn";
          return `<tr><td class="mono">${G.line_names[r.l]}</td><td class="mono">${isOut ? "OUT" : r.fl.toFixed(1)}</td>
            <td class="mono">${r.lim.toFixed(0)}</td><td class="mono ${cls}">${isOut ? "TRIPPED" : r.pct.toFixed(1) + "%"}</td>
            <td class="mono ${Math.abs(r.mu) > 1e-3 ? "neg" : ""}">${isOut ? "--" : fmtDec(r.mu, 2)}</td></tr>`;
        }).join("")
      : `<tr><td colspan="5" style="text-align:center;color:var(--muted)">No lines above 72% thermal limit</td></tr>`;

    const zones = ["West", "North", "Houston", "South"];
    document.getElementById("lmp-tbody").innerHTML = Array.from({ length: G.n_buses }, (_, i) => {
      const lmp = liveRes.lmp[i], cong = lmp - liveRes.lam;
      const cls = lmp < 0 ? "cy" : (lmp > 140 ? "neg" : (lmp > 50 ? "warn" : "pos"));
      return `<tr><td class="mono">${i}: ${G.bus_names[i]}</td><td>${zones[G.bus_zones[i]]}</td>
        <td class="mono">$${liveRes.lam.toFixed(2)}</td>
        <td class="mono ${cong > 1 ? "neg" : (cong < -1 ? "cy" : "")}">${cong >= 0 ? "+" : ""}${cong.toFixed(2)}</td>
        <td class="mono ${cls}" style="font-weight:700">${fmtDec(lmp, 2)}</td></tr>`;
    }).join("");
    drawGrid();
  }

  function lmpColor(v) { return v < 0 ? "#22d3ee" : (v <= 45 ? "#10b981" : (v <= 140 ? "#f59e0b" : "#f43f5e")); }
  function drawGrid() {
    if (!liveRes) return;
    const dpr = window.devicePixelRatio || 1, rect = canvas.getBoundingClientRect();
    if (rect.width < 10) return;
    canvas.width = rect.width * dpr; canvas.height = 500 * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const W = rect.width, H = 500;
    ctx.clearRect(0, 0, W, H);
    [
      { x: 0.04, y: 0.07, w: 0.31, h: 0.50, lbl: "WEST WIND / SOLAR" },
      { x: 0.39, y: 0.06, w: 0.34, h: 0.39, lbl: "NORTH / DFW HUB" },
      { x: 0.74, y: 0.38, w: 0.24, h: 0.47, lbl: "HOUSTON AI POCKET" },
      { x: 0.26, y: 0.56, w: 0.44, h: 0.37, lbl: "SOUTH COAST" },
    ].forEach(z => {
      ctx.fillStyle = "rgba(30,41,59,0.22)"; ctx.strokeStyle = "rgba(51,65,85,0.45)"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.roundRect(z.x * W, z.y * H, z.w * W, z.h * H, 10); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#64748b"; ctx.font = "700 10px ui-monospace, monospace";
      ctx.fillText(z.lbl, z.x * W + 10, z.y * H + 16);
    });
    for (let l = 0; l < G.n_lines; l++) {
      const x1 = G.bus_xy[G.from_bus[l]][0] * W, y1 = G.bus_xy[G.from_bus[l]][1] * H;
      const x2 = G.bus_xy[G.to_bus[l]][0] * W, y2 = G.bus_xy[G.to_bus[l]][1] * H;
      const fl = liveRes.flows[l], pct = Math.abs(fl) / G.fmax[l], mu = Math.abs(liveRes.lineMu[l]);
      ctx.save();
      if (l === activeOutage) {
        ctx.strokeStyle = "#f43f5e"; ctx.lineWidth = 2.4; ctx.setLineDash([6, 6]);
        ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
        ctx.setLineDash([]); ctx.fillStyle = "#f43f5e"; ctx.font = "700 11px ui-monospace, monospace";
        ctx.fillText("X OUT", (x1 + x2) / 2 - 18, (y1 + y2) / 2 - 4);
      } else {
        ctx.strokeStyle = mu > 1e-3 ? "#f43f5e" : (pct > 0.78 ? "#f59e0b" : "#334155");
        ctx.lineWidth = mu > 1e-3 ? 3.2 : (pct > 0.78 ? 2.4 : 1.5);
        ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
        if (Math.abs(fl) > 8) {
          const frac = ((flowPhase * (0.4 + 0.9 * pct) * (fl >= 0 ? 1 : -1)) % 1 + 1) % 1;
          ctx.fillStyle = mu > 1e-3 ? "#fda4af" : "#38bdf8";
          ctx.beginPath(); ctx.arc(x1 + (x2 - x1) * frac, y1 + (y2 - y1) * frac, 2.7, 0, Math.PI * 2); ctx.fill();
        }
      }
      ctx.restore();
    }
    for (let i = 0; i < G.n_buses; i++) {
      const cx = G.bus_xy[i][0] * W, cy = G.bus_xy[i][1] * H, lmp = liveRes.lmp[i], col = lmpColor(lmp);
      ctx.fillStyle = "#080c14"; ctx.beginPath(); ctx.arc(cx, cy, 12, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = col; ctx.lineWidth = 2.6; ctx.beginPath(); ctx.arc(cx, cy, 11, 0, Math.PI * 2); ctx.stroke();
      ctx.fillStyle = col; ctx.font = "700 9.5px ui-monospace, monospace"; ctx.textAlign = "center";
      ctx.fillText(String(i), cx, cy + 3);
      ctx.fillStyle = "#e2e8f0"; ctx.font = "600 10px ui-monospace, monospace";
      ctx.fillText(`${G.bus_names[i].split("_").slice(-1)[0]} $${Math.round(lmp)}`, cx, cy + 23);
    }
    ctx.textAlign = "left";
  }

  canvas.addEventListener("click", evt => {
    const rect = canvas.getBoundingClientRect(), mx = evt.clientX - rect.left, my = evt.clientY - rect.top;
    const W = rect.width, H = 500;
    let bestL = -1, bestDist = 14;
    for (let l = 0; l < G.n_lines; l++) {
      if (G.is_bridge[l]) continue;
      const x1 = G.bus_xy[G.from_bus[l]][0] * W, y1 = G.bus_xy[G.from_bus[l]][1] * H;
      const x2 = G.bus_xy[G.to_bus[l]][0] * W, y2 = G.bus_xy[G.to_bus[l]][1] * H;
      const dx = x2 - x1, dy = y2 - y1, t = Math.max(0, Math.min(1, ((mx - x1) * dx + (my - y1) * dy) / (dx * dx + dy * dy)));
      const d = Math.hypot(mx - (x1 + t * dx), my - (y1 + t * dy));
      if (d < bestDist) { bestDist = d; bestL = l; }
    }
    if (bestL >= 0) { activeOutage = (activeOutage === bestL) ? -1 : bestL; updateGridSim(); }
  });
  [slLoad, slWind, slGas].forEach(el => el.addEventListener("input", updateGridSim));
  document.getElementById("pre-neg").onclick = () => { slLoad.value = "0.72"; slWind.value = "0.95"; slGas.value = "0.90"; activeOutage = -1; updateGridSim(); };
  document.getElementById("pre-heat").onclick = () => { slLoad.value = "1.34"; slWind.value = "0.18"; slGas.value = "1.45"; activeOutage = -1; updateGridSim(); };
  document.getElementById("pre-n1").onclick = () => { slLoad.value = "1.22"; slWind.value = "0.35"; slGas.value = "1.15"; activeOutage = 33; updateGridSim(); };
  document.getElementById("pre-reset").onclick = () => { activeOutage = -1; updateGridSim(); };
  setInterval(() => { flowPhase += 0.02; if (document.getElementById("tab-grid").classList.contains("active")) drawGrid(); }, 45);
  updateGridSim();

  // ===================== TAB 2: BELLMAN & TOLLING STRUCTURER =====================
  let activeRegime = 0;
  const hmCanvas = document.getElementById("bellman-heatmap"), hmCtx = hmCanvas.getContext("2d");
  function shadowColor(v) {
    if (v < 0) { const a = Math.min(1, -v / 25); return `rgb(${Math.round(12 + 22 * (1 - a))}, ${Math.round(160 + 60 * a)}, ${Math.round(215 + 35 * a)})`; }
    const t = Math.min(1, v / 180);
    if (t < 0.35) { const u = t / 0.35; return `rgb(${Math.round(15 + 15 * u)}, ${Math.round(35 + 135 * u)}, ${Math.round(65 + 45 * u)})`; }
    if (t < 0.7) { const u = (t - 0.35) / 0.35; return `rgb(${Math.round(30 + 215 * u)}, ${Math.round(170 - 15 * u)}, ${Math.round(110 - 95 * u)})`; }
    const u = (t - 0.7) / 0.3; return `rgb(245, ${Math.round(155 - 100 * u)}, ${Math.round(15 + 65 * u)})`;
  }
  function renderBellmanHeatmap() {
    const surf = DATA.bess.shadow_surface, nSoc = DATA.bess.soc_axis.length;
    const dpr = window.devicePixelRatio || 1, rect = hmCanvas.getBoundingClientRect();
    const W = Math.max(420, rect.width), H = 320;
    hmCanvas.width = W * dpr; hmCanvas.height = H * dpr; hmCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    hmCtx.clearRect(0, 0, W, H);
    const padL = 48, padR = 16, padT = 16, padB = 32, gw = W - padL - padR, gh = H - padT - padB;
    const cw = gw / 24, ch = gh / nSoc;
    for (let t = 0; t < 24; t++) for (let i = 0; i < nSoc; i++) {
      hmCtx.fillStyle = shadowColor(surf[t][activeRegime][i]);
      hmCtx.fillRect(padL + t * cw, padT + (nSoc - 1 - i) * ch, cw + 0.6, ch + 0.6);
    }
    hmCtx.fillStyle = "#94a3b8"; hmCtx.font = "11px ui-monospace, monospace";
    for (let t = 0; t < 24; t += 3) hmCtx.fillText(`${t}h`, padL + t * cw + 4, H - 10);
    [10, 50, 100, 150, 190].forEach(eVal => {
      const idx = Math.round((eVal - 10) / 180 * (nSoc - 1));
      hmCtx.fillText(`${eVal}`, 12, padT + (nSoc - 1 - idx) * ch + 4);
    });
    hmCtx.fillText("MWh", 8, 12);
  }
  hmCanvas.addEventListener("mousemove", evt => {
    const rect = hmCanvas.getBoundingClientRect(), padL = 48, padT = 16, gw = rect.width - 64, gh = 272;
    const t = Math.floor((evt.clientX - rect.left - padL) / gw * 24), nSoc = DATA.bess.soc_axis.length;
    const i = nSoc - 1 - Math.floor((evt.clientY - rect.top - padT) / gh * nSoc);
    if (t >= 0 && t < 24 && i >= 0 && i < nSoc) {
      const v = DATA.bess.shadow_surface[t][activeRegime][i], rN = ["Curtailment", "Normal", "Congested", "Scarcity"];
      document.getElementById("hm-tooltip").innerHTML =
        `Regime <span class="cy">${rN[activeRegime]}</span> | Hour <span class="cy">${t}:00</span> | SoC <span class="cy">${DATA.bess.soc_axis[i]} MWh</span> &rarr; Shadow <span class="${v < 0 ? "cy" : "warn"}">${fmtDec(v, 2)}/MWh</span>`;
    }
  });
  document.querySelectorAll("#regime-btns .btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#regime-btns .btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active"); activeRegime = parseInt(btn.dataset.reg, 10); renderBellmanHeatmap();
    });
  });

  document.getElementById("oracle-cap-badge").textContent =
    `${DATA.bess.oracle_capture_pct.toFixed(1)}% Gross Oracle | Toll $${DATA.bess.toll_kw_month.toFixed(2)}/kW-mo`;
  const bessComps = [
    { name: "Threshold Heuristic (Gross)", m: DATA.metrics.bess_heuristic, col: "#64748b" },
    { name: "Det. Forecast LP (Gross)", m: DATA.metrics.bess_det_lp_gross, col: "#3b82f6" },
    { name: "Bellman RTC+B (Gross)", m: mbg, col: "#22d3ee" },
    { name: "Bellman RTC+B (Net of Toll)", m: mbn, col: "#10b981" },
    { name: "Ex-Post Oracle LP (Gross)", m: DATA.metrics.bess_oracle, col: "#f59e0b" },
  ];
  const maxBess = Math.max(...bessComps.map(b => b.m.total_pnl), 1);
  document.getElementById("bess-bench-svg").innerHTML = `<svg viewBox="0 0 560 155">
    ${bessComps.map((b, idx) => {
      const y = 8 + idx * 29, w = Math.max(4, (b.m.total_pnl / maxBess) * 280);
      return `<text x="4" y="${y + 15}" fill="#cbd5e1" font-size="10.5">${b.name}</text>
        <rect x="185" y="${y + 3}" width="${w}" height="16" rx="4" fill="${b.col}" />
        <text x="${192 + w}" y="${y + 15}" fill="#e2e8f0" font-size="10.5" font-family="ui-monospace, monospace">${fmt$(b.m.total_pnl)} (Sh ${b.m.sharpe})</text>`;
    }).join("")}
  </svg>`;
  const bessBenchRows = [
    ["Bellman RTC+B (Net of Toll)", mbn],
    ["Bellman RTC+B (Gross Asset)", mbg],
    ["Det. Forecast LP (Net of Toll)", DATA.metrics.bess_det_lp_net],
    ["Threshold Heuristic (Gross)", DATA.metrics.bess_heuristic],
    ["Ex-Post Oracle LP (Gross)", DATA.metrics.bess_oracle],
  ];
  document.getElementById("bess-bench-table").innerHTML = `<table>
    <thead><tr><th>100MW / 200MWh Controller</th><th>120d PnL</th><th>Sharpe</th><th>Win %</th><th>Skew</th></tr></thead>
    <tbody>${bessBenchRows.map(([lbl, m]) => `<tr>
      <td>${lbl}</td>
      <td class="mono ${m.total_pnl >= 0 ? "pos" : "neg"}">${fmt$(m.total_pnl)}</td>
      <td class="mono">${m.sharpe}</td>
      <td class="mono">${m.win_rate_pct}%</td>
      <td class="mono ${m.skewness > 1 ? "pos" : ""}">${m.skewness.toFixed(2)}</td>
    </tr>`).join("")}</tbody></table>`;
  document.getElementById("bess-duration-table").innerHTML = `<table>
    <thead><tr><th>BESS Duration Structurer</th><th>Fair $/kW-mo</th><th>Annual Gross</th><th>Step +$/kW-mo</th><th>Marginal $/kWh-yr</th></tr></thead>
    <tbody>${DATA.bess.duration_tolling_curve.map(d => `<tr>
      <td>${d.duration}</td><td class="mono cy">$${d.fair_toll_kw_month.toFixed(2)}</td>
      <td class="mono">$${d.annual_value_m.toFixed(2)}M</td>
      <td class="mono">+$${d.marginal_kw_month_step.toFixed(2)}</td>
      <td class="mono ${d.marginal_annual_dollar_per_kwh > 40 ? "pos" : "warn"}">$${d.marginal_annual_dollar_per_kwh.toFixed(1)}/kWh</td>
    </tr>`).join("")}</tbody></table>`;

  const wk = DATA.bess.sample_week_trace;
  document.getElementById("week-replay-meta").textContent =
    `OOS Days ${wk.start_day}..${wk.end_day} | Bellman Gross: ${fmt$(wk.bellman_week_pnl)} vs DetLP: ${fmt$(wk.det_week_pnl)} (Oracle: ${fmt$(wk.oracle_week_pnl)})`;
  (function renderWeekSvg() {
    const W = 1100, H = 200, pL = 52, pR = 48, pT = 18, pB = 24, gw = W - pL - pR, gh = H - pT - pB;
    const N = wk.rt_lmp.length, maxLmp = Math.max(250, Math.min(2000, Math.max(...wk.rt_lmp)));
    const xAt = i => pL + (i / (N - 1)) * gw, ySoc = v => pT + (1 - v / 100) * gh, yLmp = v => pT + (1 - Math.min(v, maxLmp) / maxLmp) * gh;
    const poly = (arr, yFn) => arr.map((v, i) => `${xAt(i).toFixed(1)},${yFn(v).toFixed(1)}`).join(" ");
    document.getElementById("week-replay-svg").innerHTML = `<svg viewBox="0 0 ${W} ${H}">
      <polyline fill="none" stroke="rgba(244,63,94,0.45)" stroke-width="1.4" points="${poly(wk.rt_lmp, yLmp)}" />
      <polyline fill="none" stroke="#3b82f6" stroke-width="1.5" stroke-dasharray="4 3" points="${poly(wk.soc_det_pct, ySoc)}" />
      <polyline fill="none" stroke="#10b981" stroke-width="2.1" points="${poly(wk.soc_bellman_pct, ySoc)}" />
      <text x="${pL + 8}" y="13" fill="#10b981" font-size="11">Bellman SoC %</text>
      <text x="${pL + 115}" y="13" fill="#3b82f6" font-size="11">DetLP SoC %</text>
      <text x="${pL + 215}" y="13" fill="#f43f5e" font-size="11">RT LMP ($/MWh, clipped ${Math.round(maxLmp)})</text>
      <text x="8" y="${pT + 10}" fill="#94a3b8" font-size="10">100%</text><text x="16" y="${H - pB}" fill="#94a3b8" font-size="10">0%</text>
      <text x="${W - pR + 6}" y="${pT + 10}" fill="#f43f5e" font-size="10">$${Math.round(maxLmp)}</text><text x="${W - pR + 6}" y="${H - pB}" fill="#f43f5e" font-size="10">$0</text>
    </svg>`;
  })();

  // ===================== TAB 3: FTR N-1 & POWER GREEKS =====================
  document.getElementById("ftr-mc-badge").textContent =
    `${DATA.ftr.mc_total_scenarios.toLocaleString()} MC Scenarios (${(DATA.ftr.mc_total_us / 1000).toFixed(0)} ms)`;
  document.getElementById("ftr-path-tbody").innerHTML = DATA.ftr.path_summary.map(p => `<tr>
    <td class="mono">${p.id}</td><td class="mono">${fmtDec(p.auction_price)}</td><td class="mono cy">${fmtDec(p.mc_fair_value)}</td>
    <td class="mono">${fmtDec(p.naive_da_mean)}</td>
    <td class="mono ${p.realized_oos_mean > p.auction_price ? "pos" : "neg"}">${fmtDec(p.realized_oos_mean)}</td>
    <td class="mono ${p.skewness > 1 ? "warn" : ""}">${p.skewness.toFixed(2)}</td>
    <td class="mono neg">${fmtDec(p.cvar99_short)}</td>
    <td class="mono" style="font-weight:700">${p.final_mw > 0 ? "+" : ""}${p.final_mw} MW</td></tr>`).join("");

  function renderFtrHist(pathKey) {
    const h = DATA.ftr.sample_payoff_hist[pathKey];
    if (!h) return;
    const W = 540, H = 180, pL = 36, pB = 24, pT = 10, pR = 12, gw = W - pL - pR, gh = H - pT - pB;
    const maxC = Math.max(...h.counts, 1), bw = gw / h.counts.length;
    const bars = h.counts.map((c, idx) => {
      const bh = (c / maxC) * gh, mid = (h.bin_edges[idx] + h.bin_edges[idx + 1]) / 2;
      const col = mid < 0 ? "#22d3ee" : (mid > 120 ? "#f43f5e" : "#10b981");
      return `<rect x="${pL + idx * bw + 1}" y="${pT + gh - bh}" width="${Math.max(2, bw - 2)}" height="${bh}" fill="${col}" rx="2" />`;
    }).join("");
    document.getElementById("ftr-hist-svg").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${bars}
      <text x="${pL}" y="${H - 6}" fill="#94a3b8" font-size="10">$${h.bin_edges[0]}</text>
      <text x="${W / 2 - 20}" y="${H - 6}" fill="#94a3b8" font-size="10">$230</text>
      <text x="${W - 44}" y="${H - 6}" fill="#94a3b8" font-size="10">$${h.bin_edges[h.bin_edges.length - 1]}+</text></svg>`;
  }
  renderFtrHist("W_PAN->H_AI2");
  document.getElementById("hist-p0").onclick = () => {
    document.getElementById("hist-p0").classList.add("active"); document.getElementById("hist-p1").classList.remove("active"); renderFtrHist("W_PAN->H_AI2");
  };
  document.getElementById("hist-p1").onclick = () => {
    document.getElementById("hist-p1").classList.add("active"); document.getElementById("hist-p0").classList.remove("active"); renderFtrHist("N_DAL->H_AI2");
  };
  document.getElementById("ftr-monthly-table").innerHTML = `<table>
    <thead><tr><th>Auction Window</th><th>Structural FTR</th><th>Naive Historical</th></tr></thead>
    <tbody>${DATA.ftr.monthly_records.map(m => `<tr><td class="mono">Days ${m.auction_day}&ndash;${m.end_day - 1}</td>
      <td class="mono pos">${fmt$(m.struct_month_pnl)}</td><td class="mono ${m.naive_month_pnl >= 0 ? "" : "neg"}">${fmt$(m.naive_month_pnl)}</td></tr>`).join("")}</tbody></table>`;

  document.getElementById("gas-hedge-badge").textContent = `OOS Gas Hedge Vol Reduction: -${gr.vol_reduction_pct.toFixed(1)}%`;
  document.getElementById("greeks-table").innerHTML = `<table>
    <thead><tr><th>Portfolio Risk Factor</th><th>Measured Greek / Impact</th></tr></thead>
    <tbody>
      <tr><td>Natural Gas Marginal Heat-Rate Delta</td><td class="mono cy">${fmt$(gr.gas_delta_per_mmbtu)}/hr per +$1/MMBtu</td></tr>
      <tr><td>System Load Delta (+100 MW Shift)</td><td class="mono">${fmt$(gr.load_delta_100mw)}/hr</td></tr>
      <tr><td>Physical Supply-Stack Load Gamma (+100 MW)&sup2;</td><td class="mono pos">+${fmt$(gr.load_gamma_100mw2)}/hr (Convex Tail)</td></tr>
      <tr><td>West Wind Basis Vega (+10% CF)</td><td class="mono">${fmt$(gr.wind_vega_10pct)}/hr</td></tr>
      <tr><td>Unhedged vs Dynamic HH-Hedged Daily Vol</td><td class="mono">${fmt$(gr.unhedged_daily_vol)} &rarr; ${fmt$(gr.gas_hedged_daily_vol)} (-${gr.vol_reduction_pct.toFixed(1)}%)</td></tr>
    </tbody></table>`;
  document.getElementById("n1-jump-table").innerHTML = `<table>
    <thead><tr><th>Tripped 345kV Tie</th><th>AI2 LMP</th><th>W&rarr;AI2 Jump</th><th>FTR Jump/hr</th><th>BESS 100MW Opp</th></tr></thead>
    <tbody>${gr.n1_jump_table.map(r => `<tr><td class="mono">${r.line_name}</td><td class="mono warn">${fmtDec(r.ai2_lmp_post)}</td>
      <td class="mono ${r.w_to_ai2_spread_jump >= 0 ? "pos" : "neg"}">${r.w_to_ai2_spread_jump >= 0 ? "+" : ""}${fmtDec(r.w_to_ai2_spread_jump)}</td>
      <td class="mono ${r.ftr_book_jump_hr >= 0 ? "pos" : "neg"}">${fmt$(r.ftr_book_jump_hr)}</td>
      <td class="mono pos">+${fmt$(r.bess_100mw_jump_hr)}</td></tr>`).join("")}</tbody></table>`;

  // ===================== TAB 4: CUMULATIVE OOS, CAPACITY & NYISO =====================
  document.getElementById("comb-sharpe-badge").textContent = `Net Sharpe ${mc.sharpe} | Calmar ${mc.calmar}`;
  document.getElementById("ferc-badge").textContent = `FERC Guard Blocked: ${DATA.dart.ferc_blocked_count} trades`;
  (function renderCumPnl() {
    const D = DATA.daily, W = 580, H = 240, pL = 56, pR = 16, pT = 22, pB = 24, gw = W - pL - pR, gh = H - pT - pB;
    const series = [
      { name: "Combined Net", arr: D.combined_cum, col: "#22d3ee", w: 2.5 },
      { name: "BESS Net Toll", arr: D.bess_net_cum, col: "#10b981", w: 1.8 },
      { name: "FTR N-1", arr: D.ftr_cum, col: "#a78bfa", w: 1.8 },
      { name: "DART Virtuals", arr: D.dart_cum, col: "#f59e0b", w: 1.8 },
      { name: "DetLP Net Toll", arr: D.bess_det_net_cum, col: "#64748b", w: 1.3 },
    ];
    const allV = series.flatMap(s => s.arr), minV = Math.min(0, ...allV), maxV = Math.max(1, ...allV);
    const xAt = i => pL + (i / (D.days.length - 1)) * gw, yAt = v => pT + (1 - (v - minV) / (maxV - minV)) * gh;
    const yZero = yAt(0);
    document.getElementById("cum-pnl-svg").innerHTML = `<svg viewBox="0 0 ${W} ${H}">
      <line x1="${pL}" y1="${yZero}" x2="${W - pR}" y2="${yZero}" stroke="#334155" stroke-dasharray="3 3" />
      ${series.map(s => `<polyline fill="none" stroke="${s.col}" stroke-width="${s.w}" points="${s.arr.map((v, i) => `${xAt(i).toFixed(1)},${yAt(v).toFixed(1)}`).join(" ")}" />`).join("")}
      ${series.map((s, idx) => `<text x="${pL + idx * 102}" y="13" fill="${s.col}" font-size="10" font-weight="600">${s.name}</text>`).join("")}
      <text x="6" y="${pT + 10}" fill="#94a3b8" font-size="10">$${(maxV / 1e6).toFixed(1)}M</text>
      <text x="6" y="${yZero + 4}" fill="#94a3b8" font-size="10">$0</text></svg>`;
  })();

  (function renderCapacityCurve() {
    const pts = DATA.dart.capacity_curve, W = 580, H = 215, pL = 56, pR = 50, pT = 22, pB = 26, gw = W - pL - pR, gh = H - pT - pB;
    const minP = Math.min(0, ...pts.map(p => p.total_oos_pnl)), maxP = Math.max(1, ...pts.map(p => p.total_oos_pnl));
    const minE = Math.min(0, ...pts.map(p => p.realized_edge_per_mwh)), maxE = Math.max(1, ...pts.map(p => p.realized_edge_per_mwh));
    const xAt = i => pL + (i / (pts.length - 1)) * gw;
    const yP = v => pT + (1 - (v - minP) / (maxP - minP)) * gh, yE = v => pT + (1 - (v - minE) / (maxE - minE)) * gh;
    document.getElementById("cap-curve-svg").innerHTML = `<svg viewBox="0 0 ${W} ${H}">
      <line x1="${pL}" y1="${yP(0)}" x2="${W - pR}" y2="${yP(0)}" stroke="#334155" stroke-dasharray="3 3" />
      <polyline fill="none" stroke="#10b981" stroke-width="2.3" points="${pts.map((p, i) => `${xAt(i).toFixed(1)},${yP(p.total_oos_pnl).toFixed(1)}`).join(" ")}" />
      <polyline fill="none" stroke="#22d3ee" stroke-width="2.0" stroke-dasharray="5 3" points="${pts.map((p, i) => `${xAt(i).toFixed(1)},${yE(p.realized_edge_per_mwh).toFixed(1)}`).join(" ")}" />
      ${pts.map((p, i) => `<circle cx="${xAt(i)}" cy="${yP(p.total_oos_pnl)}" r="3.5" fill="#10b981" />`).join("")}
      ${pts.map((p, i) => `<text x="${xAt(i) - 12}" y="${H - 7}" fill="#94a3b8" font-size="10">${p.mw_per_signal}MW</text>`).join("")}
      <text x="${pL}" y="13" fill="#10b981" font-size="10">Total OOS PnL ($)</text>
      <text x="${pL + 130}" y="13" fill="#22d3ee" font-size="10">Realized Edge ($/MWh)</text></svg>`;
  })();

  const rowsTear = [
    ["Combined Desk Book (Net of Toll)", mc],
    ["FTR N-1 Structural (Mean-CVaR95)", mf],
    ["FTR Naive DA Mean-Var", mn],
    ["Endogenous DART Virtuals", md],
    ["Bellman BESS (Net of Tolling Lease)", mbn],
    ["Bellman BESS (Gross Asset Margin)", mbg],
    ["Det. Forecast LP BESS (Net of Toll)", DATA.metrics.bess_det_lp_net],
    ["Threshold Heuristic BESS (Gross)", DATA.metrics.bess_heuristic],
  ];
  document.getElementById("tearsheet-table").innerHTML = `<table>
    <thead><tr><th>Sleeve / Strategy</th><th>120d PnL</th><th>Sharpe</th><th>Sortino</th><th>Max DD</th><th>Win %</th><th>PF</th></tr></thead>
    <tbody>${rowsTear.map(([name, m]) => `<tr><td>${name}</td>
      <td class="mono ${m.total_pnl >= 0 ? "pos" : "neg"}">${fmt$(m.total_pnl)}</td>
      <td class="mono">${m.sharpe}</td><td class="mono">${m.sortino}</td>
      <td class="mono">${fmt$(m.max_drawdown)}</td><td class="mono">${m.win_rate_pct}%</td><td class="mono">${m.profit_factor}</td></tr>`).join("")}</tbody></table>`;

  const corrLabels = ["FTR N-1", "DART Virtuals", "BESS Net Toll"];
  document.getElementById("sleeve-corr-table").innerHTML = `<table>
    <thead><tr><th>Daily OOS Sleeve Correlation</th>${corrLabels.map(l => `<th>${l}</th>`).join("")}</tr></thead>
    <tbody>${DATA.sleeve_corr.map((row, rIdx) => `<tr>
      <td>${corrLabels[rIdx]}</td>
      ${row.map((val, cIdx) => `<td class="mono ${rIdx === cIdx ? "cy" : (Math.abs(val) < 0.2 ? "pos" : "")}">${val.toFixed(3)}</td>`).join("")}
    </tr>`).join("")}</tbody></table>`;

  const ny = DATA.nyiso;
  const nyDays = Math.round(ny.n_intervals / 24);
  document.getElementById("nyiso-card-title").textContent = `C++20 Speedup & ${nyDays}-Day NYISO Empirical Backtest`;
  document.getElementById("bench-and-nyiso").innerHTML = `<table>
    <thead><tr><th>Engine Benchmark / NYISO Empirical Validation</th><th>Measured Result</th></tr></thead>
    <tbody>
      <tr><td>C++20 SCED Uncongested (cuts=${bmk.uncong_cuts})</td><td class="mono cy">${bmk.sced_uncongested_ns.toFixed(0)} ns (${Math.round(bmk.sced_uncongested_clears_per_sec).toLocaleString()} clears/s)</td></tr>
      <tr><td>C++20 SCED N-1 Congested (cuts=${bmk.cong_cuts})</td><td class="mono cy">${(bmk.sced_n1_congested_ns/1000).toFixed(2)} &mu;s (${Math.round(bmk.sced_n1_congested_clears_per_sec).toLocaleString()} clears/s)</td></tr>
      <tr><td>Speedup vs Python SciPy HiGHS LP</td><td class="mono pos">${bmk.speedup_vs_highs.toFixed(1)}x faster</td></tr>
      <tr><td>C++20 100k N-1 FTR MC (${bmk.hw_threads} threads)</td><td class="mono cy">${bmk.ftr_mc_100k_ms.toFixed(1)} ms (${Math.round(bmk.ftr_mc_scenarios_per_sec).toLocaleString()} scens/s)</td></tr>
      <tr><td>C++20 Bellman DP (24&times;4&times;181&times;81&times;5)</td><td class="mono cy">${bmk.bess_bellman_ms.toFixed(1)} ms</td></tr>
      <tr><td>NYISO ${nyDays}d Empirical (${ny.n_intervals}h, ${ny.date_label})</td><td class="mono">WEST&rarr;NYC DA $${ny.west_to_nyc_da_spread} | RT $${ny.west_to_nyc_rt_spread}</td></tr>
      <tr><td>NYISO Zone J (N.Y.C.) 50MW BESS Backtest</td><td class="mono pos">${fmt$(ny.nyc_bess_net_pnl)} (Sharpe ${ny.nyc_bess_sharpe})</td></tr>
      <tr><td>NYISO WEST&rarr;N.Y.C. Causal DART Backtest</td><td class="mono ${ny.west_nyc_dart_pnl >= 0 ? "pos" : "neg"}">${fmt$(ny.west_nyc_dart_pnl)} (Sharpe ${ny.west_nyc_dart_sharpe})</td></tr>
    </tbody></table>`;
  document.getElementById("nyiso-zones-table").innerHTML = `<table>
    <thead><tr><th>NYISO Zone</th><th>DA LBMP</th><th>RT LBMP</th><th>DA Cong</th><th>RT Cong</th><th>DART Mean</th><th>DART Std</th></tr></thead>
    <tbody>${ny.zones.map(z => `<tr>
      <td class="mono">${z.zone}</td>
      <td class="mono">$${z.da_mean_lbmp.toFixed(2)}</td>
      <td class="mono">$${z.rt_mean_lbmp.toFixed(2)}</td>
      <td class="mono">${fmtDec(z.da_mean_cong)}</td>
      <td class="mono ${Math.abs(z.rt_mean_cong) > Math.abs(z.da_mean_cong) * 1.4 ? "warn" : ""}">${fmtDec(z.rt_mean_cong)}</td>
      <td class="mono ${z.dart_mean >= 0 ? "pos" : "neg"}">${fmtDec(z.dart_mean)}</td>
      <td class="mono">$${z.dart_std.toFixed(2)}</td>
    </tr>`).join("")}</tbody></table>`;

  // ===================== TAB 5: INTERACTIVE PROP TRADER SEAT =====================
  const SCENARIOS = [
    {
      name: "1. August 103F Houston Heatwave Watch",
      brief: "Forecast: 103F peak in Houston AI corridor (Load 1.24x, Wind 28%, Gas 1.15x). LSEs over-bid DA by +4.5%, creating DA > RT bias on normal days, BUT a 345kV North->Houston tie faces thermal sag outage risk.",
      daLoad: 1.26, daWind: 0.30, daGas: 1.15, rtLoad: 1.33, rtWind: 0.22, rtGas: 1.24, rtOut: 33, asRt: 92,
      ftrAuc: 38.0, nodexFtr: 35, nodexVirt: -10, nodexHedge: 0.6, naiveFtr: -30, naiveVirt: 30
    },
    {
      name: "2. Panhandle Midnight Wind Surge",
      brief: "Strong nocturnal low-level jet (Wind 92%, Load 0.78x, Gas 0.90x). West export interfaces near saturation; negative West LMPs likely in RT if wind beats forecast.",
      daLoad: 0.78, daWind: 0.80, daGas: 0.90, rtLoad: 0.74, rtWind: 0.96, rtGas: 0.88, rtOut: -1, asRt: 11,
      ftrAuc: 22.0, nodexFtr: 20, nodexVirt: 15, nodexHedge: 0.3, naiveFtr: -15, naiveVirt: 0
    },
    {
      name: "3. Forced Outage Alert on IF-N_Dal-H_Cyp",
      brief: "Scheduled maintenance weakens North->Houston corridor (Load 1.18x, Wind 40%, Gas 1.08x). Market FTR auction priced N-0 consensus at $28/MWh; 40% chance of parallel tie trip.",
      daLoad: 1.18, daWind: 0.40, daGas: 1.08, rtLoad: 1.24, rtWind: 0.34, rtGas: 1.14, rtOut: 34, asRt: 78,
      ftrAuc: 28.0, nodexFtr: 40, nodexVirt: -15, nodexHedge: 0.7, naiveFtr: -25, naiveVirt: 25
    },
    {
      name: "4. Winter Cold Snap & Gas Pipeline Freeze",
      brief: "Henry Hub jumps 1.85x with tight heating demand (Load 1.28x, Wind 24%). Marginal heat rates explode at Houston peakers; short gas exposure can whipsaw unhedged books.",
      daLoad: 1.28, daWind: 0.24, daGas: 1.70, rtLoad: 1.32, rtWind: 0.20, rtGas: 2.05, rtOut: -1, asRt: 115,
      ftrAuc: 42.0, nodexFtr: 25, nodexVirt: -10, nodexHedge: 0.9, naiveFtr: 10, naiveVirt: 25
    },
    {
      name: "5. Calm Shoulder Season Grid",
      brief: "Mild 74F weather across ERCOT (Load 0.92x, Wind 48%, Gas 0.95x). Low congestion expected; fixed BESS tolling fee ($15,950/day) tests discipline against overtrading.",
      daLoad: 0.95, daWind: 0.46, daGas: 0.95, rtLoad: 0.91, rtWind: 0.50, rtGas: 0.94, rtOut: -1, asRt: 12,
      ftrAuc: 24.0, nodexFtr: 0, nodexVirt: 15, nodexHedge: 0.4, naiveFtr: 35, naiveVirt: -30
    }
  ];

  const scSel = document.getElementById("tr-scenario");
  scSel.innerHTML = SCENARIOS.map((s, idx) => `<option value="${idx}">${s.name}</option>`).join("");
  const trFtr = document.getElementById("tr-ftr"), trVirt = document.getElementById("tr-virt");
  const trGas = document.getElementById("tr-gas"), trBess = document.getElementById("tr-bess");

  function updateTraderPreview() {
    const s = SCENARIOS[parseInt(scSel.value, 10)];
    const ftrMw = parseInt(trFtr.value, 10), virtMw = parseInt(trVirt.value, 10), hPct = parseInt(trGas.value, 10);
    document.getElementById("tr-brief").textContent = s.brief;
    document.getElementById("tr-lbl-ftr").textContent = `${ftrMw >= 0 ? "+" : ""}${ftrMw} MW`;
    document.getElementById("tr-lbl-virt").textContent = virtMw === 0 ? "0 MW" : (virtMw > 0 ? `+${virtMw} MW (INC)` : `${virtMw} MW (DEC)`);
    document.getElementById("tr-lbl-gas").textContent = `${hPct}% Hedge`;

    const da0 = solveLiveSced(-1, s.daLoad, s.daWind, s.daGas);
    const daQ = solveLiveSced(-1, s.daLoad, s.daWind, s.daGas, 15, virtMw);
    const imp = daQ.lmp[15] - da0.lmp[15];
    document.getElementById("tr-impact-preview").innerHTML =
      `Pre-Auction Endogenous DA SCED Preview (Bus 15 H_AI2): Baseline DA = <span class="cy">$${da0.lmp[15].toFixed(2)}/MWh</span> &rarr; Post-Virtual DA = <span class="${Math.abs(imp) > 8 ? "neg" : "warn"}">$${daQ.lmp[15].toFixed(2)}/MWh</span> (Self-Impact <span class="warn">${imp >= 0 ? "+" : ""}$${imp.toFixed(2)}/MWh</span>)`;
  }

  function scoreTraderBook(s, ftrMw, virtMw, hedgeRatio, bessMode) {
    const daClear = solveLiveSced(-1, s.daLoad, s.daWind, s.daGas, 15, virtMw);
    const rtClear = solveLiveSced(s.rtOut, s.rtLoad, s.rtWind, s.rtGas);
    // 6 peak/shoulder hours weighted simulation for single-day seat evaluation
    const hrs = 6;
    const rtSpreadFtr = rtClear.lmp[14] - rtClear.lmp[10]; // N_TEM -> H_AI1
    const ftrPnl = hrs * ftrMw * (rtSpreadFtr - s.ftrAuc) - hrs * 0.25 * Math.abs(ftrMw);
    const virtPnl = virtMw === 0 ? 0 : hrs * Math.abs(virtMw) * ((virtMw > 0 ? (daClear.lmp[15] - rtClear.lmp[15]) : (rtClear.lmp[15] - daClear.lmp[15])) - 0.15);
    // Gas cross-hedge PnL offsets unexpected gas move (rtGas - daGas)
    const gasMove = (s.rtGas - s.daGas) * 3.20;
    const bookGasBeta = (ftrMw * 2.5 + 180) * hrs;
    const hedgePnl = -hedgeRatio * bookGasBeta * gasMove;
    // BESS daily net-of-toll performance under chosen bidding posture
    const spike = Math.max(0, rtClear.lmp[15] - daClear.lmp[15]);
    let bessGross = 11000 + 85 * s.asRt;
    if (bessMode === "rtcb") bessGross += 160 * spike + 65 * s.asRt;
    else if (bessMode === "det") bessGross += 60 * spike;
    else bessGross += 110 * spike + 115 * s.asRt - 4500;
    const bessNet = bessGross - DATA.bess.toll_daily_fee;
    const total = ftrPnl + virtPnl + hedgePnl + bessNet;
    return { ftrPnl, virtPnl, hedgePnl, bessNet, total, da15: daClear.lmp[15], rt15: rtClear.lmp[15], ftrSpread: rtSpreadFtr };
  }

  function runTraderSimulation() {
    const s = SCENARIOS[parseInt(scSel.value, 10)];
    const uFtr = parseInt(trFtr.value, 10), uVirt = parseInt(trVirt.value, 10), uHedge = parseInt(trGas.value, 10) / 100, uBess = trBess.value;
    const you = scoreTraderBook(s, uFtr, uVirt, uHedge, uBess);
    const nodex = scoreTraderBook(s, s.nodexFtr, s.nodexVirt, s.nodexHedge, "rtcb");
    const naive = scoreTraderBook(s, s.naiveFtr, s.naiveVirt, 0.0, "det");

    document.getElementById("tr-scoreboard").innerHTML = [
      ["Your Trader Seat Net PnL", you.total, `FTR ${fmt$(you.ftrPnl)} | Virt ${fmt$(you.virtPnl)}`],
      ["Nodex Systematic Engine", nodex.total, `FTR ${fmt$(nodex.ftrPnl)} | Virt ${fmt$(nodex.virtPnl)}`],
      ["Naive Historical Trader", naive.total, `FTR ${fmt$(naive.ftrPnl)} | Virt ${fmt$(naive.virtPnl)}`],
    ].map(([lbl, val, sub]) => `<div class="score-box">
      <div class="kpi-label">${lbl}</div>
      <div class="kpi-val mono ${val >= 0 ? "pos" : "neg"}">${fmt$(val)}</div>
      <div class="kpi-sub">${sub}</div></div>`).join("");

    document.getElementById("tr-breakdown").innerHTML = `<table>
      <thead><tr><th>Desk Leg / Clearing Outcome</th><th>Your Seat</th><th>Nodex Engine</th><th>Naive Trader</th></tr></thead>
      <tbody>
        <tr><td>Cleared Bus 15 DA &rarr; RT LMP</td><td class="mono">$${you.da15.toFixed(1)} &rarr; $${you.rt15.toFixed(1)}</td><td class="mono">$${nodex.da15.toFixed(1)} &rarr; $${nodex.rt15.toFixed(1)}</td><td class="mono">$${naive.da15.toFixed(1)} &rarr; $${naive.rt15.toFixed(1)}</td></tr>
        <tr><td>FTR N_TEM&rarr;H_AI1 (Cleared $${you.ftrSpread.toFixed(1)} vs Auc $${s.ftrAuc})</td><td class="mono ${you.ftrPnl>=0?"pos":"neg"}">${fmt$(you.ftrPnl)}</td><td class="mono ${nodex.ftrPnl>=0?"pos":"neg"}">${fmt$(nodex.ftrPnl)}</td><td class="mono ${naive.ftrPnl>=0?"pos":"neg"}">${fmt$(naive.ftrPnl)}</td></tr>
        <tr><td>Endogenous DART Virtuals (After Self-Impact)</td><td class="mono ${you.virtPnl>=0?"pos":"neg"}">${fmt$(you.virtPnl)}</td><td class="mono ${nodex.virtPnl>=0?"pos":"neg"}">${fmt$(nodex.virtPnl)}</td><td class="mono ${naive.virtPnl>=0?"pos":"neg"}">${fmt$(naive.virtPnl)}</td></tr>
        <tr><td>Henry Hub Gas Cross-Hedge PnL</td><td class="mono">${fmt$(you.hedgePnl)}</td><td class="mono">${fmt$(nodex.hedgePnl)}</td><td class="mono">$0</td></tr>
        <tr><td>100MW BESS Net-of-Toll (${fmt$(DATA.bess.toll_daily_fee)}/day strike)</td><td class="mono ${you.bessNet>=0?"pos":"neg"}">${fmt$(you.bessNet)}</td><td class="mono ${nodex.bessNet>=0?"pos":"neg"}">${fmt$(nodex.bessNet)}</td><td class="mono ${naive.bessNet>=0?"pos":"neg"}">${fmt$(naive.bessNet)}</td></tr>
      </tbody></table>`;
  }

  [scSel, trFtr, trVirt, trGas, trBess].forEach(el => el.addEventListener("input", updateTraderPreview));
  document.getElementById("tr-run").addEventListener("click", runTraderSimulation);
  updateTraderPreview();
  runTraderSimulation();
})();
</script>
</body>
</html>
"""


def write_dashboard(payload: dict, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_json = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", raw_json)
    out_path.write_text(html, encoding="utf-8")
