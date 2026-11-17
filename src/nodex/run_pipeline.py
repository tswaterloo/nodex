"""End-to-End Verification, Benchmark, Walk-Forward Backtest & Dashboard Exporter."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import subprocess
import time
import numpy as np

from nodex.backtest import run_full_desk_backtest
from nodex.export_dashboard import write_dashboard
from nodex.iso_connector import analyze_nyiso_pair, ensure_empirical_nyiso_snapshot, fetch_live_nyiso_day
from nodex.market_simulator import simulate_market_history
from nodex.network import build_ercot_24bus
from nodex.sced_solver import solve_sced_highs


def _infer_nyiso_date_label(csv_path: Path) -> str:
    try:
        dates: list[str] = []
        with csv_path.open("r", encoding="utf-8", errors="replace") as f:
            reader = csv.reader(f)
            next(reader, None)
            for row in reader:
                if row and len(row[0]) >= 10:
                    d_tok = row[0][:10].replace("-", "")
                    if len(d_tok) == 8 and d_tok.isdigit():
                        dates.append(d_tok)
        if dates:
            return f"{min(dates)}..{max(dates)}"
    except Exception:
        pass
    return "20260701..20260831"


def _measure_highs_ns(grid) -> float:
    demand = grid.base_demand * 1.22
    t0 = time.perf_counter()
    n_iters = 100
    for _ in range(n_iters):
        solve_sced_highs(grid, demand, grid.gen_cap, grid.gen_cost, outage_line=33)
    dt = time.perf_counter() - t0
    return (dt / n_iters) * 1e9


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Nodex C++20 benchmark + 120d OOS backtest pipeline.")
    parser.add_argument("--live", action="store_true", help="Fetch live public NYISO CSVs (requires network).")
    parser.add_argument("--date", type=str, default="20260815", help="YYYYMMDD for --live NYISO fetch.")
    parser.add_argument("--nyiso-da", type=Path, default=None, help="Path to pre-fetched NYISO DAM LBMP CSV/ZIP.")
    parser.add_argument("--nyiso-rt", type=Path, default=None, help="Path to pre-fetched NYISO RT LBMP CSV/ZIP.")
    parser.add_argument("--nyiso-label", type=str, default="live_nyiso_range", help="Date label for --nyiso-da/rt.")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    artifacts_dir = root / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    bench_bin = root / "build" / "nodex_bench"

    bench_raw = subprocess.check_output([str(bench_bin), "--json"], text=True)
    benchmarks = json.loads(bench_raw)

    grid = build_ercot_24bus()
    highs_ns = _measure_highs_ns(grid)
    benchmarks["highs_n1_congested_ns"] = round(highs_ns, 1)
    benchmarks["speedup_vs_highs"] = round(highs_ns / max(benchmarks["sced_n1_congested_ns"], 1.0), 1)

    t_sim0 = time.perf_counter()
    hist = simulate_market_history(grid, n_days=180, seed=20261117)
    t_sim = time.perf_counter() - t_sim0

    t_bt0 = time.perf_counter()
    bundle = run_full_desk_backtest(grid, hist, oos_start_day=60)
    t_bt = time.perf_counter() - t_bt0

    cached_live_da = artifacts_dir / "nyiso_live_damlbmp.csv"
    cached_live_rt = artifacts_dir / "nyiso_live_rtlbmp.csv"

    if args.nyiso_da and args.nyiso_rt:
        nyiso = analyze_nyiso_pair(
            args.nyiso_da, args.nyiso_rt, source_mode="live_nyiso_http", date_label=args.nyiso_label
        )
    elif args.live:
        da_p, rt_p = fetch_live_nyiso_day(args.date, artifacts_dir)
        nyiso = analyze_nyiso_pair(da_p, rt_p, source_mode="live_nyiso_http", date_label=args.date)
    elif cached_live_da.exists() and cached_live_rt.exists():
        date_lbl = _infer_nyiso_date_label(cached_live_da)
        nyiso = analyze_nyiso_pair(
            cached_live_da, cached_live_rt, source_mode="live_nyiso_http", date_label=date_lbl
        )
    else:
        da_p, rt_p = ensure_empirical_nyiso_snapshot(artifacts_dir)
        nyiso = analyze_nyiso_pair(da_p, rt_p, source_mode="empirical_nyiso_snapshot", date_label="2026-08-01..30")

    # Downsample 181-point BESS SoC grid cleanly by step 5 -> 37 levels [10, 15, ..., 190]
    soc_full = np.linspace(10.0, 190.0, 181)
    soc_idx = np.arange(0, 181, 5)
    shadow_sub = bundle.bess.sample_shadow_surface[:, :, soc_idx]

    payload = {
        "benchmarks": benchmarks,
        "runtime_sec": {
            "market_sim_180d": round(t_sim, 3),
            "walkforward_120d_all_sleeves": round(t_bt, 3),
        },
        "grid": {
            "n_buses": grid.n_buses,
            "n_lines": grid.n_lines,
            "n_gens": grid.n_gens,
            "bus_names": grid.bus_names,
            "bus_zones": grid.bus_zones.tolist(),
            "bus_xy": np.round(grid.bus_xy, 4).tolist(),
            "base_demand": grid.base_demand.tolist(),
            "from_bus": grid.from_bus.tolist(),
            "to_bus": grid.to_bus.tolist(),
            "susceptance": grid.susceptance.tolist(),
            "fmax": grid.fmax.tolist(),
            "line_names": grid.line_names,
            "is_bridge": grid.is_bridge.tolist(),
            "ptdf": np.round(grid.ptdf, 6).tolist(),
            "lodf": np.round(grid.lodf, 6).tolist(),
            "gen_names": grid.gen_names,
            "gen_bus": grid.gen_bus.tolist(),
            "gen_cap": grid.gen_cap.tolist(),
            "gen_cost": grid.gen_cost.tolist(),
            "gen_type": grid.gen_type.tolist(),
        },
        "metrics": bundle.metrics,
        "sleeve_corr": bundle.sleeve_corr,
        "greeks": {
            "gas_delta_per_mmbtu": bundle.greeks.gas_delta_per_mmbtu,
            "optimal_hh_hedge_mmbtu_hr": bundle.greeks.optimal_hh_hedge_mmbtu_hr,
            "unhedged_daily_vol": bundle.greeks.unhedged_daily_vol,
            "gas_hedged_daily_vol": bundle.greeks.gas_hedged_daily_vol,
            "vol_reduction_pct": bundle.greeks.vol_reduction_pct,
            "load_delta_100mw": bundle.greeks.load_delta_100mw,
            "load_gamma_100mw2": bundle.greeks.load_gamma_100mw2,
            "wind_vega_10pct": bundle.greeks.wind_vega_10pct,
            "n1_jump_table": bundle.greeks.n1_jump_table,
        },
        "daily": {
            "days": bundle.ftr.oos_days.tolist(),
            "combined_daily": np.round(bundle.combined_daily_pnl, 2).tolist(),
            "combined_cum": np.round(np.cumsum(bundle.combined_daily_pnl), 2).tolist(),
            "ftr_cum": np.round(np.cumsum(bundle.ftr.structural_daily_pnl), 2).tolist(),
            "ftr_naive_cum": np.round(np.cumsum(bundle.ftr.naive_daily_pnl), 2).tolist(),
            "dart_cum": np.round(np.cumsum(bundle.dart.daily_pnl), 2).tolist(),
            "bess_net_cum": np.round(np.cumsum(bundle.bess.bellman_net_daily_pnl), 2).tolist(),
            "bess_gross_cum": np.round(np.cumsum(bundle.bess.bellman_daily_pnl), 2).tolist(),
            "bess_det_net_cum": np.round(np.cumsum(bundle.bess.det_lp_net_daily_pnl), 2).tolist(),
            "bess_det_gross_cum": np.round(np.cumsum(bundle.bess.det_lp_daily_pnl), 2).tolist(),
            "bess_heur_cum": np.round(np.cumsum(bundle.bess.heuristic_daily_pnl), 2).tolist(),
            "bess_ora_cum": np.round(np.cumsum(bundle.bess.oracle_daily_pnl), 2).tolist(),
        },
        "ftr": {
            "mc_total_scenarios": bundle.ftr.mc_total_scenarios,
            "mc_total_us": round(bundle.ftr.mc_total_us, 1),
            "monthly_records": bundle.ftr.monthly_records,
            "path_summary": bundle.ftr.path_summary,
            "sample_payoff_hist": bundle.ftr.sample_payoff_hist,
        },
        "dart": {
            "total_mwh_traded": round(bundle.dart.total_mwh_traded, 1),
            "avg_edge_per_mwh": round(bundle.dart.avg_edge_per_mwh, 3),
            "avg_self_impact_per_mwh": round(bundle.dart.avg_self_impact_per_mwh, 3),
            "ferc_blocked_count": bundle.dart.ferc_blocked_count,
            "capacity_curve": bundle.dart.capacity_curve,
            "sample_bus_stats": bundle.dart.sample_bus_stats,
        },
        "bess": {
            "toll_daily_fee": bundle.bess.toll_daily_fee,
            "toll_kw_month": bundle.bess.toll_kw_month,
            "oracle_capture_pct": round(bundle.bess.oracle_capture_pct, 2),
            "as_share_pct": round(bundle.bess.bellman_as_share_pct, 2),
            "bellman_solve_us": round(bundle.bess.bellman_solve_us, 1),
            "duration_tolling_curve": bundle.bess.duration_tolling_curve,
            "soc_axis": [round(float(x), 1) for x in soc_full[soc_idx]],
            "shadow_surface": np.round(shadow_sub, 2).tolist(),
            "sample_week_trace": bundle.bess.sample_week_trace,
        },
        "nyiso": {
            "source_mode": nyiso.source_mode,
            "date_label": nyiso.date_label,
            "n_intervals": nyiso.n_intervals,
            "zones": nyiso.zones,
            "west_to_nyc_da_spread": nyiso.west_to_nyc_da_spread,
            "west_to_nyc_rt_spread": nyiso.west_to_nyc_rt_spread,
            "nyc_dart_mean": nyiso.nyc_dart_mean,
            "nyc_dart_std": nyiso.nyc_dart_std,
            "nyc_bess_net_pnl": nyiso.nyc_bess_net_pnl,
            "nyc_bess_sharpe": nyiso.nyc_bess_sharpe,
            "west_nyc_dart_pnl": nyiso.west_nyc_dart_pnl,
            "west_nyc_dart_sharpe": nyiso.west_nyc_dart_sharpe,
        },
    }

    results_path = artifacts_dir / "latest_results.json"
    results_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    dash_path = root / "dashboard" / "index.html"
    docs_dash_path = root / "docs" / "index.html"
    write_dashboard(payload, dash_path)
    write_dashboard(payload, docs_dash_path)

    print("=== NODEX v2 Full Pipeline Complete ===")
    print(f"C++20 SCED Speedup vs HiGHS : {benchmarks['speedup_vs_highs']}x "
          f"({benchmarks['sced_n1_congested_ns']:.0f} ns vs {benchmarks['highs_n1_congested_ns']:.0f} ns)")
    print(f"Combined Desk (Net of Toll) : ${bundle.metrics['combined']['total_pnl']:,.2f} "
          f"(Sharpe {bundle.metrics['combined']['sharpe']}, Win {bundle.metrics['combined']['win_rate_pct']}%)")
    print(f"FTR Structural vs Naive     : ${bundle.metrics['ftr_structural']['total_pnl']:,.2f} (Sharpe {bundle.metrics['ftr_structural']['sharpe']}) "
          f"vs ${bundle.metrics['ftr_naive']['total_pnl']:,.2f} (Sharpe {bundle.metrics['ftr_naive']['sharpe']})")
    print(f"Endogenous DART Virtuals    : ${bundle.metrics['dart_virtuals']['total_pnl']:,.2f} "
          f"(Sharpe {bundle.metrics['dart_virtuals']['sharpe']}, ${bundle.dart.avg_edge_per_mwh:.2f}/MWh)")
    print(f"BESS Net Tolling (${bundle.bess.toll_kw_month:.2f}/kW-mo): ${bundle.metrics['bess_bellman_net']['total_pnl']:,.2f} "
          f"(Sharpe {bundle.metrics['bess_bellman_net']['sharpe']}, Gross {bundle.bess.oracle_capture_pct:.1f}% Oracle, AS {bundle.bess.bellman_as_share_pct:.1f}%)")
    print(f"Power Greeks                : GasDelta=${bundle.greeks.gas_delta_per_mmbtu:,.0f}/MMBtu, "
          f"LoadGamma=${bundle.greeks.load_gamma_100mw2:,.1f}/(100MW)^2, HH Hedge Vol Red={bundle.greeks.vol_reduction_pct:.1f}%")
    ny_days = round(nyiso.n_intervals / 24)
    print(f"NYISO {ny_days}d ({nyiso.n_intervals}h) Backtest  : ZoneJ BESS=${nyiso.nyc_bess_net_pnl:,.0f} "
          f"(Sharpe {nyiso.nyc_bess_sharpe}), WEST->NYC DART=${nyiso.west_nyc_dart_pnl:,.0f}")
    print(f"Artifacts written           : {results_path}, {dash_path}, {docs_dash_path}")


if __name__ == "__main__":
    main()
