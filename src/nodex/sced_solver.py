"""SciPy HiGHS Reference DC-OPF Solver and Native C++20 SCED Interface."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np
from scipy.optimize import linprog

from nodex.native import NativeScedOutput, compute_post_outage_ptdf, solve_sced_native
from nodex.network import GridSpec


@dataclass
class ReferenceScedResult:
    total_cost: float
    system_lambda: float
    gen_dispatch: np.ndarray
    load_shed: np.ndarray
    lmp: np.ndarray
    line_flow: np.ndarray
    line_shadow_price: np.ndarray


def solve_sced_highs(
    grid: GridSpec,
    demand: np.ndarray,
    gen_cap: np.ndarray,
    gen_cost: np.ndarray,
    outage_line: int = -1,
    voll_cost: float = 5000.0,
) -> ReferenceScedResult:
    """Reference LP DC-OPF solved with SciPy HiGHS for exact primal/dual cross-verification."""
    N = grid.n_buses
    G = len(gen_cap)
    L = grid.n_lines
    K = G + N

    if outage_line >= 0:
        eff_ptdf = compute_post_outage_ptdf(
            N, grid.from_bus, grid.to_bus, grid.susceptance, grid.fmax, outage_line
        )
    else:
        eff_ptdf = grid.ptdf

    bus_of = np.concatenate([grid.gen_bus[:G], np.arange(N, dtype=np.int32)])
    shed_caps = np.maximum(0.0, demand)
    u = np.concatenate([np.maximum(0.0, gen_cap), shed_caps])
    shed_costs = voll_cost + 1e-6 * np.arange(N, dtype=np.float64)
    c = np.concatenate([gen_cost[:G], shed_costs])

    M = np.zeros((N, K), dtype=np.float64)
    M[bus_of, np.arange(K)] = 1.0
    PM = eff_ptdf @ M
    ptdf_d = eff_ptdf @ demand

    A_ub = np.vstack([PM, -PM])
    b_ub = np.concatenate([grid.fmax + ptdf_d, grid.fmax - ptdf_d])
    A_eq = np.ones((1, K), dtype=np.float64)
    b_eq = np.array([float(np.sum(demand))], dtype=np.float64)
    bounds = [(0.0, float(ub)) for ub in u]

    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    if not res.success:
        raise RuntimeError(f"HiGHS SCED failed: {res.message}")

    x = res.x
    net_inj = M @ x - demand
    flows = eff_ptdf @ net_inj
    if outage_line >= 0:
        flows[outage_line] = 0.0

    # SciPy HiGHS returns eqlin.marginals = [+lambda] and ineqlin.marginals = [-mu+, -mu-]
    lam = float(res.eqlin.marginals[0])
    ub_p = res.ineqlin.marginals[:L]
    ub_n = res.ineqlin.marginals[L:]
    # mu_net = mu+ - mu- = -(ub_p - ub_n)
    line_shadow = -(ub_p - ub_n)
    lmp = lam - eff_ptdf.T @ line_shadow

    return ReferenceScedResult(
        total_cost=float(res.fun),
        system_lambda=lam,
        gen_dispatch=x[:G].copy(),
        load_shed=x[G:].copy(),
        lmp=lmp,
        line_flow=flows,
        line_shadow_price=line_shadow,
    )


def solve_sced_fast(
    grid: GridSpec,
    demand: np.ndarray,
    gen_cap: np.ndarray,
    gen_cost: np.ndarray,
    outage_line: int = -1,
    voll_cost: float = 5000.0,
) -> NativeScedOutput:
    return solve_sced_native(
        grid.n_buses,
        grid.from_bus,
        grid.to_bus,
        grid.susceptance,
        grid.fmax,
        outage_line,
        demand,
        grid.gen_bus,
        gen_cap,
        gen_cost,
        voll_cost,
    )
