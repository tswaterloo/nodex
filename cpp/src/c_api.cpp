#include "nodex/c_api.h"
#include "nodex/bess_bellman.hpp"
#include "nodex/ftr_monte_carlo.hpp"
#include "nodex/grid_physics.hpp"
#include "nodex/sced_simplex.hpp"

#include <chrono>
#include <cstring>

using Clock = std::chrono::steady_clock;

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

    nodex::ScedResult res{};
    nodex::solve_sced(topo, n_gens, outage_line, demand, gen_bus, gen_cap, gen_cost, voll_cost, res);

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

int nodex_solve_sced_batch(
    int n_buses,
    int n_lines,
    int n_gens,
    const double* ptdf,
    const double* fmax,
    int outage_line,
    int batch_size,
    const double* demands,
    const int* gen_bus,
    const double* gen_caps,
    const double* gen_costs,
    double voll_cost,
    double* out_costs,
    double* out_lmps,
    double* out_flows,
    double* out_shadows) {
    nodex::ScedResult res{};
    for (int b = 0; b < batch_size; ++b) {
        nodex::solve_sced_with_ptdf(
            n_buses,
            n_lines,
            n_gens,
            ptdf,
            fmax,
            outage_line,
            demands + static_cast<std::size_t>(b) * n_buses,
            gen_bus,
            gen_caps + static_cast<std::size_t>(b) * n_gens,
            gen_costs + static_cast<std::size_t>(b) * n_gens,
            voll_cost,
            res);
        if (res.status != 0) return res.status;
        if (out_costs) out_costs[b] = res.total_cost;
        if (out_lmps) {
            std::memcpy(out_lmps + static_cast<std::size_t>(b) * n_buses, res.lmp.data(),
                        static_cast<std::size_t>(n_buses) * sizeof(double));
        }
        if (out_flows) {
            std::memcpy(out_flows + static_cast<std::size_t>(b) * n_lines, res.line_flow.data(),
                        static_cast<std::size_t>(n_lines) * sizeof(double));
        }
        if (out_shadows) {
            std::memcpy(out_shadows + static_cast<std::size_t>(b) * n_lines, res.line_shadow_price.data(),
                        static_cast<std::size_t>(n_lines) * sizeof(double));
        }
    }
    return 0;
}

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
    double* out_elapsed_us) {
    nodex::GridTopology topo{};
    if (!nodex::compute_grid_topology(n_buses, n_lines, from_bus, to_bus, susceptance, fmax, topo)) {
        return 1;
    }

    nodex::FtrMcParams params{};
    params.n_gens = n_gens;
    params.base_demand = base_demand;
    params.gen_bus = gen_bus;
    params.gen_cap = gen_cap;
    params.gen_cost = gen_cost;
    params.gen_type = gen_type;
    params.gen_for = gen_for;
    params.line_outage_prob = line_outage_prob;
    params.corr_chol = corr_chol;
    params.base_load_mult = base_load_mult;
    params.base_wind_mult = base_wind_mult;
    params.base_solar_mult = base_solar_mult;
    params.base_gas_mult = base_gas_mult;
    params.heat_outage_alpha = heat_outage_alpha;
    params.voll_cost = voll_cost;

    const auto t0 = Clock::now();
    nodex::run_ftr_monte_carlo(
        topo, params, n_paths, path_src, path_sink, n_scenarios, seed, n_threads, out_payoffs);
    const auto t1 = Clock::now();

    if (out_elapsed_us) {
        *out_elapsed_us =
            static_cast<double>(std::chrono::duration_cast<std::chrono::nanoseconds>(t1 - t0).count()) /
            1000.0;
    }
    return 0;
}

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
    double* out_elapsed_us) {
    nodex::BessBellmanParams params{};
    params.n_hours = n_hours;
    params.n_regimes = n_regimes;
    params.n_soc_grid = n_soc_grid;
    params.n_action_steps = n_action_steps;
    params.n_reserve_steps = n_reserve_steps;
    params.e_min = e_min;
    params.e_max = e_max;
    params.p_max = p_max;
    params.eta_c = eta_c;
    params.eta_d = eta_d;
    params.deg_linear = deg_linear;
    params.deg_quad = deg_quad;
    params.terminal_price = terminal_price;
    params.discount = discount;
    params.rt_price = rt_price;
    params.as_price = as_price;
    params.as_deploy_frac = as_deploy_frac;
    params.trans_prob = trans_prob;

    const auto t0 = Clock::now();
    nodex::solve_bess_bellman(params, out_value_table, out_shadow_price, out_opt_power, out_opt_reserve);
    const auto t1 = Clock::now();

    if (out_elapsed_us) {
        *out_elapsed_us =
            static_cast<double>(std::chrono::duration_cast<std::chrono::nanoseconds>(t1 - t0).count()) /
            1000.0;
    }
    return 0;
}

}  // extern "C"
