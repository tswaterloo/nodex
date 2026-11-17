#pragma once

#include "nodex/grid_physics.hpp"
#include <cstdint>

namespace nodex {

struct FtrMcParams {
    int n_gens = 0;
    const double* base_demand = nullptr;       // [n_buses]
    const int* gen_bus = nullptr;              // [n_gens]
    const double* gen_cap = nullptr;           // [n_gens]
    const double* gen_cost = nullptr;          // [n_gens]
    const int* gen_type = nullptr;             // [n_gens]: 0=base/nuc, 1=wind, 2=solar, 3=gas
    const double* gen_for = nullptr;           // [n_gens]: forced outage rate
    const double* line_outage_prob = nullptr;  // [n_lines]
    const double* corr_chol = nullptr;         // [16] 4x4 row-major Cholesky factor
    double base_load_mult = 1.0;
    double base_wind_mult = 1.0;
    double base_solar_mult = 1.0;
    double base_gas_mult = 1.0;
    double heat_outage_alpha = 2.5;
    double voll_cost = 5000.0;
};

// Runs deterministic multi-threaded N-1 contingency FTR Monte Carlo simulation.
// Each scenario s derives an independent xoshiro256++ stream from (seed, s),
// guaranteeing bit-for-bit identical payoffs regardless of n_threads.
// out_payoffs must have length n_scenarios * n_paths.
void run_ftr_monte_carlo(
    const GridTopology& topo,
    const FtrMcParams& params,
    int n_paths,
    const int* path_src,
    const int* path_sink,
    int n_scenarios,
    uint64_t seed,
    int n_threads,
    double* out_payoffs);

}  // namespace nodex
