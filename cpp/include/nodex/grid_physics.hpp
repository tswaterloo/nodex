#pragma once

#include <array>
#include <cstddef>

namespace nodex {

constexpr int MAX_BUSES = 64;
constexpr int MAX_LINES = 128;
constexpr int MAX_GENS = 96;
constexpr int MAX_BASE_VARS = MAX_GENS + MAX_BUSES;  // 160
constexpr int MAX_CUTS = 96;
constexpr int MAX_TOT_VARS = MAX_BASE_VARS + MAX_CUTS;  // 256

struct GridTopology {
    int n_buses = 0;
    int n_lines = 0;
    std::array<int, MAX_LINES> from_bus{};
    std::array<int, MAX_LINES> to_bus{};
    std::array<double, MAX_LINES> susceptance{};
    std::array<double, MAX_LINES> fmax{};
    std::array<int, MAX_LINES> is_bridge{};
    // Row-major [l * n_buses + i]
    std::array<double, MAX_LINES * MAX_BUSES> ptdf{};
    // Row-major [l * n_lines + k]: sensitivity of line l flow to tripping line k
    std::array<double, MAX_LINES * MAX_LINES> lodf{};
};

// Computes reduced nodal susceptance inverse, exact DC PTDF matrix, and exact
// Sherman-Morrison-Woodbury Line Outage Distribution Factors (LODF).
// Returns false if dimensions exceed compile-time bounds or graph is disconnected.
bool compute_grid_topology(
    int n_buses,
    int n_lines,
    const int* from_bus,
    const int* to_bus,
    const double* susceptance,
    const double* fmax,
    GridTopology& out);

// Populates post-contingency PTDF' [n_lines * n_buses] for a single N-1 outage.
// If outage_line < 0 or outaged line is a bridge, copies base PTDF verbatim.
void compute_post_outage_ptdf(
    const GridTopology& topo,
    int outage_line,
    double* out_ptdf);

}  // namespace nodex
