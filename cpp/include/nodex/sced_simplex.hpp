#pragma once

#include "nodex/grid_physics.hpp"
#include <array>

namespace nodex {

struct ScedResult {
    int status = 0;  // 0 = optimal, 1 = numerical/infeasible, 2 = invalid input
    int num_cuts = 0;
    int num_pivots = 0;
    double total_cost = 0.0;
    double system_lambda = 0.0;
    std::array<double, MAX_GENS> gen_dispatch{};
    std::array<double, MAX_BUSES> load_shed{};
    std::array<double, MAX_BUSES> lmp{};
    std::array<double, MAX_LINES> line_flow{};
    std::array<double, MAX_LINES> line_shadow_price{};  // mu+ - mu- ($/MW)
};

// Solves exact DC-OPF SCED using an uncongested merit-order fast path and
// zero-allocation lazy-cut bounded-variable dual simplex with exact dual LMP recovery.
void solve_sced_with_ptdf(
    int n_buses,
    int n_lines,
    int n_gens,
    const double* ptdf,       // [n_lines * n_buses]
    const double* fmax,       // [n_lines]
    int outage_line,          // -1 for N-0 base case, or line index in [0, n_lines)
    const double* demand,     // [n_buses]
    const int* gen_bus,       // [n_gens]
    const double* gen_cap,    // [n_gens]
    const double* gen_cost,   // [n_gens]
    double voll_cost,
    ScedResult& res);

// Convenience wrapper that selects N-0 or Woodbury N-1 post-contingency PTDF automatically.
void solve_sced(
    const GridTopology& topo,
    int n_gens,
    int outage_line,
    const double* demand,
    const int* gen_bus,
    const double* gen_cap,
    const double* gen_cost,
    double voll_cost,
    ScedResult& res);

}  // namespace nodex
