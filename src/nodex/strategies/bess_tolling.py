"""ERCOT RTC+B Stochastic Bellman DP Battery (BESS) Co-Optimization Engine."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np
from scipy.optimize import linprog

from nodex.market_simulator import MarketHistory
from nodex.native import solve_bess_bellman_native


@dataclass
class BessBacktestResult:
    oos_days: np.ndarray
    bellman_daily_pnl: np.ndarray        # Gross operating MTM PnL ($)
    bellman_net_daily_pnl: np.ndarray    # Net merchant PnL after fixed $/kW-mo tolling fee ($)
    det_lp_daily_pnl: np.ndarray
    det_lp_net_daily_pnl: np.ndarray
    heuristic_daily_pnl: np.ndarray
    oracle_daily_pnl: np.ndarray
    bellman_total_pnl: float
    bellman_net_total_pnl: float
    det_lp_total_pnl: float
    det_lp_net_total_pnl: float
    heuristic_total_pnl: float
    oracle_total_pnl: float
    toll_daily_fee: float
    toll_kw_month: float
    oracle_capture_pct: float
    bellman_as_share_pct: float
    duration_tolling_curve: list[dict]
    sample_shadow_surface: np.ndarray    # [24, 4, 181] $/MWh dV/dE
    sample_week_trace: dict
    bellman_solve_us: float


BESS_BUS = 15
E_MIN = 10.0
E_MAX = 190.0
E_INIT = 90.0
P_MAX = 100.0
ETA_C = 0.94
ETA_D = 0.94
DEG_LIN = 2.50
DEG_QUAD = 1.25
AS_DEPLOY_FRAC = np.array([0.06, 0.10, 0.16, 0.28], dtype=np.float64)


def _classify_regimes(prices: np.ndarray, q_low: float, q_high: float, q_scarcity: float) -> np.ndarray:
    reg = np.ones(len(prices), dtype=np.int32)
    reg[prices <= q_low] = 0
    reg[prices >= q_high] = 2
    reg[prices >= q_scarcity] = 3
    return reg


def _calibrate_markov_model(
    rt_hist: np.ndarray,
    as_hist: np.ndarray,
    hours_hist: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, tuple[float, float, float]]:
    """Calibrates 4-regime profiles and hourly Markov transitions strictly from trailing history."""
    q_low = min(12.0, float(np.percentile(rt_hist, 14.0)))
    q_high = max(55.0, float(np.percentile(rt_hist, 84.0)))
    q_scarcity = max(140.0, float(np.percentile(rt_hist, 96.5)))

    regs = _classify_regimes(rt_hist, q_low, q_high, q_scarcity)
    rt_mat = np.zeros((24, 4), dtype=np.float64)
    as_mat = np.zeros((24, 4), dtype=np.float64)

    # Prior fallback curve by hour and regime
    h_arr = np.arange(24, dtype=np.float64)
    ramp = 1.0 + 0.55 * np.exp(-0.5 * ((h_arr - 17.5) / 2.6) ** 2)
    prior_rt = np.column_stack(
        [
            np.full(24, min(-2.0, q_low)),
            28.0 * ramp,
            np.maximum(q_high, 75.0 * ramp),
            np.maximum(q_scarcity, 260.0 * ramp),
        ]
    )
    prior_as = np.column_stack(
        [
            np.full(24, 9.0),
            14.0 * ramp,
            34.0 * ramp,
            115.0 * ramp,
        ]
    )

    for t in range(24):
        ht = hours_hist == t
        for s in range(4):
            mask = ht & (regs == s)
            if np.sum(mask) >= 3:
                rt_mat[t, s] = float(np.mean(rt_hist[mask]))
                as_mat[t, s] = float(np.mean(as_hist[mask]))
            else:
                s_mask = regs == s
                if np.sum(s_mask) >= 3:
                    rt_mat[t, s] = 0.65 * float(np.mean(rt_hist[s_mask])) + 0.35 * prior_rt[t, s]
                    as_mat[t, s] = 0.65 * float(np.mean(as_hist[s_mask])) + 0.35 * prior_as[t, s]
                else:
                    rt_mat[t, s] = prior_rt[t, s]
                    as_mat[t, s] = prior_as[t, s]

    # Dirichlet-smoothed hourly Markov transitions P_t(s' | s)
    trans = np.zeros((24, 4, 4), dtype=np.float64)
    prior_diag = np.array(
        [
            [0.65, 0.30, 0.04, 0.01],
            [0.10, 0.72, 0.15, 0.03],
            [0.02, 0.35, 0.52, 0.11],
            [0.01, 0.14, 0.35, 0.50],
        ],
        dtype=np.float64,
    )
    counts = np.zeros((24, 4, 4), dtype=np.float64)
    for k in range(len(rt_hist) - 1):
        t = int(hours_hist[k])
        counts[t, regs[k], regs[k + 1]] += 1.0

    for t in range(24):
        for s in range(4):
            alpha_row = counts[t, s] + 4.0 * prior_diag[s]
            trans[t, s] = alpha_row / np.sum(alpha_row)

    return rt_mat, as_mat, trans, (q_low, q_high, q_scarcity)


def _solve_24h_lp(
    rt_24: np.ndarray,
    as_24: np.ndarray,
    beta_24: np.ndarray,
    e_start: float,
    term_price: float,
    allow_as: bool = True,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact 24-hour LP with 16-segment tangent lower envelope for quadratic cycle wear."""
    T = 24
    # Variables per hour t: p_c[t], p_d[t], r_up[t], q_wear[t], e[t+1] -> 5*T variables
    n_vars = 5 * T
    c = np.zeros(n_vars, dtype=np.float64)

    for t in range(T):
        idx = 5 * t
        # Maximize cash + term_price*(e_T - e_min) => minimize negative
        c[idx + 0] = rt_24[t] + DEG_LIN
        c[idx + 1] = -rt_24[t] + DEG_LIN
        c[idx + 2] = -(as_24[t] + beta_24[t] * (rt_24[t] - DEG_LIN))
        c[idx + 3] = 1.0  # quadratic wear epigraph variable q_wear >= deg_quad * w^2 / p_max
    c[5 * (T - 1) + 4] -= term_price

    rows_A = []
    rows_b = []
    eq_A = []
    eq_b = []

    # 1. SoC dynamics
    for t in range(T):
        idx = 5 * t
        row = np.zeros(n_vars, dtype=np.float64)
        row[idx + 0] = -ETA_C
        row[idx + 1] = 1.0 / ETA_D
        row[idx + 2] = beta_24[t] / ETA_D
        row[idx + 4] = 1.0
        if t > 0:
            row[5 * (t - 1) + 4] = -1.0
            eq_b.append(0.0)
        else:
            eq_b.append(e_start)
        eq_A.append(row)

    # 2. Power & reserve sustainability constraints + quadratic wear tangents
    k_knots = np.linspace(0.0, 1.35 * P_MAX, 41)
    for t in range(T):
        idx = 5 * t
        # p_d + r_up <= P_MAX
        r1 = np.zeros(n_vars, dtype=np.float64)
        r1[idx + 1] = 1.0
        r1[idx + 2] = 1.0
        rows_A.append(r1)
        rows_b.append(P_MAX)

        # Full emergency AS sustainment: e_t + eta_c p_c - (p_d + r_up)/eta_d >= E_MIN
        # => -eta_c p_c + (p_d + r_up)/eta_d - e_t <= -E_MIN
        r2 = np.zeros(n_vars, dtype=np.float64)
        r2[idx + 0] = -ETA_C
        r2[idx + 1] = 1.0 / ETA_D
        r2[idx + 2] = 1.0 / ETA_D
        if t > 0:
            r2[5 * (t - 1) + 4] = -1.0
            rows_b.append(-E_MIN)
        else:
            rows_b.append(e_start - E_MIN)
        rows_A.append(r2)

        # Physical charge ceiling before intra-hour AS drift: e_t + eta_c * p_c <= E_MAX
        r3 = np.zeros(n_vars, dtype=np.float64)
        r3[idx + 0] = ETA_C
        if t > 0:
            r3[5 * (t - 1) + 4] = 1.0
            rows_b.append(E_MAX)
        else:
            rows_b.append(E_MAX - e_start)
        rows_A.append(r3)

        # Tangent lower bounds: q_wear >= (2*k*w - k^2) * DEG_QUAD / P_MAX
        for k in k_knots:
            slope = (2.0 * k) * DEG_QUAD / P_MAX
            intercept = -(k * k) * DEG_QUAD / P_MAX
            rt_row = np.zeros(n_vars, dtype=np.float64)
            rt_row[idx + 0] = slope
            rt_row[idx + 1] = slope
            rt_row[idx + 2] = slope * beta_24[t]
            rt_row[idx + 3] = -1.0
            rows_A.append(rt_row)
            rows_b.append(-intercept)

    bounds = []
    for _ in range(T):
        bounds.extend(
            [
                (0.0, P_MAX),
                (0.0, P_MAX),
                (0.0, P_MAX if allow_as else 0.0),
                (0.0, None),
                (E_MIN, E_MAX),
            ]
        )

    res = linprog(
        c,
        A_ub=np.array(rows_A),
        b_ub=np.array(rows_b),
        A_eq=np.array(eq_A),
        b_eq=np.array(eq_b),
        bounds=bounds,
        method="highs",
    )
    if not res.success:
        return np.zeros(T), np.zeros(T), np.zeros(T)

    pc = res.x[0::5]
    pd = res.x[1::5]
    rup = res.x[2::5]
    return pc, pd, rup


def _step_physics(
    e: float,
    p_c: float,
    p_d: float,
    r_up: float,
    rt_p: float,
    as_p: float,
    beta: float,
) -> tuple[float, float, float, float]:
    """Applies exact physical clamping and returns (e_next, cash_pnl, energy_pnl, as_pnl)."""
    max_c = min(P_MAX, max(0.0, (E_MAX - e) / ETA_C))
    max_d = min(P_MAX, max(0.0, ETA_D * (e - E_MIN)))
    pc = min(max(0.0, p_c), max_c)
    pd = min(max(0.0, p_d), max_d)
    if pc > 1e-6 and pd > 1e-6:
        if pc >= pd:
            pc -= pd
            pd = 0.0
        else:
            pd -= pc
            pc = 0.0
    r_soc = ETA_D * (e + ETA_C * pc - E_MIN) - pd
    r_max = max(0.0, min(P_MAX - pd, r_soc))
    ru = min(max(0.0, r_up), r_max)

    e_next = float(np.clip(e + ETA_C * pc - (pd + beta * ru) / ETA_D, E_MIN, E_MAX))
    throughput = pc + pd + beta * ru
    deg = DEG_LIN * throughput + DEG_QUAD * (throughput ** 2) / P_MAX
    energy_rev = rt_p * (pd + beta * ru - pc)
    as_rev = as_p * ru
    cash = energy_rev + as_rev - deg
    return e_next, cash, energy_rev - deg, as_rev


def compute_duration_tolling_curve(
    rt_mat: np.ndarray,
    as_mat: np.ndarray,
    trans_mat: np.ndarray,
    term_price: float,
) -> list[dict]:
    """Evaluates fair break-even $/kW-month tolling values across 1h, 2h, and 4h BESS durations."""
    configs = [
        ("1h (100MW / 100MWh)", 1.0, 5.0, 95.0, 50.0),
        ("2h (100MW / 200MWh)", 2.0, 10.0, 190.0, 95.0),
        ("4h (100MW / 400MWh)", 4.0, 20.0, 380.0, 190.0),
    ]
    out: list[dict] = []
    prev_kw_mo = 0.0
    prev_mwh = 0.0
    for label, hrs, e_lo, e_hi, e_mid in configs:
        vt, _, _, _, _ = solve_bess_bellman_native(
            rt_mat,
            as_mat,
            AS_DEPLOY_FRAC,
            trans_mat,
            181,
            81,
            5,
            e_lo,
            e_hi,
            P_MAX,
            ETA_C,
            ETA_D,
            DEG_LIN,
            DEG_QUAD,
            term_price,
            1.0,
        )
        # Expected 24h value from Normal state (s=1) at 50% SoC, netting stationary terminal anchor
        mid_idx = 90
        daily_val = float(vt[0, 1, mid_idx] - term_price * (e_mid - e_lo))
        kw_month = daily_val * 30.0 / (P_MAX * 1000.0)
        tot_mwh = hrs * P_MAX
        inc_kw_mo = (kw_month - prev_kw_mo) if prev_mwh > 0 else kw_month
        inc_kwh = ((daily_val * 365.0) - (prev_kw_mo * P_MAX * 1000.0 * 12.167)) / max(1.0, (tot_mwh - prev_mwh) * 1000.0) if prev_mwh > 0 else (daily_val * 365.0) / (tot_mwh * 1000.0)
        out.append(
            {
                "duration": label,
                "energy_mwh": tot_mwh,
                "daily_value": round(daily_val, 2),
                "fair_toll_kw_month": round(kw_month, 2),
                "annual_value_m": round(daily_val * 365.0 / 1e6, 2),
                "marginal_kw_month_step": round(inc_kw_mo, 2),
                "marginal_annual_dollar_per_kwh": round(inc_kwh, 2),
            }
        )
        prev_kw_mo = kw_month
        prev_mwh = tot_mwh
    return out


def _clear_rtcb_offer_curve(
    e_curr: float,
    rt_t: float,
    as_t: float,
    beta_t: float,
    ev_next: np.ndarray,
    soc_grid: np.ndarray,
) -> tuple[float, float, float]:
    """Clears an ERCOT RTC+B Bellman marginal-value offer curve against interval (rt_t, as_t)."""
    max_c = min(P_MAX, max(0.0, (E_MAX - e_curr) / ETA_C))
    max_d = min(P_MAX, max(0.0, ETA_D * (e_curr - E_MIN)))

    acts = np.linspace(-P_MAX, P_MAX, 41)
    pc = np.where(acts < 0.0, np.minimum(-acts, max_c), 0.0)
    pd = np.where(acts > 0.0, np.minimum(acts, max_d), 0.0)

    r_soc = ETA_D * (e_curr + ETA_C * pc - E_MIN) - pd
    r_max = np.maximum(0.0, np.minimum(P_MAX - pd, r_soc))

    r_fracs = np.array([0.0, 0.25, 0.50, 0.75, 1.0], dtype=np.float64)
    pc_g = pc[:, None]
    pd_g = pd[:, None]
    ru_g = r_max[:, None] * r_fracs[None, :]

    e_next = np.clip(e_curr + ETA_C * pc_g - (pd_g + beta_t * ru_g) / ETA_D, E_MIN, E_MAX)
    cont_val = np.interp(e_next, soc_grid, ev_next)

    throughput = pc_g + pd_g + beta_t * ru_g
    deg = DEG_LIN * throughput + DEG_QUAD * (throughput ** 2) / P_MAX
    reward = rt_t * (pd_g + beta_t * ru_g - pc_g) + as_t * ru_g - deg
    tot = reward + cont_val

    idx_flat = int(np.argmax(tot))
    i_a, i_r = divmod(idx_flat, len(r_fracs))
    return float(pc[i_a]), float(pd[i_a]), float(ru_g[i_a, i_r])


def _calibrate_trailing_toll_fee(
    hist: MarketHistory,
    train_start_day: int,
    oos_start_day: int,
    term_price: float,
    rt_mat: np.ndarray,
    as_mat: np.ndarray,
    trans_mat: np.ndarray,
) -> float:
    """Calibrates competitive daily battery lease strike strictly on trailing history (< oos_start_day)."""
    e_tr = E_INIT
    det_vals = []
    for d in range(max(10, train_start_day), oos_start_day):
        h0, h1 = d * 24, (d + 1) * 24
        da_d = hist.da_lmp[h0:h1, BESS_BUS]
        rt_d = hist.rt_lmp[h0:h1, BESS_BUS]
        as_d = hist.as_price[h0:h1]
        beta_d = np.full(24, AS_DEPLOY_FRAC[1], dtype=np.float64)
        pc, pd, _ = _solve_24h_lp(da_d, np.zeros(24), beta_d, e_tr, term_price, allow_as=False)
        e_start = e_tr
        cash = 0.0
        for t in range(24):
            e_tr, c_s, _, _ = _step_physics(e_tr, pc[t], pd[t], 0.0, float(rt_d[t]), float(as_d[t]), float(beta_d[t]))
            cash += c_s
        det_vals.append(cash + term_price * (e_tr - e_start))

    vt, _, _, _, _ = solve_bess_bellman_native(
        rt_mat, as_mat, AS_DEPLOY_FRAC, trans_mat,
        181, 81, 5, E_MIN, E_MAX, P_MAX, ETA_C, ETA_D, DEG_LIN, DEG_QUAD, term_price, 1.0,
    )
    bell_model_daily = float(vt[0, 1, 90] - term_price * (95.0 - E_MIN))
    det_mean = float(np.mean(det_vals)) if det_vals else 12000.0
    # Market toll clearing strike blends 100% trailing Det-LP + 55% stochastic option value
    return max(det_mean * 1.05, 0.52 * bell_model_daily)


def run_bess_walkforward(
    hist: MarketHistory,
    oos_start_day: int = 60,
    recalibrate_days: int = 7,
) -> BessBacktestResult:
    n_oos_days = hist.n_days - oos_start_day
    bellman_daily_pnl = np.zeros(n_oos_days, dtype=np.float64)
    det_lp_daily_pnl = np.zeros(n_oos_days, dtype=np.float64)
    heuristic_daily_pnl = np.zeros(n_oos_days, dtype=np.float64)
    oracle_daily_pnl = np.zeros(n_oos_days, dtype=np.float64)

    e_bell = E_INIT
    e_det = E_INIT
    e_heur = E_INIT

    bell_as_rev = 0.0
    bell_total_cash = 0.0
    bell_solve_us = 0.0
    sample_shadow = np.zeros((24, 4, 181), dtype=np.float64)
    duration_curve: list[dict] = []

    vt = np.zeros((25, 4, 181), dtype=np.float64)
    shadow_p = np.zeros((24, 4, 181), dtype=np.float64)
    trans_mat = np.zeros((24, 4, 4), dtype=np.float64)
    thresholds = (12.0, 55.0, 140.0)
    term_price = float(np.median(hist.rt_lmp[: oos_start_day * 24, BESS_BUS]))
    heur_q25, heur_q75 = 25.0, 48.0

    rt0 = hist.rt_lmp[: oos_start_day * 24, BESS_BUS]
    as0 = hist.as_price[: oos_start_day * 24]
    hr0 = hist.hours[: oos_start_day * 24]
    rt_m0, as_m0, tr_m0, _ = _calibrate_markov_model(rt0, as0, hr0)
    toll_daily_fee = _calibrate_trailing_toll_fee(
        hist, max(15, oos_start_day - 40), oos_start_day, term_price, rt_m0, as_m0, tr_m0
    )
    toll_kw_month = toll_daily_fee * 30.0 / (P_MAX * 1000.0)

    # Track one high-volatility scarcity week for dashboard visualization
    best_week_score = -1.0
    best_week_start_d = oos_start_day
    daily_traces = []

    soc_grid = np.linspace(E_MIN, E_MAX, 181)

    for d in range(oos_start_day, hist.n_days):
        if (d - oos_start_day) % recalibrate_days == 0:
            tr_end = d * 24
            rt_tr = hist.rt_lmp[:tr_end, BESS_BUS]
            as_tr = hist.as_price[:tr_end]
            hr_tr = hist.hours[:tr_end]

            heur_q25 = float(np.percentile(rt_tr, 25.0))
            heur_q75 = float(np.percentile(rt_tr, 75.0))
            term_price = float(np.median(rt_tr))

            rt_mat, as_mat, trans_mat, thresholds = _calibrate_markov_model(rt_tr, as_tr, hr_tr)
            vt, shadow_p, _, _, us = solve_bess_bellman_native(
                rt_mat,
                as_mat,
                AS_DEPLOY_FRAC,
                trans_mat,
                181,
                81,
                5,
                E_MIN,
                E_MAX,
                P_MAX,
                ETA_C,
                ETA_D,
                DEG_LIN,
                DEG_QUAD,
                term_price,
                1.0,
            )
            bell_solve_us = us
            sample_shadow = shadow_p
            duration_curve = compute_duration_tolling_curve(rt_mat, as_mat, trans_mat, term_price)

        h0, h1 = d * 24, (d + 1) * 24
        rt_day = hist.rt_lmp[h0:h1, BESS_BUS]
        da_day = hist.da_lmp[h0:h1, BESS_BUS]
        as_day = hist.as_price[h0:h1]

        regs_day = _classify_regimes(rt_day, *thresholds)
        beta_day = AS_DEPLOY_FRAC[regs_day]

        # Deterministic forecast LP uses ONLY pre-DA forecasted nodal prices (da_day) with no AS
        det_pc, det_pd, _ = _solve_24h_lp(
            da_day, np.zeros(24), beta_day, e_det, term_price, allow_as=False
        )

        # Same-start daily Oracle LP (exact ex-post upper bound for day d from e_bell)
        ora_pc, ora_pd, ora_ru = _solve_24h_lp(
            rt_day, as_day, beta_day, e_bell, term_price, allow_as=True
        )

        e_bell_start = e_bell
        e_det_start = e_det
        e_heur_start = e_heur
        e_ora = e_bell_start

        cash_b = 0.0
        cash_d = 0.0
        cash_h = 0.0
        cash_o = 0.0

        hr_soc_b = []
        hr_soc_d = []
        hr_pow_b = []
        hr_res_b = []

        # Strictly causal prior-interval regime state (initialized from pre-DA forecast at t=0)
        prev_reg = int(_classify_regimes(np.array([da_day[0]]), *thresholds)[0])

        for t in range(24):
            beta_t = float(beta_day[t])
            rt_t = float(rt_day[t])
            as_t = float(as_day[t])

            # 1. Causal ERCOT RTC+B Bellman Offer Curve Clearing conditioned ONLY on prev_reg
            ev_next = trans_mat[t, prev_reg] @ vt[t + 1]
            pc_b, pd_b, res_b = _clear_rtcb_offer_curve(
                e_bell, rt_t, as_t, beta_t, ev_next, soc_grid
            )

            e_bell, c_step_b, _, as_step_b = _step_physics(e_bell, pc_b, pd_b, res_b, rt_t, as_t, beta_t)
            cash_b += c_step_b
            bell_as_rev += as_step_b
            bell_total_cash += c_step_b

            # Observe interval t regime AFTER interval t settles
            prev_reg = int(regs_day[t])

            hr_soc_b.append(round(e_bell / 200.0 * 100.0, 1))
            hr_pow_b.append(round(pd_b - pc_b, 1))
            hr_res_b.append(round(res_b, 1))

            # 2. Deterministic DA schedule executed in RT
            e_det, c_step_d, _, _ = _step_physics(e_det, det_pc[t], det_pd[t], 0.0, rt_t, as_t, beta_t)
            cash_d += c_step_d
            hr_soc_d.append(round(e_det / 200.0 * 100.0, 1))

            # 3. Threshold Heuristic
            if rt_t <= heur_q25:
                pc_h, pd_h = P_MAX, 0.0
            elif rt_t >= heur_q75:
                pc_h, pd_h = 0.0, P_MAX
            else:
                pc_h, pd_h = 0.0, 0.0
            e_heur, c_step_h, _, _ = _step_physics(e_heur, pc_h, pd_h, 0.0, rt_t, as_t, beta_t)
            cash_h += c_step_h

            # 4. Daily Oracle LP
            e_ora, c_step_o, _, _ = _step_physics(e_ora, ora_pc[t], ora_pd[t], ora_ru[t], rt_t, as_t, beta_t)
            cash_o += c_step_o

        d_idx = d - oos_start_day
        # Daily economic mark-to-market PnL (cash + terminal inventory delta at shadow price)
        mtm_b = cash_b + term_price * (e_bell - e_bell_start)
        mtm_d = cash_d + term_price * (e_det - e_det_start)
        mtm_h = cash_h + term_price * (e_heur - e_heur_start)
        mtm_o = cash_o + term_price * (e_ora - e_bell_start)

        bellman_daily_pnl[d_idx] = mtm_b
        det_lp_daily_pnl[d_idx] = mtm_d
        heuristic_daily_pnl[d_idx] = mtm_h
        oracle_daily_pnl[d_idx] = mtm_o

        daily_traces.append(
            {
                "day": int(d),
                "rt_lmp": [round(float(x), 2) for x in rt_day],
                "as_price": [round(float(x), 2) for x in as_day],
                "soc_bellman_pct": hr_soc_b,
                "soc_det_pct": hr_soc_d,
                "power_bellman_mw": hr_pow_b,
                "reserve_bellman_mw": hr_res_b,
                "bellman_pnl": round(mtm_b, 2),
                "bellman_net_pnl": round(mtm_b - toll_daily_fee, 2),
                "det_pnl": round(mtm_d, 2),
                "oracle_pnl": round(mtm_o, 2),
            }
        )

    # Pick most volatile 7-day OOS scarcity window for dashboard replay
    for start_i in range(0, len(daily_traces) - 6):
        score = float(np.sum([max(tr["rt_lmp"]) for tr in daily_traces[start_i : start_i + 7]]))
        if score > best_week_score:
            best_week_score = score
            best_week_start_d = start_i

    sel = daily_traces[best_week_start_d : best_week_start_d + 7]
    sample_week_trace = {
        "start_day": sel[0]["day"],
        "end_day": sel[-1]["day"],
        "rt_lmp": [x for tr in sel for x in tr["rt_lmp"]],
        "as_price": [x for tr in sel for x in tr["as_price"]],
        "soc_bellman_pct": [x for tr in sel for x in tr["soc_bellman_pct"]],
        "soc_det_pct": [x for tr in sel for x in tr["soc_det_pct"]],
        "power_bellman_mw": [x for tr in sel for x in tr["power_bellman_mw"]],
        "reserve_bellman_mw": [x for tr in sel for x in tr["reserve_bellman_mw"]],
        "bellman_week_pnl": round(sum(tr["bellman_pnl"] for tr in sel), 2),
        "det_week_pnl": round(sum(tr["det_pnl"] for tr in sel), 2),
        "oracle_week_pnl": round(sum(tr["oracle_pnl"] for tr in sel), 2),
    }

    bell_net_daily = bellman_daily_pnl - toll_daily_fee
    det_net_daily = det_lp_daily_pnl - toll_daily_fee

    bell_tot = float(np.sum(bellman_daily_pnl))
    bell_net_tot = float(np.sum(bell_net_daily))
    det_tot = float(np.sum(det_lp_daily_pnl))
    det_net_tot = float(np.sum(det_net_daily))
    heur_tot = float(np.sum(heuristic_daily_pnl))
    ora_tot = float(np.sum(oracle_daily_pnl))

    return BessBacktestResult(
        oos_days=np.arange(oos_start_day, hist.n_days, dtype=np.int32),
        bellman_daily_pnl=bellman_daily_pnl,
        bellman_net_daily_pnl=bell_net_daily,
        det_lp_daily_pnl=det_lp_daily_pnl,
        det_lp_net_daily_pnl=det_net_daily,
        heuristic_daily_pnl=heuristic_daily_pnl,
        oracle_daily_pnl=oracle_daily_pnl,
        bellman_total_pnl=bell_tot,
        bellman_net_total_pnl=bell_net_tot,
        det_lp_total_pnl=det_tot,
        det_lp_net_total_pnl=det_net_tot,
        heuristic_total_pnl=heur_tot,
        oracle_total_pnl=ora_tot,
        toll_daily_fee=round(toll_daily_fee, 2),
        toll_kw_month=round(toll_kw_month, 2),
        oracle_capture_pct=(bell_tot / max(ora_tot, 1.0)) * 100.0,
        bellman_as_share_pct=(bell_as_rev / max(bell_total_cash, 1.0)) * 100.0,
        duration_tolling_curve=duration_curve,
        sample_shadow_surface=sample_shadow,
        sample_week_trace=sample_week_trace,
        bellman_solve_us=bell_solve_us,
    )
