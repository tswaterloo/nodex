#pragma once

namespace nodex {

struct BessBellmanParams {
    int n_hours = 24;
    int n_regimes = 4;
    int n_soc_grid = 181;
    int n_action_steps = 81;   // [-p_max, +p_max]
    int n_reserve_steps = 5;   // {0, 0.25, 0.50, 0.75, 1.0} * r_up_max

    double e_min = 10.0;       // MWh (5% SoC reserve floor)
    double e_max = 190.0;      // MWh (95% SoC ceiling)
    double p_max = 100.0;      // MW inverter rating
    double eta_c = 0.94;       // charge efficiency
    double eta_d = 0.94;       // discharge efficiency
    double deg_linear = 2.50;  // $/MWh linear LiFePO4 throughput wear
    double deg_quad = 1.25;    // $/MWh quadratic C-rate stress penalty
    double terminal_price = 45.0;  // $/MWh shadow anchor at t = T
    double discount = 1.0;

    // Contiguous row-major arrays:
    const double* rt_price = nullptr;        // [T * S]
    const double* as_price = nullptr;        // [T * S]
    const double* as_deploy_frac = nullptr;  // [S]
    const double* trans_prob = nullptr;      // [T * S * S] row [t*S*S + s*S + s_next]
};

// Solves finite-horizon Markov-switching stochastic Bellman DP for a co-located BESS
// jointly optimizing energy arbitrage and Regulation/RRS ancillary reserves (ERCOT RTC+B style).
// Output buffer sizes:
//   value_table:  (T + 1) * S * N_E
//   shadow_price: T * S * N_E   (dV/dE in $/MWh)
//   opt_power:    T * S * N_E   (MW net discharge; negative = charge)
//   opt_reserve:  T * S * N_E   (MW co-optimized ancillary reserve)
void solve_bess_bellman(
    const BessBellmanParams& params,
    double* value_table,
    double* shadow_price,
    double* opt_power,
    double* opt_reserve);

}  // namespace nodex
