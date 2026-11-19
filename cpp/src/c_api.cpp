#include "nodex/c_api.h"
#include "nodex/grid_physics.hpp"
#include "nodex/sced_simplex.hpp"

#include <cstring>

extern "C" {

int nodex_compute_topology(
    int n_buses,
    int n_lines,
    const int* from_bus,
    const int* to_bus,
    const double* susceptance,
    const double* fmax,
    double* out_ptdf,
    double* out_lodf,
    int* out_is_bridge) {
    nodex::GridTopology topo{};
    if (!nodex::compute_grid_topology(n_buses, n_lines, from_bus, to_bus, susceptance, fmax, topo)) {
        return 1;
    }
    if (out_ptdf) {
        std::memcpy(out_ptdf, topo.ptdf.data(), static_cast<std::size_t>(n_lines * n_buses) * sizeof(double));
    }
    if (out_lodf) {
        std::memcpy(out_lodf, topo.lodf.data(), static_cast<std::size_t>(n_lines * n_lines) * sizeof(double));
    }
    if (out_is_bridge) {
        std::memcpy(out_is_bridge, topo.is_bridge.data(), static_cast<std::size_t>(n_lines) * sizeof(int));
    }
    return 0;
}

int nodex_post_outage_ptdf(
    int n_buses,
    int n_lines,
    const int* from_bus,
    const int* to_bus,
    const double* susceptance,
    const double* fmax,
    int outage_line,
    double* out_ptdf) {
    nodex::GridTopology topo{};
    if (!nodex::compute_grid_topology(n_buses, n_lines, from_bus, to_bus, susceptance, fmax, topo)) {
        return 1;
    }
    if (outage_line < -1 || outage_line >= n_lines ||
        (outage_line >= 0 && topo.is_bridge[outage_line])) return 2;
    nodex::compute_post_outage_ptdf(topo, outage_line, out_ptdf);
    return 0;
}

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
    int* out_num_pivots) {
    nodex::GridTopology topo{};
    if (!nodex::compute_grid_topology(n_buses, n_lines, from_bus, to_bus, susceptance, fmax, topo)) {
        return 1;
    }

    if (n_gens < 1 || n_gens > nodex::MAX_GENS || outage_line < -1 || outage_line >= n_lines ||
        (outage_line >= 0 && topo.is_bridge[outage_line])) return 2;
    for (int g = 0; g < n_gens; ++g) {
        if (gen_bus[g] < 0 || gen_bus[g] >= n_buses) return 2;
    }
    nodex::ScedResult res{};
    nodex::solve_sced(topo, n_gens, outage_line, demand, gen_bus, gen_cap, gen_cost, voll_cost, res);

    if (res.status != 0) return res.status;
    if (out_total_cost) *out_total_cost = res.total_cost;
    if (out_lambda) *out_lambda = res.system_lambda;
    if (out_gen_dispatch) {
        std::memcpy(out_gen_dispatch, res.gen_dispatch.data(), static_cast<std::size_t>(n_gens) * sizeof(double));
    }
    if (out_load_shed) {
        std::memcpy(out_load_shed, res.load_shed.data(), static_cast<std::size_t>(n_buses) * sizeof(double));
    }
    if (out_lmp) {
        std::memcpy(out_lmp, res.lmp.data(), static_cast<std::size_t>(n_buses) * sizeof(double));
    }
    if (out_line_flow) {
        std::memcpy(out_line_flow, res.line_flow.data(), static_cast<std::size_t>(n_lines) * sizeof(double));
    }
    if (out_line_shadow) {
        std::memcpy(out_line_shadow, res.line_shadow_price.data(), static_cast<std::size_t>(n_lines) * sizeof(double));
    }
    if (out_num_cuts) *out_num_cuts = res.num_cuts;
    if (out_num_pivots) *out_num_pivots = res.num_pivots;

    return res.status;
}

}  // extern "C"
