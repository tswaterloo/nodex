"""Walk-Forward Endogenous-Impact DART Virtual Bidding Strategy & Capacity Decay Study."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np
from sklearn.linear_model import Ridge

from nodex.market_simulator import MarketHistory
from nodex.native import solve_sced_native
from nodex.network import GridSpec


TRADED_VIRTUAL_BUSES = [0, 6, 9, 14, 15, 16, 19, 21]
VIRTUAL_FEE_PER_MWH = 0.15


@dataclass
class DartBacktestResult:
    oos_days: np.ndarray
    daily_pnl: np.ndarray
    total_mwh_traded: float
    avg_edge_per_mwh: float
    avg_self_impact_per_mwh: float
    ferc_blocked_count: int
    capacity_curve: list[dict]
    sample_bus_stats: list[dict]


def _build_causal_features(hist: MarketHistory, traded_buses: list[int]) -> np.ndarray:
    """Builds pre-DA causal feature matrix [T, F] using strictly pre-DA forecasts & lagged history."""
    T = hist.n_hours
    h_rad = 2.0 * np.pi * hist.hours.astype(np.float64) / 24.0
    net_tight = hist.load_mult_da - 0.30 * hist.wind_cf_da - 0.15 * hist.solar_cf_da
    heat_tail = np.maximum(0.0, hist.load_mult_da - 1.05)

    # Lagged 24h and 7d realized DART mean on Houston AI2 (bus 15) & West (bus 0)
    # Computed at day granularity using strictly prior days (< current day d)
    dart_ai2 = hist.da_lmp[:, 15] - hist.rt_lmp[:, 15]
    dart_west = hist.da_lmp[:, 0] - hist.rt_lmp[:, 0]
    lag_ai2_1d = np.zeros(T, dtype=np.float64)
    lag_ai2_7d = np.zeros(T, dtype=np.float64)
    lag_w_1d = np.zeros(T, dtype=np.float64)

    for d in range(1, hist.n_days):
        h0, h1 = d * 24, (d + 1) * 24
        p1_0, p1_1 = (d - 1) * 24, d * 24
        p7_0 = max(0, (d - 7) * 24)
        # Clip extreme scarcity outliers for stable Ridge lagged features
        lag_ai2_1d[h0:h1] = np.mean(np.clip(dart_ai2[p1_0:p1_1], -120.0, 120.0))
        lag_ai2_7d[h0:h1] = np.mean(np.clip(dart_ai2[p7_0:p1_1], -120.0, 120.0))
        lag_w_1d[h0:h1] = np.mean(np.clip(dart_west[p1_0:p1_1], -80.0, 80.0))

    X = np.column_stack(
        [
            hist.load_mult_da,
            hist.wind_cf_da,
            hist.solar_cf_da,
            hist.gas_mult,
            net_tight,
            heat_tail,
            np.sin(h_rad),
            np.cos(h_rad),
            np.sin(2.0 * h_rad),
            np.cos(2.0 * h_rad),
            lag_ai2_1d / 25.0,
            lag_ai2_7d / 25.0,
            lag_w_1d / 25.0,
        ]
    )
    return X


def _clear_da_with_virtuals(
    grid: GridSpec,
    base_demand: np.ndarray,
    base_gen_cap: np.ndarray,
    base_gen_cost: np.ndarray,
    bus_positions: dict[int, float],  # +q = INC (virtual supply), -q = DEC (virtual demand)
) -> np.ndarray:
    """Solves DA SCED with virtual INC offers (generators) and DEC bids (load) embedded."""
    if not bus_positions:
        res = solve_sced_native(
            grid.n_buses,
            grid.from_bus,
            grid.to_bus,
            grid.susceptance,
            grid.fmax,
            -1,
            base_demand,
            grid.gen_bus,
            base_gen_cap,
            base_gen_cost,
            5000.0,
        )
        return res.lmp

    dem = base_demand.copy()
    extra_bus = []
    extra_cap = []
    extra_cost = []
    for bus_idx, signed_q in bus_positions.items():
        if signed_q > 1e-6:
            # INC offer: price-taking virtual supply at bus_idx
            extra_bus.append(int(bus_idx))
            extra_cap.append(float(signed_q))
            extra_cost.append(-80.0 - 0.01 * bus_idx)
        elif signed_q < -1e-6:
            # DEC bid: price-taking virtual demand at bus_idx
            dem[bus_idx] += float(-signed_q)

    if extra_bus:
        g_bus = np.concatenate([grid.gen_bus, np.array(extra_bus, dtype=np.int32)])
        g_cap = np.concatenate([base_gen_cap, np.array(extra_cap, dtype=np.float64)])
        g_cost = np.concatenate([base_gen_cost, np.array(extra_cost, dtype=np.float64)])
    else:
        g_bus, g_cap, g_cost = grid.gen_bus, base_gen_cap, base_gen_cost

    res = solve_sced_native(
        grid.n_buses,
        grid.from_bus,
        grid.to_bus,
        grid.susceptance,
        grid.fmax,
        -1,
        dem,
        g_bus,
        g_cap,
        g_cost,
        5000.0,
    )
    return res.lmp


def run_dart_walkforward(
    grid: GridSpec,
    hist: MarketHistory,
    oos_start_day: int = 60,
    retrain_every_days: int = 7,
    active_ftr_buses: set[int] | None = None,
) -> DartBacktestResult:
    if active_ftr_buses is None:
        active_ftr_buses = {0, 6, 9, 14, 15, 16, 19, 21}

    X = _build_causal_features(hist, TRADED_VIRTUAL_BUSES)
    n_oos_days = hist.n_days - oos_start_day
    daily_pnl = np.zeros(n_oos_days, dtype=np.float64)

    models: dict[int, Ridge] = {}
    x_mean = np.zeros(X.shape[1], dtype=np.float64)
    x_std = np.ones(X.shape[1], dtype=np.float64)

    cand_sizes = (0.0, 6.0, 12.0, 18.0)
    total_mwh = 0.0
    total_net_pnl = 0.0
    total_impact_cost = 0.0
    ferc_blocked = 0

    bus_pnl = {b: 0.0 for b in TRADED_VIRTUAL_BUSES}
    bus_mwh = {b: 0.0 for b in TRADED_VIRTUAL_BUSES}

    # Store predicted signals per OOS hour for the capacity decay sweep
    oos_h0 = oos_start_day * 24
    oos_hours = hist.n_hours - oos_h0
    pred_signals = np.zeros((oos_hours, len(TRADED_VIRTUAL_BUSES)), dtype=np.float64)

    for d in range(oos_start_day, hist.n_days):
        if (d - oos_start_day) % retrain_every_days == 0:
            tr_end = d * 24
            # Train on strictly prior hours [24:tr_end] (skip day 0 cold lag)
            X_tr_raw = X[24:tr_end]
            x_mean = np.mean(X_tr_raw, axis=0)
            x_std = np.maximum(np.std(X_tr_raw, axis=0), 1e-6)
            X_tr = (X_tr_raw - x_mean) / x_std

            for b in TRADED_VIRTUAL_BUSES:
                y_tr = np.clip(hist.da_lmp[24:tr_end, b] - hist.rt_lmp[24:tr_end, b], -65.0, 65.0)
                reg = Ridge(alpha=18.0)
                reg.fit(X_tr, y_tr)
                models[b] = reg

        for hr in range(24):
            h = d * 24 + hr
            x_h = ((X[h] - x_mean) / x_std)[None, :]
            base_da_lmp = hist.da_lmp[h]

            candidates = []
            for b_idx, bus in enumerate(TRADED_VIRTUAL_BUSES):
                pred_dart = float(models[bus].predict(x_h)[0])
                pred_signals[h - oos_h0, b_idx] = pred_dart
                hurdle = 1.65 if bus in active_ftr_buses else 1.10
                abs_edge = abs(pred_dart)
                if abs_edge < hurdle:
                    if abs_edge >= 0.70 and bus in active_ftr_buses:
                        ferc_blocked += 1
                    continue
                candidates.append((abs_edge - hurdle, bus, pred_dart, hurdle))

            # Sequential portfolio-aware endogenous SCED sizing (accounts for shared corridor coupling)
            candidates.sort(key=lambda item: item[0], reverse=True)
            chosen_positions: dict[int, float] = {}
            curr_da_lmp = base_da_lmp
            expected_impact_h = 0.0

            for _, bus, pred_dart, hurdle in candidates:
                direction = 1.0 if pred_dart > 0.0 else -1.0
                adj_pred = pred_dart + float(curr_da_lmp[bus] - base_da_lmp[bus])
                rem_edge = direction * adj_pred
                if rem_edge < hurdle:
                    continue

                best_obj = 0.0
                best_q = 0.0
                best_imp = 0.0
                best_lmp_vec = curr_da_lmp

                for q in cand_sizes[1:]:
                    trial_pos = dict(chosen_positions)
                    trial_pos[bus] = direction * q
                    lmp_q = _clear_da_with_virtuals(
                        grid,
                        hist.da_demand[h],
                        hist.da_gen_cap[h],
                        hist.da_gen_cost[h],
                        trial_pos,
                    )
                    self_imp = max(0.0, direction * float(curr_da_lmp[bus] - lmp_q[bus]))
                    if self_imp > 0.40 * rem_edge:
                        continue
                    cross_slip = 0.0
                    for k_bus, k_sq in chosen_positions.items():
                        k_dir = 1.0 if k_sq > 0.0 else -1.0
                        cross_slip += abs(k_sq) * max(
                            0.0, k_dir * float(curr_da_lmp[k_bus] - lmp_q[k_bus])
                        )

                    obj = (
                        q * (rem_edge - self_imp - VIRTUAL_FEE_PER_MWH)
                        - cross_slip
                        - 0.11 * (q ** 2)
                    )
                    if obj > best_obj:
                        best_obj = obj
                        best_q = q
                        best_imp = self_imp
                        best_lmp_vec = lmp_q

                if best_q > 0.0:
                    chosen_positions[bus] = direction * best_q
                    curr_da_lmp = best_lmp_vec
                    expected_impact_h += best_q * best_imp

            if not chosen_positions:
                continue

            cleared_da_lmp = curr_da_lmp

            hr_pnl = 0.0
            for bus, signed_q in chosen_positions.items():
                q_abs = abs(signed_q)
                if signed_q > 0.0:
                    pnl = q_abs * (float(cleared_da_lmp[bus] - hist.rt_lmp[h, bus]) - VIRTUAL_FEE_PER_MWH)
                else:
                    pnl = q_abs * (float(hist.rt_lmp[h, bus] - cleared_da_lmp[bus]) - VIRTUAL_FEE_PER_MWH)
                hr_pnl += pnl
                bus_pnl[bus] += pnl
                bus_mwh[bus] += q_abs
                total_mwh += q_abs

            daily_pnl[d - oos_start_day] += hr_pnl
            total_net_pnl += hr_pnl
            total_impact_cost += expected_impact_h

    # Run Endogenous Strategy Capacity & Alpha Decay Sweep on identical OOS signals
    sweep_scales = [5.0, 10.0, 15.0, 22.0, 30.0, 42.0, 58.0]
    capacity_curve = []
    # Stride every 2 hours across full 120 OOS days for fast exact endogenous SCED sweep
    for q_scale in sweep_scales:
        sweep_pnl = 0.0
        sweep_mwh = 0.0
        sweep_pre_imp_pnl = 0.0
        for h_rel in range(0, oos_hours, 2):
            h = oos_h0 + h_rel
            pos: dict[int, float] = {}
            for b_idx, bus in enumerate(TRADED_VIRTUAL_BUSES):
                pred = pred_signals[h_rel, b_idx]
                hurdle = 1.65 if bus in active_ftr_buses else 1.10
                if abs(pred) >= hurdle:
                    pos[bus] = (1.0 if pred > 0.0 else -1.0) * q_scale
            if not pos:
                continue
            cleared_da = _clear_da_with_virtuals(
                grid, hist.da_demand[h], hist.da_gen_cap[h], hist.da_gen_cost[h], pos
            )
            for bus, sq in pos.items():
                q_abs = abs(sq)
                if sq > 0.0:
                    p_real = q_abs * (float(cleared_da[bus] - hist.rt_lmp[h, bus]) - VIRTUAL_FEE_PER_MWH)
                    p_noimp = q_abs * (float(hist.da_lmp[h, bus] - hist.rt_lmp[h, bus]) - VIRTUAL_FEE_PER_MWH)
                else:
                    p_real = q_abs * (float(hist.rt_lmp[h, bus] - cleared_da[bus]) - VIRTUAL_FEE_PER_MWH)
                    p_noimp = q_abs * (float(hist.rt_lmp[h, bus] - hist.da_lmp[h, bus]) - VIRTUAL_FEE_PER_MWH)
                sweep_pnl += p_real * 2.0
                sweep_pre_imp_pnl += p_noimp * 2.0
                sweep_mwh += q_abs * 2.0

        realized_edge = sweep_pnl / max(sweep_mwh, 1.0)
        noimp_edge = sweep_pre_imp_pnl / max(sweep_mwh, 1.0)
        capacity_curve.append(
            {
                "mw_per_signal": round(q_scale, 1),
                "total_mwh": round(sweep_mwh, 0),
                "total_oos_pnl": round(sweep_pnl, 2),
                "realized_edge_per_mwh": round(realized_edge, 3),
                "impact_slippage_per_mwh": round(noimp_edge - realized_edge, 3),
            }
        )

    sample_bus_stats = []
    for bus in TRADED_VIRTUAL_BUSES:
        mwh = bus_mwh[bus]
        sample_bus_stats.append(
            {
                "bus": bus,
                "name": grid.bus_names[bus],
                "mwh_traded": round(mwh, 1),
                "net_pnl": round(bus_pnl[bus], 2),
                "edge_per_mwh": round(bus_pnl[bus] / max(mwh, 1.0), 3),
            }
        )

    return DartBacktestResult(
        oos_days=np.arange(oos_start_day, hist.n_days, dtype=np.int32),
        daily_pnl=daily_pnl,
        total_mwh_traded=total_mwh,
        avg_edge_per_mwh=total_net_pnl / max(total_mwh, 1.0),
        avg_self_impact_per_mwh=total_impact_cost / max(total_mwh, 1.0),
        ferc_blocked_count=ferc_blocked,
        capacity_curve=capacity_curve,
        sample_bus_stats=sample_bus_stats,
    )
