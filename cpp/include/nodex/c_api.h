#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

// Computes DC PTDF [n_lines * n_buses], N-1 LODF [n_lines * n_lines], and is_bridge [n_lines].
// Returns 0 on success, non-zero on invalid/disconnected graph.
int nodex_compute_topology(
    int n_buses,
    int n_lines,
    const int* from_bus,
    const int* to_bus,
    const double* susceptance,
    const double* fmax,
    double* out_ptdf,
    double* out_lodf,
    int* out_is_bridge);

// Computes post-contingency PTDF' [n_lines * n_buses] for outage_line (-1 for base N-0).
int nodex_post_outage_ptdf(
    int n_buses,
    int n_lines,
    const int* from_bus,
    const int* to_bus,
    const double* susceptance,
    const double* fmax,
    int outage_line,
    double* out_ptdf);

// Solves single DC-OPF SCED via zero-allocation lazy-cut bounded dual simplex.
// Returns 0 on optimal, non-zero otherwise.
int nodex_solve_sced(
    int n_buses,
    int n_lines,
    int n_gens,
    const int* from_bus,
    const int* to_bus,
    const double* susceptance,
    const double* fmax,
    int outage_line,
    const double* demand,
    const int* gen_bus,
    const double* gen_cap,
    const double* gen_cost,
    double voll_cost,
    double* out_total_cost,
    double* out_lambda,
    double* out_gen_dispatch,
    double* out_load_shed,
    double* out_lmp,
    double* out_line_flow,
    double* out_line_shadow,
    int* out_num_cuts,
    int* out_num_pivots);

// Solves a batch of M SCED problems using precomputed PTDF (or post-contingency PTDF),
// returning LMP matrix [M * n_buses] and line shadow prices [M * n_lines] if non-null.
int nodex_solve_sced_batch(
    int n_buses,
    int n_lines,
    int n_gens,
    const double* ptdf,
    const double* fmax,
    int outage_line,
    int batch_size,
    const double* demands,   // [batch_size * n_buses]
    const int* gen_bus,
    const double* gen_caps,  // [batch_size * n_gens]
    const double* gen_costs, // [batch_size * n_gens]
    double voll_cost,
    double* out_costs,       // [batch_size]
    double* out_lmps,        // [batch_size * n_buses]
    double* out_flows,       // [batch_size * n_lines] (nullable)
    double* out_shadows);    // [batch_size * n_lines] (nullable)

// Runs multi-threaded deterministic N-1 contingency FTR Monte Carlo simulation.
// Returns elapsed wall-clock microseconds via out_elapsed_us if non-null.
int nodex_run_ftr_mc(
    int n_buses,
    int n_lines,
    int n_gens,
    const int* from_bus,
    const int* to_bus,
    const double* susceptance,
    const double* fmax,
    const double* base_demand,
    const int* gen_bus,
    const double* gen_cap,
    const double* gen_cost,
    const int* gen_type,
    const double* gen_for,
    const double* line_outage_prob,
    const double* corr_chol,
    double base_load_mult,
    double base_wind_mult,
    double base_solar_mult,
    double base_gas_mult,
    double heat_outage_alpha,
    double voll_cost,
    int n_paths,
    const int* path_src,
    const int* path_sink,
    int n_scenarios,
    uint64_t seed,
    int n_threads,
    double* out_payoffs,
    double* out_elapsed_us);

// Solves stochastic Bellman DP for BESS energy + ancillary service co-optimization.
int nodex_solve_bess_bellman(
    int n_hours,
    int n_regimes,
    int n_soc_grid,
    int n_action_steps,
    int n_reserve_steps,
    double e_min,
    double e_max,
    double p_max,
    double eta_c,
    double eta_d,
    double deg_linear,
    double deg_quad,
    double terminal_price,
    double discount,
    const double* rt_price,
    const double* as_price,
    const double* as_deploy_frac,
    const double* trans_prob,
    double* out_value_table,
    double* out_shadow_price,
    double* out_opt_power,
    double* out_opt_reserve,
    double* out_elapsed_us);

#ifdef __cplusplus
}
#endif
