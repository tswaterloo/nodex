"""180-Day (4,320-Hour) Causal Day-Ahead & Real-Time Nodal Market Simulator."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from nodex.native import compute_post_outage_ptdf, solve_sced_batch_native
from nodex.network import GEN_TYPE_GAS, GEN_TYPE_SOLAR, GEN_TYPE_WIND, GridSpec


@dataclass
class MarketHistory:
    n_days: int
    n_hours: int
    hours: np.ndarray              # [T] 0..23
    days: np.ndarray               # [T] 0..n_days-1
    gas_mult: np.ndarray           # [T]
    temp_anomaly: np.ndarray       # [T] standardized heat shock
    wind_cf_da: np.ndarray         # [T] DA forecast wind capacity factor
    wind_cf_rt: np.ndarray         # [T] RT realized wind capacity factor
    solar_cf_da: np.ndarray        # [T] DA forecast solar capacity factor
    solar_cf_rt: np.ndarray        # [T] RT realized solar capacity factor
    load_mult_da: np.ndarray       # [T] DA bid load multiplier (includes LSE hedging bias)
    load_mult_rt: np.ndarray       # [T] RT physical load multiplier
    da_demand: np.ndarray          # [T, N]
    da_gen_cap: np.ndarray         # [T, G]
    da_gen_cost: np.ndarray        # [T, G]
    da_lmp: np.ndarray             # [T, N]
    da_flows: np.ndarray           # [T, L]
    da_shadows: np.ndarray         # [T, L]
    rt_demand: np.ndarray          # [T, N]
    rt_gen_cap: np.ndarray         # [T, G]
    rt_gen_cost: np.ndarray        # [T, G]
    rt_outage_line: np.ndarray     # [T] int32 (-1 if intact, else line idx)
    rt_lmp: np.ndarray             # [T, N]
    rt_flows: np.ndarray           # [T, L]
    rt_shadows: np.ndarray         # [T, L]
    as_price: np.ndarray           # [T] Regulation/RRS $/MWh clearing price
    gen_forced_out: np.ndarray     # [T, G] bool


def simulate_market_history(
    grid: GridSpec,
    n_days: int = 180,
    seed: int = 20261117,
) -> MarketHistory:
    rng = np.random.default_rng(seed)
    T = n_days * 24
    N = grid.n_buses
    G = grid.n_gens
    L = grid.n_lines

    hours = np.arange(T, dtype=np.int32) % 24
    days = np.arange(T, dtype=np.int32) // 24

    # 1. Correlated AR(1) weather, wind, solar, and Henry Hub gas regime
    temp_anom = np.zeros(T, dtype=np.float64)
    wind_true = np.zeros(T, dtype=np.float64)
    gas_log = np.zeros(T, dtype=np.float64)
    load_err = np.zeros(T, dtype=np.float64)
    wind_err = np.zeros(T, dtype=np.float64)

    for t in range(1, T):
        # Smooth seasonal wave peaking around days 50..160 (summer + early fall heat)
        season_heat = 0.55 * np.sin(2.0 * np.pi * (days[t] - 15.0) / 210.0)
        temp_anom[t] = 0.94 * temp_anom[t - 1] + 0.06 * season_heat + 0.34 * rng.standard_normal()
        wind_true[t] = 0.91 * wind_true[t - 1] + 0.42 * rng.standard_normal()
        gas_log[t] = 0.992 * gas_log[t - 1] + 0.032 * rng.standard_normal()
        load_err[t] = 0.72 * load_err[t - 1] + 0.036 * rng.standard_normal()
        wind_err[t] = 0.76 * wind_err[t - 1] + 0.065 * rng.standard_normal()

    # Diurnal load curve + West wind anti-diurnal curve + Solar bell curve
    h_float = hours.astype(np.float64)
    diurnal_load = (
        0.84
        + 0.16 * np.sin((h_float - 9.0) * np.pi / 12.0)
        + 0.14 * np.exp(-0.5 * ((h_float - 17.5) / 2.6) ** 2)
    )
    heat_push = 1.0 + 0.075 * np.maximum(0.0, temp_anom) + 0.045 * np.maximum(0.0, temp_anom - 1.0) ** 2
    true_load_mult = np.clip(diurnal_load * heat_push, 0.55, 1.85)

    # LSE hedging bias in DA bids: over-bid afternoon/evening ramps, under-bid overnight wind
    ramp_bump = np.exp(-0.5 * ((h_float - 17.0) / 2.2) ** 2)
    night_dip = np.exp(-0.5 * ((h_float - 3.0) / 2.5) ** 2)
    lse_bias = 1.0 + 0.052 * ramp_bump * (1.0 + 0.35 * np.maximum(0.0, temp_anom)) - 0.028 * night_dip

    load_mult_da = np.clip(true_load_mult * lse_bias, 0.55, 1.92)
    load_mult_rt = np.clip(true_load_mult * (1.0 + load_err), 0.52, 2.05)

    wind_diurnal = 0.42 - 0.14 * np.sin((h_float - 9.0) * np.pi / 12.0)
    wind_cf_da = np.clip(wind_diurnal * np.exp(0.26 * wind_true), 0.05, 1.0)
    wind_cf_rt = np.clip(wind_cf_da + wind_err, 0.02, 1.05)

    solar_bell = np.maximum(0.0, np.sin((h_float - 6.0) * np.pi / 13.0))
    solar_bell[(hours < 6) | (hours > 19)] = 0.0
    cloud_noise = rng.normal(0.0, 0.05, size=T)
    solar_cf_da = np.clip(0.88 * solar_bell, 0.0, 1.0)
    solar_cf_rt = np.clip(solar_cf_da + cloud_noise * (solar_bell > 0.05), 0.0, 1.05)

    gas_mult = np.clip(np.exp(gas_log), 0.60, 2.40)

    # 2. Construct DA and RT nodal demands (Houston AI buses 12-17 carry afternoon ramp sensitivity)
    da_demand = np.outer(load_mult_da, grid.base_demand)
    rt_demand = np.outer(load_mult_rt, grid.base_demand)
    ai_ramp = 1.0 + 0.05 * np.exp(-0.5 * ((h_float - 17.5) / 3.0) ** 2) * np.maximum(0.0, temp_anom)
    rt_demand[:, 12:18] *= ai_ramp[:, None]
    da_demand[:, 12:18] *= (1.0 + 0.04 * np.exp(-0.5 * ((h_float - 17.5) / 3.0) ** 2))[:, None]

    # 3. Generator availability (Markov 2-state forced outage in RT; scheduled capacity in DA)
    gen_forced_out = np.zeros((T, G), dtype=bool)
    for g in range(G):
        for_rate = grid.gen_for[g]
        repair_p = 0.25  # mean outage duration ~4h
        fail_p = for_rate * repair_p / max(1e-6, 1.0 - for_rate)
        out = False
        for t in range(T):
            heat_gen_mult = 1.0 + 0.9 * max(0.0, temp_anom[t] - 1.1)
            if out:
                if rng.random() < repair_p:
                    out = False
            else:
                if rng.random() < fail_p * heat_gen_mult:
                    out = True
            gen_forced_out[t, g] = out

    da_gen_cap = np.tile(grid.gen_cap, (T, 1))
    rt_gen_cap = np.tile(grid.gen_cap, (T, 1))
    wind_mask = grid.gen_type == GEN_TYPE_WIND
    solar_mask = grid.gen_type == GEN_TYPE_SOLAR
    gas_mask = grid.gen_type == GEN_TYPE_GAS

    da_gen_cap[:, wind_mask] *= wind_cf_da[:, None]
    da_gen_cap[:, solar_mask] *= solar_cf_da[:, None]

    rt_gen_cap[:, wind_mask] *= wind_cf_rt[:, None]
    rt_gen_cap[:, solar_mask] *= solar_cf_rt[:, None]
    rt_gen_cap[gen_forced_out] = 0.0

    da_gen_cost = np.tile(grid.gen_cost, (T, 1))
    da_gen_cost[:, gas_mask] *= gas_mult[:, None]
    rt_gen_cost = da_gen_cost.copy()

    # 4. Real-Time N-1 line contingency process (multi-hour thermal sag trips on 345kV ties)
    rt_outage_line = np.full(T, -1, dtype=np.int32)
    candidate_ties = [l for l in range(29, 38) if grid.is_bridge[l] == 0]
    active_outage = -1
    rem_repair = 0
    for t in range(T):
        if rem_repair > 0:
            rt_outage_line[t] = active_outage
            rem_repair -= 1
            if rem_repair == 0:
                active_outage = -1
            continue
        # Higher hazard during afternoon heat stress
        stress = 1.0 + 3.2 * max(0.0, temp_anom[t] - 0.8) + (1.4 if 14 <= hours[t] <= 20 else 0.0)
        p_trip = 0.0055 * stress
        if rng.random() < p_trip:
            active_outage = int(rng.choice(candidate_ties))
            rem_repair = int(rng.integers(2, 5))
            rt_outage_line[t] = active_outage
            rem_repair -= 1

    # 5. Solve DA batch (N-0) in C++20
    _, da_lmp, da_flows, da_shadows = solve_sced_batch_native(
        grid.ptdf, grid.fmax, -1, da_demand, grid.gen_bus, da_gen_cap, da_gen_cost, 5000.0
    )

    # 6. Solve RT grouped by outage line in C++20
    rt_lmp = np.zeros((T, N), dtype=np.float64)
    rt_flows = np.zeros((T, L), dtype=np.float64)
    rt_shadows = np.zeros((T, L), dtype=np.float64)

    for out_l in np.unique(rt_outage_line):
        mask = rt_outage_line == out_l
        if out_l < 0:
            ptdf_eff = grid.ptdf
        else:
            ptdf_eff = compute_post_outage_ptdf(
                N, grid.from_bus, grid.to_bus, grid.susceptance, grid.fmax, int(out_l)
            )
        _, lmp_sub, fl_sub, sh_sub = solve_sced_batch_native(
            ptdf_eff,
            grid.fmax,
            int(out_l),
            rt_demand[mask],
            grid.gen_bus,
            rt_gen_cap[mask],
            rt_gen_cost[mask],
            5000.0,
        )
        rt_lmp[mask] = lmp_sub
        rt_flows[mask] = fl_sub
        rt_shadows[mask] = sh_sub

    # 7. Real-Time Ancillary Service (Reg-Up / RRS) price via ORDC reserve margin + congestion
    avail_cap_rt = np.sum(rt_gen_cap, axis=1)
    total_dem_rt = np.sum(rt_demand, axis=1)
    reserve_margin = np.maximum(40.0, avail_cap_rt - total_dem_rt)
    ordc_scarcity = 95.0 * np.exp(-(reserve_margin - 120.0) / 380.0)
    houston_cong_as = 0.16 * np.maximum(0.0, rt_lmp[:, 15] - rt_lmp[:, 9])
    as_noise = rng.lognormal(mean=0.0, sigma=0.14, size=T)
    as_price = np.clip((4.2 + ordc_scarcity + houston_cong_as) * as_noise, 2.5, 950.0)

    return MarketHistory(
        n_days=n_days,
        n_hours=T,
        hours=hours,
        days=days,
        gas_mult=gas_mult,
        temp_anomaly=temp_anom,
        wind_cf_da=wind_cf_da,
        wind_cf_rt=wind_cf_rt,
        solar_cf_da=solar_cf_da,
        solar_cf_rt=solar_cf_rt,
        load_mult_da=load_mult_da,
        load_mult_rt=load_mult_rt,
        da_demand=da_demand,
        da_gen_cap=da_gen_cap,
        da_gen_cost=da_gen_cost,
        da_lmp=da_lmp,
        da_flows=da_flows,
        da_shadows=da_shadows,
        rt_demand=rt_demand,
        rt_gen_cap=rt_gen_cap,
        rt_gen_cost=rt_gen_cost,
        rt_outage_line=rt_outage_line,
        rt_lmp=rt_lmp,
        rt_flows=rt_flows,
        rt_shadows=rt_shadows,
        as_price=as_price,
        gen_forced_out=gen_forced_out,
    )
