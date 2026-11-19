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

#ifdef __cplusplus
}
#endif
