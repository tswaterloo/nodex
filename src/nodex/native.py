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

def _i32(arr: np.ndarray, size: int) -> tuple[np.ndarray, ctypes.POINTER(ctypes.c_int32)]:
    a = np.ascontiguousarray(arr, dtype=np.int32)
    if a.shape != (size,):
        raise ValueError(f"Expected {size} integer entries, got shape {a.shape}")
    return a, a.ctypes.data_as(_I32_PTR)


def _f64(arr: np.ndarray, size: int) -> tuple[np.ndarray, ctypes.POINTER(ctypes.c_double)]:
    a = np.ascontiguousarray(arr, dtype=np.float64)
    if a.shape != (size,) or not np.isfinite(a).all():
        raise ValueError(f"Expected {size} finite numeric entries")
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
    fb, fb_p = _i32(from_bus, n_lines)
    tb, tb_p = _i32(to_bus, n_lines)
    b, b_p = _f64(susceptance, n_lines)
    fm, fm_p = _f64(fmax, n_lines)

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
    fb, fb_p = _i32(from_bus, n_lines)
    tb, tb_p = _i32(to_bus, n_lines)
    b, b_p = _f64(susceptance, n_lines)
    fm, fm_p = _f64(fmax, n_lines)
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
    fb, fb_p = _i32(from_bus, n_lines)
    tb, tb_p = _i32(to_bus, n_lines)
    b, b_p = _f64(susceptance, n_lines)
    fm, fm_p = _f64(fmax, n_lines)
    dem, dem_p = _f64(demand, n_buses)
    gb, gb_p = _i32(gen_bus, n_gens)
    gc, gc_p = _f64(gen_cap, n_gens)
    gcost, gcost_p = _f64(gen_cost, n_gens)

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
