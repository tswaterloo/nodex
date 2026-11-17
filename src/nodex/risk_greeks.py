"""Desk Power Greeks, Dynamic Natural Gas Cross-Hedging & N-1 Tie Contingency Jump Matrix."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from nodex.market_simulator import MarketHistory
from nodex.network import GEN_TYPE_GAS, GEN_TYPE_SOLAR, GEN_TYPE_WIND, GridSpec
from nodex.sced_solver import solve_sced_fast


@dataclass
class PowerGreeksSummary:
    gas_delta_per_mmbtu: float
    optimal_hh_hedge_mmbtu_hr: float
    unhedged_daily_vol: float
    gas_hedged_daily_vol: float
    vol_reduction_pct: float
    load_delta_100mw: float
    load_gamma_100mw2: float
    wind_vega_10pct: float
    n1_jump_table: list[dict]


def _eval_book_hourly_value(
    grid: GridSpec,
    ftr_weights: np.ndarray,
    bess_net_mw: float,
    load_mult: float,
    wind_cf: float,
    gas_mult: float,
    outage_line: int = -1,
) -> tuple[float, np.ndarray]:
    demand = grid.base_demand * load_mult
    gen_cap = grid.gen_cap.copy()
    gen_cap[grid.gen_type == GEN_TYPE_WIND] *= wind_cf
    gen_cap[grid.gen_type == GEN_TYPE_SOLAR] *= 0.65
    gen_cost = grid.gen_cost.copy()
    gen_cost[grid.gen_type == GEN_TYPE_GAS] *= gas_mult

    res = solve_sced_fast(grid, demand, gen_cap, gen_cost, outage_line=outage_line)
    ftr_val = 0.0
    for p_i, p_meta in enumerate(grid.ftr_paths):
        ftr_val += float(ftr_weights[p_i]) * float(res.lmp[p_meta["sink"]] - res.lmp[p_meta["src"]])
    bess_val = bess_net_mw * float(res.lmp[15])
    return ftr_val + bess_val, res.lmp


def compute_desk_power_greeks(
    grid: GridSpec,
    hist: MarketHistory,
    ftr_weights: np.ndarray,
    combined_daily_pnl: np.ndarray,
    oos_start_day: int = 60,
    bess_peak_mw: float = 65.0,
) -> PowerGreeksSummary:
    """Computes physical finite-difference Power Greeks, dynamic HH gas cross-hedge, and N-1 jump risk."""
    # Reference stressed afternoon state
    base_lm, base_wm, base_gm = 1.18, 0.36, 1.00
    ref_hh_price = 3.20

    v0, lmp0 = _eval_book_hourly_value(grid, ftr_weights, bess_peak_mw, base_lm, base_wm, base_gm, -1)

    # 1. Natural Gas Heat-Rate Delta ($/hr per +$1/MMBtu HH gas move)
    d_gas_mult = 0.25  # +$0.80/MMBtu at $3.20 reference
    vp_g, _ = _eval_book_hourly_value(grid, ftr_weights, bess_peak_mw, base_lm, base_wm, base_gm + d_gas_mult)
    vm_g, _ = _eval_book_hourly_value(grid, ftr_weights, bess_peak_mw, base_lm, base_wm, base_gm - d_gas_mult)
    d_mmbtu = 2.0 * d_gas_mult * ref_hh_price
    gas_delta = (vp_g - vm_g) / d_mmbtu

    # 2. Stochastic Smoothed System Load Delta & Physical Load Gamma (11-pt Gaussian load uncertainty)
    sys_base_mw = float(np.sum(grid.base_demand))
    d_lm = 100.0 / sys_base_mw
    z_pts = np.linspace(-2.2, 2.2, 11)
    weights = np.exp(-0.5 * z_pts ** 2)
    weights /= np.sum(weights)
    sigma_lm = 0.09

    def _smoothed_load_ev(center_lm: float) -> float:
        acc = 0.0
        for zk, wk in zip(z_pts, weights):
            vk, _ = _eval_book_hourly_value(
                grid, ftr_weights, bess_peak_mw, center_lm + sigma_lm * float(zk), base_wm, base_gm
            )
            acc += float(wk) * vk
        return acc

    ev_zero = _smoothed_load_ev(base_lm)
    ev_plus = _smoothed_load_ev(base_lm + d_lm)
    ev_minus = _smoothed_load_ev(base_lm - d_lm)
    load_delta = (ev_plus - ev_minus) / 2.0
    load_gamma = ev_plus - 2.0 * ev_zero + ev_minus

    # 3. West Wind Basis Vega ($/hr per +10% Wind CF)
    vp_w, _ = _eval_book_hourly_value(grid, ftr_weights, bess_peak_mw, base_lm, base_wm + 0.10, base_gm)
    vm_w, _ = _eval_book_hourly_value(grid, ftr_weights, bess_peak_mw, base_lm, base_wm - 0.10, base_gm)
    wind_vega = (vp_w - vm_w) / 2.0

    # 4. Walk-forward causal Henry Hub Futures Cross-Hedge evaluation over OOS days
    daily_gas = np.array([float(np.mean(hist.gas_mult[d * 24 : (d + 1) * 24])) * ref_hh_price for d in range(hist.n_days)])
    d_gas_oos = np.diff(daily_gas[oos_start_day - 1 :])
    hedged_pnl = np.zeros_like(combined_daily_pnl)
    hedged_pnl[0] = combined_daily_pnl[0]
    for i in range(1, len(combined_daily_pnl)):
        # Causal trailing beta using days [0:i] only
        if i >= 12:
            x = d_gas_oos[:i]
            y = combined_daily_pnl[:i] - np.mean(combined_daily_pnl[:i])
            var_x = float(np.var(x))
            beta = float(np.cov(x, y)[0, 1] / var_x) if var_x > 1e-8 else 0.0
            beta = float(np.clip(beta, -250000.0, 250000.0))
        else:
            beta = 0.0
        hedged_pnl[i] = combined_daily_pnl[i] - beta * d_gas_oos[i]

    unhedged_vol = float(np.std(combined_daily_pnl, ddof=1))
    hedged_vol = float(np.std(hedged_pnl, ddof=1))
    vol_red = max(0.0, (1.0 - hedged_vol / max(unhedged_vol, 1e-9)) * 100.0)

    # 5. Single-Line N-1 Inter-Zonal Tie Jump Matrix
    base_ftr_only, _ = _eval_book_hourly_value(grid, ftr_weights, 0.0, base_lm, base_wm, base_gm, -1)
    base_w_ai2 = float(lmp0[15] - lmp0[0])
    jump_rows = []
    for k in range(29, grid.n_lines):
        if grid.is_bridge[k]:
            continue
        ftr_k, lmp_k = _eval_book_hourly_value(grid, ftr_weights, 0.0, base_lm, base_wm, base_gm, k)
        w_ai2_k = float(lmp_k[15] - lmp_k[0])
        jump_rows.append(
            {
                "line_idx": k,
                "line_name": grid.line_names[k],
                "ai2_lmp_post": round(float(lmp_k[15]), 2),
                "w_to_ai2_spread_jump": round(w_ai2_k - base_w_ai2, 2),
                "ftr_book_jump_hr": round(ftr_k - base_ftr_only, 2),
                "bess_100mw_jump_hr": round(100.0 * float(lmp_k[15] - lmp0[15]), 2),
            }
        )
    jump_rows.sort(key=lambda r: abs(r["ftr_book_jump_hr"]) + abs(r["bess_100mw_jump_hr"]), reverse=True)

    return PowerGreeksSummary(
        gas_delta_per_mmbtu=round(gas_delta, 2),
        optimal_hh_hedge_mmbtu_hr=round(-gas_delta / 100.0, 2),  # 0.10 MMBtu contract scaling
        unhedged_daily_vol=round(unhedged_vol, 2),
        gas_hedged_daily_vol=round(hedged_vol, 2),
        vol_reduction_pct=round(vol_red, 2),
        load_delta_100mw=round(load_delta, 2),
        load_gamma_100mw2=round(load_gamma, 2),
        wind_vega_10pct=round(wind_vega, 2),
        n1_jump_table=jump_rows,
    )
