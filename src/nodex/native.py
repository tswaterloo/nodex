"""ctypes bindings to the compiled C++20 nodex_core native library."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
from pathlib import Path
import sys
import numpy as np


def _find_library() -> Path:
    root = Path(__file__).resolve().parents[2]
    ext = ".dylib" if sys.platform == "darwin" else ".so"
    candidates = [
        root / "build" / f"libnodex_core{ext}",
        root / "build" / "Release" / f"libnodex_core{ext}",
    ]
    for cand in candidates:
        if cand.exists():
            return cand
    raise FileNotFoundError(
        f"Could not find libnodex_core{ext} in {candidates}. Run 'make build' first."
    )


_LIB = ctypes.CDLL(str(_find_library()))

_I32_PTR = ctypes.POINTER(ctypes.c_int32)
_F64_PTR = ctypes.POINTER(ctypes.c_double)

_LIB.nodex_compute_topology.argtypes = [
    ctypes.c_int,
    ctypes.c_int,
    _I32_PTR,
    _I32_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _I32_PTR,
]
_LIB.nodex_compute_topology.restype = ctypes.c_int

_LIB.nodex_post_outage_ptdf.argtypes = [
    ctypes.c_int,
    ctypes.c_int,
    _I32_PTR,
    _I32_PTR,
    _F64_PTR,
    _F64_PTR,
    ctypes.c_int,
    _F64_PTR,
]
_LIB.nodex_post_outage_ptdf.restype = ctypes.c_int

_LIB.nodex_solve_sced.argtypes = [
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    _I32_PTR,
    _I32_PTR,
    _F64_PTR,
    _F64_PTR,
    ctypes.c_int,
    _F64_PTR,
    _I32_PTR,
    _F64_PTR,
    _F64_PTR,
    ctypes.c_double,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _I32_PTR,
    _I32_PTR,
]
_LIB.nodex_solve_sced.restype = ctypes.c_int

_LIB.nodex_solve_sced_batch.argtypes = [
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    _F64_PTR,
    _F64_PTR,
    ctypes.c_int,
    ctypes.c_int,
    _F64_PTR,
    _I32_PTR,
    _F64_PTR,
    _F64_PTR,
    ctypes.c_double,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
]
_LIB.nodex_solve_sced_batch.restype = ctypes.c_int

_LIB.nodex_run_ftr_mc.argtypes = [
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    _I32_PTR,
    _I32_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _I32_PTR,
    _F64_PTR,
    _F64_PTR,
    _I32_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    ctypes.c_double,
    ctypes.c_double,
    ctypes.c_double,
    ctypes.c_double,
    ctypes.c_double,
    ctypes.c_double,
    ctypes.c_int,
    _I32_PTR,
    _I32_PTR,
    ctypes.c_int,
    ctypes.c_uint64,
    ctypes.c_int,
    _F64_PTR,
    _F64_PTR,
]
_LIB.nodex_run_ftr_mc.restype = ctypes.c_int

_LIB.nodex_solve_bess_bellman.argtypes = [
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_double,
    ctypes.c_double,
    ctypes.c_double,
    ctypes.c_double,
    ctypes.c_double,
    ctypes.c_double,
    ctypes.c_double,
    ctypes.c_double,
    ctypes.c_double,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
    _F64_PTR,
]
_LIB.nodex_solve_bess_bellman.restype = ctypes.c_int


def _i32(arr: np.ndarray) -> tuple[np.ndarray, ctypes.POINTER(ctypes.c_int32)]:
    a = np.ascontiguousarray(arr, dtype=np.int32)
    return a, a.ctypes.data_as(_I32_PTR)


def _f64(arr: np.ndarray) -> tuple[np.ndarray, ctypes.POINTER(ctypes.c_double)]:
    a = np.ascontiguousarray(arr, dtype=np.float64)
    return a, a.ctypes.data_as(_F64_PTR)


@dataclass
class NativeScedOutput:
    total_cost: float
    system_lambda: float
    gen_dispatch: np.ndarray
    load_shed: np.ndarray
    lmp: np.ndarray
    line_flow: np.ndarray
    line_shadow_price: np.ndarray
    num_cuts: int
    num_pivots: int


def compute_network_matrices(
    n_buses: int,
    from_bus: np.ndarray,
    to_bus: np.ndarray,
    susceptance: np.ndarray,
    fmax: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n_lines = len(from_bus)
    fb, fb_p = _i32(from_bus)
    tb, tb_p = _i32(to_bus)
    b, b_p = _f64(susceptance)
    fm, fm_p = _f64(fmax)

    ptdf = np.zeros((n_lines, n_buses), dtype=np.float64)
    lodf = np.zeros((n_lines, n_lines), dtype=np.float64)
    is_bridge = np.zeros(n_lines, dtype=np.int32)

    rc = _LIB.nodex_compute_topology(
        n_buses,
        n_lines,
        fb_p,
        tb_p,
        b_p,
        fm_p,
        ptdf.ctypes.data_as(_F64_PTR),
        lodf.ctypes.data_as(_F64_PTR),
        is_bridge.ctypes.data_as(_I32_PTR),
    )
    if rc != 0:
        raise RuntimeError(f"nodex_compute_topology failed with code {rc}")
    return ptdf, lodf, is_bridge


def compute_post_outage_ptdf(
    n_buses: int,
    from_bus: np.ndarray,
    to_bus: np.ndarray,
    susceptance: np.ndarray,
    fmax: np.ndarray,
    outage_line: int,
) -> np.ndarray:
    n_lines = len(from_bus)
    fb, fb_p = _i32(from_bus)
    tb, tb_p = _i32(to_bus)
    b, b_p = _f64(susceptance)
    fm, fm_p = _f64(fmax)
    out_ptdf = np.zeros((n_lines, n_buses), dtype=np.float64)
    rc = _LIB.nodex_post_outage_ptdf(
        n_buses, n_lines, fb_p, tb_p, b_p, fm_p, int(outage_line), out_ptdf.ctypes.data_as(_F64_PTR)
    )
    if rc != 0:
        raise RuntimeError(f"nodex_post_outage_ptdf failed with code {rc}")
    return out_ptdf


def solve_sced_native(
    n_buses: int,
    from_bus: np.ndarray,
    to_bus: np.ndarray,
    susceptance: np.ndarray,
    fmax: np.ndarray,
    outage_line: int,
    demand: np.ndarray,
    gen_bus: np.ndarray,
    gen_cap: np.ndarray,
    gen_cost: np.ndarray,
    voll_cost: float = 5000.0,
) -> NativeScedOutput:
    n_lines = len(from_bus)
    n_gens = len(gen_bus)
    fb, fb_p = _i32(from_bus)
    tb, tb_p = _i32(to_bus)
    b, b_p = _f64(susceptance)
    fm, fm_p = _f64(fmax)
    dem, dem_p = _f64(demand)
    gb, gb_p = _i32(gen_bus)
    gc, gc_p = _f64(gen_cap)
    gcost, gcost_p = _f64(gen_cost)

    tot_cost = ctypes.c_double(0.0)
    lam = ctypes.c_double(0.0)
    num_cuts = ctypes.c_int(0)
    num_pivots = ctypes.c_int(0)
    gen_dispatch = np.zeros(n_gens, dtype=np.float64)
    load_shed = np.zeros(n_buses, dtype=np.float64)
    lmp = np.zeros(n_buses, dtype=np.float64)
    line_flow = np.zeros(n_lines, dtype=np.float64)
    line_shadow = np.zeros(n_lines, dtype=np.float64)

    rc = _LIB.nodex_solve_sced(
        n_buses,
        n_lines,
        n_gens,
        fb_p,
        tb_p,
        b_p,
        fm_p,
        int(outage_line),
        dem_p,
        gb_p,
        gc_p,
        gcost_p,
        float(voll_cost),
        ctypes.byref(tot_cost),
        ctypes.byref(lam),
        gen_dispatch.ctypes.data_as(_F64_PTR),
        load_shed.ctypes.data_as(_F64_PTR),
        lmp.ctypes.data_as(_F64_PTR),
        line_flow.ctypes.data_as(_F64_PTR),
        line_shadow.ctypes.data_as(_F64_PTR),
        ctypes.byref(num_cuts),
        ctypes.byref(num_pivots),
    )
    if rc != 0:
        raise RuntimeError(f"nodex_solve_sced failed with status {rc}")

    return NativeScedOutput(
        total_cost=tot_cost.value,
        system_lambda=lam.value,
        gen_dispatch=gen_dispatch,
        load_shed=load_shed,
        lmp=lmp,
        line_flow=line_flow,
        line_shadow_price=line_shadow,
        num_cuts=num_cuts.value,
        num_pivots=num_pivots.value,
    )


def solve_sced_batch_native(
    ptdf: np.ndarray,
    fmax: np.ndarray,
    outage_line: int,
    demands: np.ndarray,
    gen_bus: np.ndarray,
    gen_caps: np.ndarray,
    gen_costs: np.ndarray,
    voll_cost: float = 5000.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    n_lines, n_buses = ptdf.shape
    batch_size = demands.shape[0]
    n_gens = len(gen_bus)

    pt, pt_p = _f64(ptdf)
    fm, fm_p = _f64(fmax)
    dm, dm_p = _f64(demands)
    gb, gb_p = _i32(gen_bus)
    gc, gc_p = _f64(gen_caps)
    gcost, gcost_p = _f64(gen_costs)

    costs = np.zeros(batch_size, dtype=np.float64)
    lmps = np.zeros((batch_size, n_buses), dtype=np.float64)
    flows = np.zeros((batch_size, n_lines), dtype=np.float64)
    shadows = np.zeros((batch_size, n_lines), dtype=np.float64)

    rc = _LIB.nodex_solve_sced_batch(
        n_buses,
        n_lines,
        n_gens,
        pt_p,
        fm_p,
        int(outage_line),
        batch_size,
        dm_p,
        gb_p,
        gc_p,
        gcost_p,
        float(voll_cost),
        costs.ctypes.data_as(_F64_PTR),
        lmps.ctypes.data_as(_F64_PTR),
        flows.ctypes.data_as(_F64_PTR),
        shadows.ctypes.data_as(_F64_PTR),
    )
    if rc != 0:
        raise RuntimeError(f"nodex_solve_sced_batch failed with status {rc}")
    return costs, lmps, flows, shadows


def price_ftr_mc_native(
    n_buses: int,
    from_bus: np.ndarray,
    to_bus: np.ndarray,
    susceptance: np.ndarray,
    fmax: np.ndarray,
    base_demand: np.ndarray,
    gen_bus: np.ndarray,
    gen_cap: np.ndarray,
    gen_cost: np.ndarray,
    gen_type: np.ndarray,
    gen_for: np.ndarray,
    line_outage_prob: np.ndarray,
    corr_chol: np.ndarray,
    base_load_mult: float,
    base_wind_mult: float,
    base_solar_mult: float,
    base_gas_mult: float,
    heat_outage_alpha: float,
    voll_cost: float,
    path_src: np.ndarray,
    path_sink: np.ndarray,
    n_scenarios: int,
    seed: int,
    n_threads: int = 0,
) -> tuple[np.ndarray, float]:
    n_lines = len(from_bus)
    n_gens = len(gen_bus)
    n_paths = len(path_src)

    fb, fb_p = _i32(from_bus)
    tb, tb_p = _i32(to_bus)
    b, b_p = _f64(susceptance)
    fm, fm_p = _f64(fmax)
    bd, bd_p = _f64(base_demand)
    gb, gb_p = _i32(gen_bus)
    gc, gc_p = _f64(gen_cap)
    gcost, gcost_p = _f64(gen_cost)
    gt, gt_p = _i32(gen_type)
    gf, gf_p = _f64(gen_for)
    lop, lop_p = _f64(line_outage_prob)
    chol, chol_p = _f64(corr_chol)
    ps, ps_p = _i32(path_src)
    pk, pk_p = _i32(path_sink)

    payoffs = np.zeros((n_scenarios, n_paths), dtype=np.float64)
    elapsed_us = ctypes.c_double(0.0)

    rc = _LIB.nodex_run_ftr_mc(
        n_buses,
        n_lines,
        n_gens,
        fb_p,
        tb_p,
        b_p,
        fm_p,
        bd_p,
        gb_p,
        gc_p,
        gcost_p,
        gt_p,
        gf_p,
        lop_p,
        chol_p,
        float(base_load_mult),
        float(base_wind_mult),
        float(base_solar_mult),
        float(base_gas_mult),
        float(heat_outage_alpha),
        float(voll_cost),
        n_paths,
        ps_p,
        pk_p,
        int(n_scenarios),
        int(seed),
        int(n_threads),
        payoffs.ctypes.data_as(_F64_PTR),
        ctypes.byref(elapsed_us),
    )
    if rc != 0:
        raise RuntimeError(f"nodex_run_ftr_mc failed with status {rc}")
    return payoffs, elapsed_us.value


def solve_bess_bellman_native(
    rt_price: np.ndarray,
    as_price: np.ndarray,
    as_deploy_frac: np.ndarray,
    trans_prob: np.ndarray,
    n_soc_grid: int = 181,
    n_action_steps: int = 81,
    n_reserve_steps: int = 5,
    e_min: float = 10.0,
    e_max: float = 190.0,
    p_max: float = 100.0,
    eta_c: float = 0.94,
    eta_d: float = 0.94,
    deg_linear: float = 2.50,
    deg_quad: float = 1.25,
    terminal_price: float = 45.0,
    discount: float = 1.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
    n_hours, n_regimes = rt_price.shape
    rt_p, rt_ptr = _f64(rt_price)
    as_p, as_ptr = _f64(as_price)
    df_p, df_ptr = _f64(as_deploy_frac)
    tr_p, tr_ptr = _f64(trans_prob)

    value_table = np.zeros((n_hours + 1, n_regimes, n_soc_grid), dtype=np.float64)
    shadow_price = np.zeros((n_hours, n_regimes, n_soc_grid), dtype=np.float64)
    opt_power = np.zeros((n_hours, n_regimes, n_soc_grid), dtype=np.float64)
    opt_reserve = np.zeros((n_hours, n_regimes, n_soc_grid), dtype=np.float64)
    elapsed_us = ctypes.c_double(0.0)

    rc = _LIB.nodex_solve_bess_bellman(
        n_hours,
        n_regimes,
        n_soc_grid,
        n_action_steps,
        n_reserve_steps,
        float(e_min),
        float(e_max),
        float(p_max),
        float(eta_c),
        float(eta_d),
        float(deg_linear),
        float(deg_quad),
        float(terminal_price),
        float(discount),
        rt_ptr,
        as_ptr,
        df_ptr,
        tr_ptr,
        value_table.ctypes.data_as(_F64_PTR),
        shadow_price.ctypes.data_as(_F64_PTR),
        opt_power.ctypes.data_as(_F64_PTR),
        opt_reserve.ctypes.data_as(_F64_PTR),
        ctypes.byref(elapsed_us),
    )
    if rc != 0:
        raise RuntimeError(f"nodex_solve_bess_bellman failed with status {rc}")
    return value_table, shadow_price, opt_power, opt_reserve, elapsed_us.value
