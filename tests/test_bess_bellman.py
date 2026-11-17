"""Tests BESS Stochastic Bellman DP monotonicity, negative-price headroom, bounds, and Oracle dominance."""

from __future__ import annotations

import unittest
import numpy as np

from nodex.market_simulator import simulate_market_history
from nodex.native import solve_bess_bellman_native
from nodex.network import build_ercot_24bus
from nodex.strategies.bess_tolling import (
    AS_DEPLOY_FRAC,
    E_MAX,
    E_MIN,
    ETA_C,
    ETA_D,
    P_MAX,
    run_bess_walkforward,
)


class TestBessBellman(unittest.TestCase):
    def _make_transitions(self) -> np.ndarray:
        trans = np.zeros((24, 4, 4), dtype=np.float64)
        for t in range(24):
            trans[t] = np.full((4, 4), 0.12)
            np.fill_diagonal(trans[t], 0.64)
        return trans

    def test_nonnegative_price_monotonicity_and_feasibility(self) -> None:
        rt_p = np.zeros((24, 4), dtype=np.float64)
        as_p = np.zeros((24, 4), dtype=np.float64)
        for t in range(24):
            ramp = 1.0 + 0.6 * np.exp(-0.5 * ((t - 17.0) / 2.5) ** 2)
            rt_p[t] = [10.0, 30.0 * ramp, 85.0 * ramp, 450.0 * ramp]
            as_p[t] = [8.0, 14.0 * ramp, 38.0 * ramp, 140.0 * ramp]

        vt, sp, op, or_r, _ = solve_bess_bellman_native(
            rt_p, as_p, AS_DEPLOY_FRAC, self._make_transitions(),
            181, 81, 5, E_MIN, E_MAX, P_MAX, ETA_C, ETA_D, 2.5, 1.25, 42.0, 1.0
        )

        # Value function monotonically non-decreasing in SoC when all prices >= 0
        dv = np.diff(vt, axis=2)
        self.assertGreaterEqual(float(np.min(dv)), -1e-9)
        self.assertGreaterEqual(float(np.min(sp)), -1e-9)

        # Physical power, reserve, and SoC transition bounds across all grid nodes
        soc_grid = np.linspace(E_MIN, E_MAX, 181)
        pc = np.maximum(0.0, -op)
        pd = np.maximum(0.0, op)
        self.assertLessEqual(float(np.max(pd + or_r)), P_MAX + 1e-9)
        for s in range(4):
            e_next = soc_grid[None, :] + ETA_C * pc[:, s, :] - (pd[:, s, :] + AS_DEPLOY_FRAC[s] * or_r[:, s, :]) / ETA_D
            self.assertGreaterEqual(float(np.min(e_next)), E_MIN - 1e-7)
            self.assertLessEqual(float(np.max(e_next)), E_MAX + 1e-7)

    def test_negative_curtailment_headroom_option_value(self) -> None:
        rt_p = np.zeros((24, 4), dtype=np.float64)
        as_p = np.zeros((24, 4), dtype=np.float64)
        for t in range(24):
            ramp = 1.0 + 0.6 * np.exp(-0.5 * ((t - 17.0) / 2.5) ** 2)
            rt_p[t] = [-15.0, 30.0 * ramp, 85.0 * ramp, 450.0 * ramp]
            as_p[t] = [8.0, 14.0 * ramp, 38.0 * ramp, 140.0 * ramp]

        vt, sp, _, _, _ = solve_bess_bellman_native(
            rt_p, as_p, AS_DEPLOY_FRAC, self._make_transitions(),
            181, 81, 5, E_MIN, E_MAX, P_MAX, ETA_C, ETA_D, 2.5, 1.25, 42.0, 1.0
        )

        # Under -$15/MWh curtailment, empty headroom near E_MAX holds strictly negative dV/dE
        dv_per_mwh = np.diff(vt, axis=2) / ((E_MAX - E_MIN) / 180.0)
        self.assertGreaterEqual(float(np.min(dv_per_mwh)), (np.min(rt_p) + 2.50) / ETA_C - 0.5)
        self.assertLess(float(sp[23, 0, -1]), -5.0)

    def test_walkforward_oracle_dominance_and_ranking(self) -> None:
        grid = build_ercot_24bus()
        hist = simulate_market_history(grid, n_days=120, seed=777)
        res = run_bess_walkforward(hist, oos_start_day=60)

        # Every single day must satisfy Bellman <= Oracle and Heuristic <= Oracle
        self.assertLessEqual(float(np.max(res.bellman_daily_pnl - res.oracle_daily_pnl)), 0.05)
        self.assertLessEqual(float(np.max(res.heuristic_daily_pnl - res.oracle_daily_pnl)), 0.05)

        # Stochastic Bellman DP must outperform Heuristic and Deterministic Forecast LP
        self.assertGreater(res.bellman_total_pnl, res.det_lp_total_pnl)
        self.assertGreater(res.det_lp_total_pnl, res.heuristic_total_pnl)


if __name__ == "__main__":
    unittest.main()
