"""Walk-Forward N-1 Contingency FTR Pricing & Mean-CVaR95 Portfolio Optimizer."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np
from scipy.optimize import linprog

from nodex.market_simulator import MarketHistory
from nodex.native import price_ftr_mc_native
from nodex.network import GridSpec


@dataclass
class FtrBacktestResult:
    oos_days: np.ndarray            # [N_oos_days]
    structural_daily_pnl: np.ndarray
    naive_daily_pnl: np.ndarray
    monthly_records: list[dict]
    path_summary: list[dict]
    sample_payoff_hist: dict
    mc_total_scenarios: int
    mc_total_us: float


def _estimate_trailing_chol(hist: MarketHistory, end_h: int) -> np.ndarray:
    """Estimates 4x4 Cholesky factor on strictly trailing history [0:end_h]."""
    t_arr = hist.temp_anomaly[:end_h]
    w_arr = np.log(np.clip(hist.wind_cf_rt[:end_h], 0.05, 1.0))
    s_arr = hist.solar_cf_rt[:end_h]
    g_arr = np.log(np.clip(hist.gas_mult[:end_h], 0.3, 4.0))
    mat = np.vstack([t_arr, w_arr, s_arr, g_arr])
    corr = np.corrcoef(mat)
    corr = np.nan_to_num(corr, nan=0.0)
    np.fill_diagonal(corr, 1.0)
    # PSD projection guard
    corr = 0.92 * corr + 0.08 * np.eye(4)
    return np.linalg.cholesky(corr).astype(np.float64)


def _solve_mean_cvar_lp(
    net_payoffs: np.ndarray,  # [S, P] hourly net payoff (R_sp - P_auc_p)
    gross_budget_mw: float = 120.0,
    max_path_mw: float = 40.0,
    cvar_alpha: float = 0.95,
    cvar_penalty: float = 0.045,
    tx_cost_per_mw: float = 0.25,
    max_cvar_hourly: float = 6500.0,
) -> np.ndarray:
    """Solves exact Rockafellar-Uryasev Mean-CVaR95 linear program via HiGHS."""
    S, P = net_payoffs.shape
    # Decision vector x = [w_pos (P), w_neg (P), zeta (1), u (S)]
    n_vars = 2 * P + 1 + S
    mean_ret = np.mean(net_payoffs, axis=0)
    inv_tail = 1.0 / ((1.0 - cvar_alpha) * S)

    # Minimize: -E[g(w)] + cvar_penalty * (zeta + inv_tail * sum(u)) + tx_cost * sum(w+ + w-)
    c = np.zeros(n_vars, dtype=np.float64)
    c[:P] = -mean_ret + tx_cost_per_mw
    c[P : 2 * P] = mean_ret + tx_cost_per_mw
    c[2 * P] = cvar_penalty
    c[2 * P + 1 :] = cvar_penalty * inv_tail

    # Inequality 1..S: -g_s(w) - zeta - u_s <= 0
    # Inequality S+1: sum(w_pos + w_neg) <= gross_budget_mw
    # Inequality S+2: zeta + inv_tail * sum(u) <= max_cvar_hourly
    A_ub = np.zeros((S + 2, n_vars), dtype=np.float64)
    b_ub = np.zeros(S + 2, dtype=np.float64)

    A_ub[:S, :P] = -net_payoffs
    A_ub[:S, P : 2 * P] = net_payoffs
    A_ub[:S, 2 * P] = -1.0
    A_ub[:S, 2 * P + 1 :] = -np.eye(S, dtype=np.float64)

    # Gross MW notional cap: sum(w_pos + w_neg) <= gross_budget_mw
    A_ub[S, : 2 * P] = 1.0
    b_ub[S] = gross_budget_mw

    # Hard CVaR-95 tail loss limit
    A_ub[S + 1, 2 * P] = 1.0
    A_ub[S + 1, 2 * P + 1 :] = inv_tail
    b_ub[S + 1] = max_cvar_hourly

    bounds = (
        [(0.0, max_path_mw)] * (2 * P)
        + [(-10000.0, 10000.0)]
        + [(0.0, None)] * S
    )

    res = linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")
    if not res.success:
        return np.zeros(P, dtype=np.float64)
    w = res.x[:P] - res.x[P : 2 * P]
    # Clean near-zero simplex residuals
    w[np.abs(w) < 0.5] = 0.0
    return w


def _solve_naive_mean_variance(
    hist_spreads: np.ndarray,  # [H_train, P]
    auction_prices: np.ndarray,
    gross_budget_mw: float = 120.0,
    max_path_mw: float = 40.0,
) -> np.ndarray:
    """Naive historical mean-variance FTR trader ignoring N-1 contingency tail skew."""
    mu = np.mean(hist_spreads, axis=0) - auction_prices - 0.25
    cov = np.cov(hist_spreads, rowvar=False) + 4.0 * np.eye(hist_spreads.shape[1])
    raw_w = np.linalg.solve(cov, mu) * 100.0
    raw_w = np.clip(raw_w, -max_path_mw, max_path_mw)
    gross = float(np.sum(np.abs(raw_w)))
    if gross > gross_budget_mw and gross > 1e-9:
        raw_w *= gross_budget_mw / gross
    return raw_w


def run_ftr_walkforward(
    grid: GridSpec,
    hist: MarketHistory,
    oos_start_day: int = 60,
    auction_period_days: int = 30,
    scenarios_per_block: int = 8000,
    seed: int = 9001,
) -> FtrBacktestResult:
    n_paths = len(grid.ftr_paths)
    path_src = np.array([p["src"] for p in grid.ftr_paths], dtype=np.int32)
    path_sink = np.array([p["sink"] for p in grid.ftr_paths], dtype=np.int32)

    n_oos_days = hist.n_days - oos_start_day
    structural_daily_pnl = np.zeros(n_oos_days, dtype=np.float64)
    naive_daily_pnl = np.zeros(n_oos_days, dtype=np.float64)
    monthly_records: list[dict] = []

    last_mc_payoffs: np.ndarray | None = None
    last_auction_prices: np.ndarray | None = None
    last_weights: np.ndarray | None = None
    total_mc_scenarios = 0
    total_mc_us = 0.0

    for auc_idx, start_day in enumerate(range(oos_start_day, hist.n_days, auction_period_days)):
        end_day = min(hist.n_days, start_day + auction_period_days)
        train_end_h = start_day * 24

        # Strictly trailing statistics [0:train_end_h]
        chol = _estimate_trailing_chol(hist, train_end_h)
        emp_gen_for = np.clip(np.mean(hist.gen_forced_out[:train_end_h], axis=0), 0.01, 0.20)
        emp_line_out = np.zeros(grid.n_lines, dtype=np.float64)
        for l in range(grid.n_lines):
            if grid.is_bridge[l]:
                continue
            rate = float(np.mean(hist.rt_outage_line[:train_end_h] == l))
            emp_line_out[l] = max(0.0005, rate)

        # Synthetic monthly auction clears near trailing 45d N-0 Day-Ahead consensus
        # (underpricing rare RT N-1 LODF heat-stress tail congestion)
        da_train_spread = (
            hist.da_lmp[:train_end_h, path_sink] - hist.da_lmp[:train_end_h, path_src]
        )
        auc_prices = 0.88 * np.mean(da_train_spread[-min(len(da_train_spread), 45 * 24):], axis=0) + 0.25

        # Calibrate 3 diurnal blocks from strictly trailing data
        h_tr = hist.hours[:train_end_h]
        blocks = [
            ("OffPeak", (h_tr < 7) | (h_tr >= 22), 7.0 / 24.0),
            ("Shoulder", ((h_tr >= 7) & (h_tr < 14)) | ((h_tr >= 20) & (h_tr < 22)), 11.0 / 24.0),
            ("PeakHeat", (h_tr >= 14) & (h_tr < 20), 6.0 / 24.0),
        ]

        block_payoffs = []
        block_weights = []
        for b_i, (b_name, b_mask, b_weight) in enumerate(blocks):
            lm = float(np.mean(hist.load_mult_rt[:train_end_h][b_mask]))
            if b_name == "PeakHeat":
                lm *= 1.03
            wm = float(np.mean(hist.wind_cf_rt[:train_end_h][b_mask]))
            sm = float(np.mean(hist.solar_cf_rt[:train_end_h][b_mask]))
            gm = float(np.mean(hist.gas_mult[:train_end_h]))
            pay, us = price_ftr_mc_native(
                grid.n_buses,
                grid.from_bus,
                grid.to_bus,
                grid.susceptance,
                grid.fmax,
                grid.base_demand,
                grid.gen_bus,
                grid.gen_cap,
                grid.gen_cost,
                grid.gen_type,
                emp_gen_for,
                emp_line_out,
                chol,
                lm,
                wm,
                sm,
                gm,
                1.8,
                5000.0,
                path_src,
                path_sink,
                scenarios_per_block,
                seed + auc_idx * 100 + b_i,
                0,
            )
            total_mc_scenarios += scenarios_per_block
            total_mc_us += us
            block_payoffs.append(pay)
            block_weights.append(b_weight)

        # Build representative 1,200-scenario weighted empirical sample for Mean-CVaR LP
        lp_rows = []
        for pay, bw in zip(block_payoffs, block_weights):
            k_take = max(100, int(round(1200 * bw)))
            idx = np.linspace(0, pay.shape[0] - 1, k_take, dtype=int)
            lp_rows.append(pay[idx])
        mc_sample = np.vstack(lp_rows)
        net_sample = mc_sample - auc_prices[None, :]

        w_struct = _solve_mean_cvar_lp(net_sample)
        w_naive = _solve_naive_mean_variance(da_train_spread[-1440:], auc_prices)

        last_mc_payoffs = np.vstack(block_payoffs)
        last_auction_prices = auc_prices
        last_weights = w_struct

        # Realized hourly OOS settlement over [start_day, end_day)
        month_struct = 0.0
        month_naive = 0.0
        for d in range(start_day, end_day):
            h0, h1 = d * 24, (d + 1) * 24
            realized_spread = hist.rt_lmp[h0:h1, path_sink] - hist.rt_lmp[h0:h1, path_src]
            net_hr = realized_spread - auc_prices[None, :]
            d_idx = d - oos_start_day
            # Net after $0.25/MWh clearing/collateral friction
            pnl_s = float(np.sum(net_hr @ w_struct) - 24.0 * 0.25 * np.sum(np.abs(w_struct)))
            pnl_n = float(np.sum(net_hr @ w_naive) - 24.0 * 0.25 * np.sum(np.abs(w_naive)))
            structural_daily_pnl[d_idx] = pnl_s
            naive_daily_pnl[d_idx] = pnl_n
            month_struct += pnl_s
            month_naive += pnl_n

        monthly_records.append(
            {
                "auction_day": int(start_day),
                "end_day": int(end_day),
                "auction_prices": [round(float(x), 2) for x in auc_prices],
                "mc_fair_values": [round(float(x), 2) for x in np.mean(mc_sample, axis=0)],
                "struct_weights_mw": [round(float(x), 1) for x in w_struct],
                "naive_weights_mw": [round(float(x), 1) for x in w_naive],
                "struct_month_pnl": round(month_struct, 2),
                "naive_month_pnl": round(month_naive, 2),
            }
        )

    assert last_mc_payoffs is not None and last_auction_prices is not None and last_weights is not None

    # Build path summary table from final auction's full MC distribution + full OOS realized spread
    oos_h0 = oos_start_day * 24
    path_summary = []
    for p_i, p_meta in enumerate(grid.ftr_paths):
        mc_p = last_mc_payoffs[:, p_i]
        real_oos = hist.rt_lmp[oos_h0:, p_meta["sink"]] - hist.rt_lmp[oos_h0:, p_meta["src"]]
        da_hist_mean = float(
            np.mean(hist.da_lmp[:oos_h0, p_meta["sink"]] - hist.da_lmp[:oos_h0, p_meta["src"]])
        )
        std_p = float(np.std(mc_p))
        skew_p = float(np.mean(((mc_p - np.mean(mc_p)) / max(std_p, 1e-6)) ** 3))
        q01 = float(np.percentile(mc_p, 1.0))
        cvar99_long = float(np.mean(mc_p[mc_p <= q01])) if np.any(mc_p <= q01) else q01
        q99 = float(np.percentile(mc_p, 99.0))
        cvar99_short = float(-np.mean(mc_p[mc_p >= q99])) if np.any(mc_p >= q99) else -q99

        path_summary.append(
            {
                "id": p_meta["id"],
                "name": p_meta["name"],
                "src_bus": p_meta["src"],
                "sink_bus": p_meta["sink"],
                "auction_price": round(float(last_auction_prices[p_i]), 2),
                "mc_fair_value": round(float(np.mean(mc_p)), 2),
                "naive_da_mean": round(da_hist_mean, 2),
                "realized_oos_mean": round(float(np.mean(real_oos)), 2),
                "mc_std": round(std_p, 2),
                "skewness": round(skew_p, 2),
                "cvar99_long": round(cvar99_long, 2),
                "cvar99_short": round(cvar99_short, 2),
                "final_mw": round(float(last_weights[p_i]), 1),
            }
        )

    # Histogram of N-1 payoff distribution for flagship path 0 (W_PAN->H_AI2) and path 1 (N_DAL->H_AI2)
    sample_hist = {}
    for idx_p in [0, 1]:
        vals = np.clip(last_mc_payoffs[:, idx_p], -150.0, 650.0)
        counts, edges = np.histogram(vals, bins=28, range=(-120.0, 580.0))
        sample_hist[grid.ftr_paths[idx_p]["id"]] = {
            "bin_edges": [round(float(e), 1) for e in edges],
            "counts": [int(c) for c in counts],
        }

    return FtrBacktestResult(
        oos_days=np.arange(oos_start_day, hist.n_days, dtype=np.int32),
        structural_daily_pnl=structural_daily_pnl,
        naive_daily_pnl=naive_daily_pnl,
        monthly_records=monthly_records,
        path_summary=path_summary,
        sample_payoff_hist=sample_hist,
        mc_total_scenarios=total_mc_scenarios,
        mc_total_us=total_mc_us,
    )
