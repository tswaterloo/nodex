"""Tests zero look-ahead leakage across all 3 trading sleeves & C++20 multi-thread determinism."""

from __future__ import annotations

import copy
import unittest
import numpy as np

from nodex.market_simulator import simulate_market_history
from nodex.native import price_ftr_mc_native
from nodex.network import build_ercot_24bus
from nodex.strategies.bess_tolling import run_bess_walkforward
from nodex.strategies.dart_virtuals import run_dart_walkforward
from nodex.strategies.ftr_portfolio import run_ftr_walkforward


class TestWalkforwardNoLeakage(unittest.TestCase):
    def test_strict_causal_cutoff_all_sleeves(self) -> None:
        grid = build_ercot_24bus()
        hist_clean = simulate_market_history(grid, n_days=100, seed=4242)
        hist_future_corrupt = copy.deepcopy(hist_clean)

        # Corrupt all future prices, loads, and outages for days 80..99
        h_cut = 80 * 24
        hist_future_corrupt.da_lmp[h_cut:] *= 10.0
        hist_future_corrupt.rt_lmp[h_cut:] *= 10.0
        hist_future_corrupt.as_price[h_cut:] *= 10.0
        hist_future_corrupt.da_demand[h_cut:] *= 2.0
        hist_future_corrupt.rt_outage_line[h_cut:] = 33

        ftr_a = run_ftr_walkforward(grid, hist_clean, oos_start_day=60, scenarios_per_block=1500)
        ftr_b = run_ftr_walkforward(grid, hist_future_corrupt, oos_start_day=60, scenarios_per_block=1500)
        self.assertEqual(float(np.max(np.abs(ftr_a.structural_daily_pnl[:20] - ftr_b.structural_daily_pnl[:20]))), 0.0)
        self.assertEqual(float(np.max(np.abs(ftr_a.naive_daily_pnl[:20] - ftr_b.naive_daily_pnl[:20]))), 0.0)

        dart_a = run_dart_walkforward(grid, hist_clean, oos_start_day=60)
        dart_b = run_dart_walkforward(grid, hist_future_corrupt, oos_start_day=60)
        self.assertEqual(float(np.max(np.abs(dart_a.daily_pnl[:20] - dart_b.daily_pnl[:20]))), 0.0)

        bess_a = run_bess_walkforward(hist_clean, oos_start_day=60)
        bess_b = run_bess_walkforward(hist_future_corrupt, oos_start_day=60)
        self.assertEqual(float(np.max(np.abs(bess_a.bellman_daily_pnl[:20] - bess_b.bellman_daily_pnl[:20]))), 0.0)
        self.assertEqual(float(np.max(np.abs(bess_a.bellman_net_daily_pnl[:20] - bess_b.bellman_net_daily_pnl[:20]))), 0.0)
        self.assertEqual(float(np.max(np.abs(bess_a.det_lp_daily_pnl[:20] - bess_b.det_lp_daily_pnl[:20]))), 0.0)

    def test_parallel_cpp_mc_determinism(self) -> None:
        grid = build_ercot_24bus()
        chol = np.eye(4, dtype=np.float64)
        p_src = np.array([0, 9, 21], dtype=np.int32)
        p_sink = np.array([15, 15, 15], dtype=np.int32)

        pay_1, _ = price_ftr_mc_native(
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
            grid.gen_for,
            grid.line_outage_prob,
            chol,
            1.1,
            0.5,
            0.7,
            1.0,
            2.5,
            5000.0,
            p_src,
            p_sink,
            4000,
            20261117,
            n_threads=1,
        )
        pay_8, _ = price_ftr_mc_native(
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
            grid.gen_for,
            grid.line_outage_prob,
            chol,
            1.1,
            0.5,
            0.7,
            1.0,
            2.5,
            5000.0,
            p_src,
            p_sink,
            4000,
            20261117,
            n_threads=8,
        )
        self.assertEqual(float(np.max(np.abs(pay_1 - pay_8))), 0.0)


if __name__ == "__main__":
    unittest.main()
