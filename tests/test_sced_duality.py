"""Tests exact primal/dual agreement between C++20 Lazy-Cut Dual Simplex and SciPy HiGHS + Envelope Theorem."""

from __future__ import annotations

import unittest
import numpy as np

from nodex.network import GEN_TYPE_GAS, GEN_TYPE_SOLAR, GEN_TYPE_WIND, build_ercot_24bus
from nodex.sced_solver import solve_sced_fast, solve_sced_highs


class TestScedDuality(unittest.TestCase):
    def setUp(self) -> None:
        self.grid = build_ercot_24bus()

    def test_50_stressed_states_match_highs(self) -> None:
        rng = np.random.default_rng(101)
        non_bridge = [k for k in range(self.grid.n_lines) if not self.grid.is_bridge[k]]

        for trial in range(50):
            load_scale = rng.uniform(0.55, 1.48)
            demand = self.grid.base_demand * load_scale * rng.uniform(0.85, 1.15, size=self.grid.n_buses)
            gen_cap = self.grid.gen_cap.copy()
            wind_cf = rng.uniform(0.0, 1.0)
            solar_cf = rng.uniform(0.0, 1.0)
            gen_cap[self.grid.gen_type == GEN_TYPE_WIND] *= wind_cf
            gen_cap[self.grid.gen_type == GEN_TYPE_SOLAR] *= solar_cf
            # Random forced outages
            out_mask = rng.random(self.grid.n_gens) < 0.08
            gen_cap[out_mask] = 0.0

            gen_cost = self.grid.gen_cost.copy()
            gen_cost[self.grid.gen_type == GEN_TYPE_GAS] *= rng.uniform(0.65, 2.2)
            # Continuous perturbation guarantees unique non-degenerate dual basis
            gen_cost += rng.uniform(1e-4, 5e-4, size=self.grid.n_gens)

            outage_line = -1 if trial % 2 == 0 else int(rng.choice(non_bridge))

            ref = solve_sced_highs(self.grid, demand, gen_cap, gen_cost, outage_line=outage_line)
            cpp = solve_sced_fast(self.grid, demand, gen_cap, gen_cost, outage_line=outage_line)

            self.assertLess(abs(ref.total_cost - cpp.total_cost), 1e-5, f"Trial {trial} objective mismatch")
            self.assertLess(float(np.max(np.abs(ref.lmp - cpp.lmp))), 1e-6, f"Trial {trial} LMP mismatch")
            self.assertLess(
                float(np.max(np.abs(ref.line_flow - cpp.line_flow))), 1e-6, f"Trial {trial} flow mismatch"
            )

    def test_envelope_theorem_lmp_derivative(self) -> None:
        demand = self.grid.base_demand * 1.18
        gen_cap = self.grid.gen_cap.copy()
        gen_cost = self.grid.gen_cost.copy()
        res0 = solve_sced_fast(self.grid, demand, gen_cap, gen_cost, outage_line=33)

        eps = 1e-3
        for bus in [0, 6, 9, 14, 15, 21]:
            d_plus = demand.copy()
            d_plus[bus] += eps
            d_minus = demand.copy()
            d_minus[bus] -= eps
            rp = solve_sced_fast(self.grid, d_plus, gen_cap, gen_cost, outage_line=33)
            rm = solve_sced_fast(self.grid, d_minus, gen_cap, gen_cost, outage_line=33)
            fd_lmp = (rp.total_cost - rm.total_cost) / (2.0 * eps)
            self.assertLess(abs(fd_lmp - res0.lmp[bus]), 1e-4, f"Envelope theorem failed on bus {bus}")


if __name__ == "__main__":
    unittest.main()
