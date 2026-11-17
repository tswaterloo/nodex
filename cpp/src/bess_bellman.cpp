#include "nodex/bess_bellman.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <vector>

namespace nodex {
namespace {

inline double interp_1d(
    const double* vals,
    int n_grid,
    double e_min,
    double inv_de,
    double e) {
    const double pos = (e - e_min) * inv_de;
    if (pos <= 0.0) return vals[0];
    if (pos >= static_cast<double>(n_grid - 1)) return vals[n_grid - 1];
    const int idx = static_cast<int>(pos);
    const double frac = pos - static_cast<double>(idx);
    return vals[idx] * (1.0 - frac) + vals[idx + 1] * frac;
}

}  // namespace

void solve_bess_bellman(
    const BessBellmanParams& params,
    double* value_table,
    double* shadow_price,
    double* opt_power,
    double* opt_reserve) {
    const int T = params.n_hours;
    const int S = params.n_regimes;
    const int N_E = params.n_soc_grid;
    if (T <= 0 || S <= 0 || N_E < 3) return;

    const double e_min = params.e_min;
    const double e_max = params.e_max;
    const double dE = (e_max - e_min) / static_cast<double>(N_E - 1);
    const double inv_de = 1.0 / dE;
    const double p_max = params.p_max;
    const double eta_c = params.eta_c;
    const double eta_d = params.eta_d;
    const int n_act = std::max(3, params.n_action_steps);
    const int n_res = std::max(2, params.n_reserve_steps);

    // Terminal boundary value V_T(e, s)
    for (int s = 0; s < S; ++s) {
        double* v_term = value_table + static_cast<std::size_t>(T * S + s) * N_E;
        for (int i = 0; i < N_E; ++i) {
            const double e = e_min + static_cast<double>(i) * dE;
            v_term[i] = params.terminal_price * (e - e_min);
        }
    }

    // Buffer for expected continuation value E[V_{t+1}(e', s') | s]
    std::vector<double> cont_v(static_cast<std::size_t>(S) * N_E, 0.0);

    for (int t = T - 1; t >= 0; --t) {
        const double* v_next_base = value_table + static_cast<std::size_t>((t + 1) * S) * N_E;
        const double* trans_t = params.trans_prob + static_cast<std::size_t>(t) * S * S;

        // Precompute expected continuation surface EV[s, i] = sum_{s'} P(s'|s) V_{t+1}(e_i, s')
        for (int s = 0; s < S; ++s) {
            for (int i = 0; i < N_E; ++i) {
                double ev = 0.0;
                for (int sn = 0; sn < S; ++sn) {
                    ev += trans_t[s * S + sn] * v_next_base[sn * N_E + i];
                }
                cont_v[s * N_E + i] = ev;
            }
        }

        for (int s = 0; s < S; ++s) {
            const double p_rt = params.rt_price[t * S + s];
            const double p_as = params.as_price[t * S + s];
            const double beta = params.as_deploy_frac[s];
            const double* ev_row = cont_v.data() + s * N_E;

            double* v_curr = value_table + static_cast<std::size_t>(t * S + s) * N_E;
            double* p_curr = opt_power + static_cast<std::size_t>(t * S + s) * N_E;
            double* r_curr = opt_reserve + static_cast<std::size_t>(t * S + s) * N_E;

            for (int i = 0; i < N_E; ++i) {
                const double e = e_min + static_cast<double>(i) * dE;
                const double max_charge = std::min(p_max, std::max(0.0, (e_max - e) / eta_c));
                const double max_disch = std::min(p_max, std::max(0.0, eta_d * (e - e_min)));

                double best_val = -std::numeric_limits<double>::infinity();
                double best_pow = 0.0;
                double best_res = 0.0;

                for (int a_idx = 0; a_idx < n_act; ++a_idx) {
                    const double frac_a =
                        -1.0 + 2.0 * static_cast<double>(a_idx) / static_cast<double>(n_act - 1);
                    const double raw_a = frac_a * p_max;
                    double p_c = 0.0;
                    double p_d = 0.0;
                    if (raw_a < 0.0) {
                        p_c = std::min(-raw_a, max_charge);
                    } else {
                        p_d = std::min(raw_a, max_disch);
                    }

                    const double r_soc_cap = eta_d * (e + eta_c * p_c - e_min) - p_d;
                    const double r_up_max = std::max(0.0, std::min(p_max - p_d, r_soc_cap));

                    for (int r_idx = 0; r_idx < n_res; ++r_idx) {
                        const double r_up =
                            r_up_max * static_cast<double>(r_idx) / static_cast<double>(n_res - 1);

                        const double e_next = std::clamp(
                            e + eta_c * p_c - (p_d + beta * r_up) / eta_d,
                            e_min,
                            e_max);

                        const double gross_energy = p_d + beta * r_up - p_c;
                        const double throughput = p_c + p_d + beta * r_up;
                        const double deg_cost =
                            params.deg_linear * throughput +
                            params.deg_quad * (throughput * throughput) / p_max;
                        const double reward = p_rt * gross_energy + p_as * r_up - deg_cost;
                        const double cont =
                            params.discount * interp_1d(ev_row, N_E, e_min, inv_de, e_next);
                        const double total_v = reward + cont;

                        if (total_v > best_val) {
                            best_val = total_v;
                            best_pow = p_d - p_c;
                            best_res = r_up;
                        }
                        if (r_up_max <= 1e-12) break;
                    }
                }

                v_curr[i] = best_val;
                p_curr[i] = best_pow;
                r_curr[i] = best_res;
            }

            // Compute shadow value dV/dE ($/MWh) across SoC grid
            double* sp_curr = shadow_price + static_cast<std::size_t>(t * S + s) * N_E;
            sp_curr[0] = (v_curr[1] - v_curr[0]) * inv_de;
            for (int i = 1; i < N_E - 1; ++i) {
                sp_curr[i] = 0.5 * (v_curr[i + 1] - v_curr[i - 1]) * inv_de;
            }
            sp_curr[N_E - 1] = (v_curr[N_E - 1] - v_curr[N_E - 2]) * inv_de;
        }
    }
}

}  // namespace nodex
