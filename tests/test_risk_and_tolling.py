"""Tests Desk Power Greeks convexity, Duration Tolling monotonicity, and NYISO empirical runner."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
import numpy as np

from nodex.iso_connector import analyze_nyiso_pair, ensure_empirical_nyiso_snapshot
from nodex.market_simulator import simulate_market_history
from nodex.network import build_ercot_24bus
from nodex.risk_greeks import compute_desk_power_greeks
from nodex.strategies.bess_tolling import AS_DEPLOY_FRAC, _calibrate_markov_model, compute_duration_tolling_curve


class TestRiskAndTolling(unittest.TestCase):
    def test_power_greeks_positive_convexity_and_n1_jumps(self) -> None:
        grid = build_ercot_24bus()
        hist = simulate_market_history(grid, n_days=90, seed=1337)
        ftr_weights = np.array([20.0, 20.0, 25.0, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float64)
        dummy_pnl = np.random.default_rng(1).normal(5000.0, 12000.0, size=30)

        greeks = compute_desk_power_greeks(grid, hist, ftr_weights, dummy_pnl, oos_start_day=60)
        # Merit-order generation supply stack is convex -> positive Load Gamma
        self.assertGreater(greeks.load_gamma_100mw2, 0.0)
        self.assertGreater(greeks.gas_delta_per_mmbtu, 0.0)
        self.assertGreater(len(greeks.n1_jump_table), 5)

    def test_duration_tolling_monotonicity_and_diminishing_returns(self) -> None:
        grid = build_ercot_24bus()
        hist = simulate_market_history(grid, n_days=80, seed=555)
        rt_mat, as_mat, trans_mat, _ = _calibrate_markov_model(
            hist.rt_lmp[:, 15], hist.as_price, hist.hours
        )
        curve = compute_duration_tolling_curve(rt_mat, as_mat, trans_mat, 42.0)
        self.assertEqual(len(curve), 3)
        t1, t2, t4 = curve[0]["fair_toll_kw_month"], curve[1]["fair_toll_kw_month"], curve[2]["fair_toll_kw_month"]
        self.assertGreater(t4, t2)
        self.assertGreater(t2, t1)
        self.assertGreater(t1, 0.0)
        # Diminishing marginal $/kWh-yr across longer storage durations
        self.assertGreater(
            curve[0]["marginal_annual_dollar_per_kwh"],
            curve[2]["marginal_annual_dollar_per_kwh"],
        )

    def test_nyiso_empirical_30d_backtest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            da_p, rt_p = ensure_empirical_nyiso_snapshot(Path(tmp))
            summary = analyze_nyiso_pair(da_p, rt_p)
            self.assertEqual(summary.n_intervals, 720)
            self.assertGreater(summary.west_to_nyc_da_spread, 10.0)
            self.assertGreater(summary.nyc_bess_net_pnl, 0.0)


if __name__ == "__main__":
    unittest.main()
