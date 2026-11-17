"""Tests physical DC-OPF invariants: KCL balance, slack-bus invariance, and exact Woodbury N-1 LODFs."""

from __future__ import annotations

import unittest
import numpy as np

from nodex.native import compute_network_matrices, compute_post_outage_ptdf
from nodex.network import build_ercot_24bus


def _compute_ptdf_with_slack(
    n_buses: int,
    from_bus: np.ndarray,
    to_bus: np.ndarray,
    susceptance: np.ndarray,
    slack_bus: int,
) -> np.ndarray:
    n_lines = len(from_bus)
    A = np.zeros((n_lines, n_buses), dtype=np.float64)
    A[np.arange(n_lines), from_bus] = 1.0
    A[np.arange(n_lines), to_bus] = -1.0
    B = A.T @ np.diag(susceptance) @ A
    keep = [i for i in range(n_buses) if i != slack_bus]
    X = np.zeros((n_buses, n_buses), dtype=np.float64)
    X[np.ix_(keep, keep)] = np.linalg.inv(B[np.ix_(keep, keep)])
    return np.diag(susceptance) @ A @ X


class TestPhysicsInvariants(unittest.TestCase):
    def setUp(self) -> None:
        self.grid = build_ercot_24bus()

    def test_slack_bus_invariance(self) -> None:
        ptdf_0 = self.grid.ptdf
        ptdf_14 = _compute_ptdf_with_slack(
            self.grid.n_buses,
            self.grid.from_bus,
            self.grid.to_bus,
            self.grid.susceptance,
            slack_bus=14,
        )
        rng = np.random.default_rng(7)
        for _ in range(25):
            raw = rng.normal(0.0, 120.0, size=self.grid.n_buses)
            p = raw - np.mean(raw)  # balanced net injection: sum(p) == 0
            f0 = ptdf_0 @ p
            f14 = ptdf_14 @ p
            self.assertLess(float(np.max(np.abs(f0 - f14))), 1e-10)

            # Verify KCL flow balance at every bus: A^T f == p
            A = np.zeros((self.grid.n_lines, self.grid.n_buses), dtype=np.float64)
            A[np.arange(self.grid.n_lines), self.grid.from_bus] = 1.0
            A[np.arange(self.grid.n_lines), self.grid.to_bus] = -1.0
            kcl_err = float(np.max(np.abs(A.T @ f0 - p)))
            self.assertLess(kcl_err, 1e-10)

    def test_exact_woodbury_n1_lodf(self) -> None:
        rng = np.random.default_rng(19)
        raw = rng.normal(0.0, 90.0, size=self.grid.n_buses)
        p = raw - np.mean(raw)
        f_base = self.grid.ptdf @ p

        tested = 0
        for k in range(self.grid.n_lines):
            if self.grid.is_bridge[k]:
                continue
            tested += 1
            # 1. Analytical Woodbury LODF flow prediction
            f_lodf = f_base + self.grid.lodf[:, k] * f_base[k]
            f_lodf[k] = 0.0

            # 2. C++ post-outage PTDF matrix
            ptdf_k = compute_post_outage_ptdf(
                self.grid.n_buses,
                self.grid.from_bus,
                self.grid.to_bus,
                self.grid.susceptance,
                self.grid.fmax,
                k,
            )
            f_cpp_k = ptdf_k @ p

            # 3. Direct rebuild from scratch with line k removed from incidence graph
            mask = np.ones(self.grid.n_lines, dtype=bool)
            mask[k] = False
            ptdf_sub, _, _ = compute_network_matrices(
                self.grid.n_buses,
                self.grid.from_bus[mask],
                self.grid.to_bus[mask],
                self.grid.susceptance[mask],
                self.grid.fmax[mask],
            )
            f_scratch = ptdf_sub @ p

            self.assertLess(float(np.max(np.abs(f_lodf - f_cpp_k))), 1e-10)
            self.assertLess(float(np.max(np.abs(f_lodf[mask] - f_scratch))), 1e-10)

        self.assertGreater(tested, 30)


if __name__ == "__main__":
    unittest.main()
