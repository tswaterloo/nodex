#include "nodex/sced_simplex.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <numeric>

namespace nodex {

void solve_sced_with_ptdf(
    int n_buses,
    int n_lines,
    int n_gens,
    const double* ptdf,
    const double* fmax,
    int outage_line,
    const double* demand,
    const int* gen_bus,
    const double* gen_cap,
    const double* gen_cost,
    double voll_cost,
    ScedResult& res) {
    res = ScedResult{};
    if (n_buses <= 0 || n_buses > MAX_BUSES || n_lines <= 0 || n_lines > MAX_LINES ||
        n_gens <= 0 || n_gens > MAX_GENS) {
        res.status = 2;
        return;
    }

    double total_demand = 0.0;
    for (int i = 0; i < n_buses; ++i) {
        total_demand += demand[i];
    }
    if (total_demand < -1e-9) {
        res.status = 2;
        return;
    }
    if (total_demand <= 1e-12) {
        res.status = 0;
        double min_c = std::numeric_limits<double>::infinity();
        for (int g = 0; g < n_gens; ++g) {
            if (gen_cap[g] > 1e-12) min_c = std::min(min_c, gen_cost[g]);
        }
        res.system_lambda = std::isfinite(min_c) ? min_c : 0.0;
        for (int i = 0; i < n_buses; ++i) res.lmp[i] = res.system_lambda;
        return;
    }

    // Build active variable list (skip zero-capacity units to avoid bound degeneracy)
    std::array<int, MAX_BASE_VARS> orig_idx{};  // < n_gens => generator; >= n_gens => load shed bus
    std::array<int, MAX_BASE_VARS> bus_of{};
    std::array<double, MAX_TOT_VARS> u_all{};
    std::array<double, MAX_BASE_VARS> c_act{};
    int k_act = 0;
    double total_u = 0.0;

    for (int g = 0; g < n_gens; ++g) {
        if (gen_cap[g] > 1e-12) {
            orig_idx[k_act] = g;
            bus_of[k_act] = gen_bus[g];
            u_all[k_act] = gen_cap[g];
            c_act[k_act] = gen_cost[g];
            total_u += gen_cap[g];
            ++k_act;
        }
    }
    for (int i = 0; i < n_buses; ++i) {
        const double shed_cap = std::max(0.0, demand[i]);
        if (shed_cap > 1e-12) {
            orig_idx[k_act] = n_gens + i;
            bus_of[k_act] = i;
            u_all[k_act] = shed_cap;
            c_act[k_act] = voll_cost + 1e-6 * static_cast<double>(i);
            total_u += shed_cap;
            ++k_act;
        }
    }

    if (k_act == 0 || total_demand > total_u + 1e-7) {
        res.status = 1;
        return;
    }

    // Merit-order sort
    std::array<int, MAX_BASE_VARS> order{};
    for (int a = 0; a < k_act; ++a) order[a] = a;
    std::sort(order.begin(), order.begin() + k_act, [&](int a, int b) {
        if (c_act[a] != c_act[b]) return c_act[a] < c_act[b];
        return a < b;
    });

    std::array<bool, MAX_TOT_VARS> flipped{};
    double rem = total_demand;
    int m_star = order[k_act - 1];
    double m_star_rhs = 0.0;
    for (int idx = 0; idx < k_act; ++idx) {
        const int a = order[idx];
        if (rem <= u_all[a] + 1e-11) {
            m_star = a;
            m_star_rhs = std::clamp(rem, 0.0, u_all[a]);
            break;
        }
        flipped[a] = true;
        rem -= u_all[a];
    }

    // Reconstruct unconstrained merit-order dispatch
    std::array<double, MAX_BASE_VARS> x_act{};
    for (int a = 0; a < k_act; ++a) {
        if (a == m_star) {
            x_act[a] = m_star_rhs;
        } else {
            x_act[a] = flipped[a] ? u_all[a] : 0.0;
        }
    }

    std::array<double, MAX_BUSES> net_inj{};
    for (int i = 0; i < n_buses; ++i) net_inj[i] = -demand[i];
    for (int a = 0; a < k_act; ++a) net_inj[bus_of[a]] += x_act[a];

    std::array<double, MAX_LINES> flows{};
    int max_l = -1;
    double max_sgn = 1.0;
    double max_viol = 0.0;

    for (int l = 0; l < n_lines; ++l) {
        if (l == outage_line) {
            flows[l] = 0.0;
            continue;
        }
        double f = 0.0;
        const double* row_ptdf = ptdf + l * n_buses;
        for (int i = 0; i < n_buses; ++i) {
            f += row_ptdf[i] * net_inj[i];
        }
        flows[l] = f;
        const double vp = f - fmax[l];
        const double vn = -f - fmax[l];
        if (vp > max_viol) {
            max_viol = vp;
            max_l = l;
            max_sgn = 1.0;
        }
        if (vn > max_viol) {
            max_viol = vn;
            max_l = l;
            max_sgn = -1.0;
        }
    }

    // Fast path: unconstrained merit order satisfies all thermal limits
    if (max_viol <= 1e-7) {
        double obj = 0.0;
        for (int a = 0; a < k_act; ++a) {
            obj += c_act[a] * x_act[a];
            const int oi = orig_idx[a];
            if (oi < n_gens) {
                res.gen_dispatch[oi] = x_act[a];
            } else {
                res.load_shed[oi - n_gens] = x_act[a];
            }
        }
        res.status = 0;
        res.num_cuts = 0;
        res.num_pivots = 0;
        res.total_cost = obj;
        res.system_lambda = c_act[m_star];
        for (int i = 0; i < n_buses; ++i) res.lmp[i] = res.system_lambda;
        for (int l = 0; l < n_lines; ++l) res.line_flow[l] = flows[l];
        return;
    }

    // Stack-allocated lazy-cut bounded-variable dual simplex tableau (no full 200KB zero-init)
    constexpr int MAX_ROWS = 1 + MAX_CUTS;
    std::array<std::array<double, MAX_TOT_VARS>, MAX_ROWS> T;
    std::array<double, MAX_ROWS> rhs;
    std::array<int, MAX_ROWS> basis;
    std::array<double, MAX_TOT_VARS> cbar;

    std::array<int, MAX_CUTS> cut_line;
    std::array<double, MAX_CUTS> cut_sgn;
    std::array<int, MAX_CUTS> cut_slack;

    // Precompute PTDF * demand and PM[l, a]
    std::array<double, MAX_LINES> ptdf_d;
    std::array<double, MAX_LINES * MAX_BASE_VARS> PM;
    for (int l = 0; l < n_lines; ++l) {
        const double* rp = ptdf + l * n_buses;
        double pd = 0.0;
        for (int i = 0; i < n_buses; ++i) pd += rp[i] * demand[i];
        ptdf_d[l] = pd;
        for (int a = 0; a < k_act; ++a) {
            PM[l * k_act + a] = rp[bus_of[a]];
        }
    }

    int n_rows = 1;
    int n_cuts = 0;
    int tot = k_act;
    basis[0] = m_star;
    rhs[0] = m_star_rhs;
    for (int a = 0; a < k_act; ++a) {
        if (a == m_star) {
            T[0][a] = 1.0;
            cbar[a] = 0.0;
        } else {
            T[0][a] = flipped[a] ? -1.0 : 1.0;
            const double raw = c_act[a] - c_act[m_star];
            cbar[a] = flipped[a] ? -raw : raw;
            if (cbar[a] < 0.0 && cbar[a] > -1e-12) cbar[a] = 0.0;
        }
    }

    while (max_viol > 1e-7 && n_cuts < MAX_CUTS) {
        // Add lazy thermal cut for (max_l, max_sgn)
        const int l_add = max_l;
        const double sgn = max_sgn;

        std::array<double, MAX_TOT_VARS> row;
        double r_val = fmax[l_add] + sgn * ptdf_d[l_add];
        const double* pm_row = PM.data() + l_add * k_act;
        for (int a = 0; a < k_act; ++a) {
            const double ax = sgn * pm_row[a];
            if (flipped[a]) {
                r_val -= ax * u_all[a];
                row[a] = -ax;
            } else {
                row[a] = ax;
            }
        }
        for (int j = k_act; j < tot; ++j) row[j] = 0.0;

        // Eliminate existing basic variables from new cut row
        for (int r = 0; r < n_rows; ++r) {
            const int bv = basis[r];
            const double coeff = row[bv];
            if (std::abs(coeff) > 1e-14) {
                for (int j = 0; j < tot; ++j) {
                    row[j] -= coeff * T[r][j];
                }
                r_val -= coeff * rhs[r];
            }
        }

        const int s_idx = tot++;
        // Zero new column s_idx in existing rows and set unit entry in new row
        for (int r = 0; r < n_rows; ++r) T[r][s_idx] = 0.0;
        u_all[s_idx] = std::numeric_limits<double>::infinity();
        flipped[s_idx] = false;
        cbar[s_idx] = 0.0;
        row[s_idx] = 1.0;

        for (int j = 0; j <= s_idx; ++j) T[n_rows][j] = row[j];
        rhs[n_rows] = r_val;
        basis[n_rows] = s_idx;

        cut_line[n_cuts] = l_add;
        cut_sgn[n_cuts] = sgn;
        cut_slack[n_cuts] = s_idx;
        ++n_cuts;
        ++n_rows;

        // Dual Simplex pivot loop
        bool inner_ok = false;
        for (int iter = 0; iter < 600; ++iter) {
            // Bound-flip any basic structural variable exceeding its upper bound
            for (int r = 0; r < n_rows; ++r) {
                const int bv = basis[r];
                if (bv < k_act && rhs[r] > u_all[bv] + 1e-9) {
                    flipped[bv] = !flipped[bv];
                    rhs[r] = u_all[bv] - rhs[r];
                    for (int j = 0; j < tot; ++j) {
                        T[r][j] = -T[r][j];
                    }
                    T[r][bv] = 1.0;
                }
            }

            // Pick leaving basic row with most negative RHS
            int min_r = -1;
            double min_rhs = -1e-9;
            for (int r = 0; r < n_rows; ++r) {
                if (rhs[r] < min_rhs) {
                    min_rhs = rhs[r];
                    min_r = r;
                }
            }
            if (min_r == -1) {
                inner_ok = true;
                break;
            }

            // Dual ratio test (with Bland tie-break)
            int best_j = -1;
            double best_ratio = std::numeric_limits<double>::infinity();
            for (int j = 0; j < tot; ++j) {
                if (T[min_r][j] < -1e-9) {
                    bool is_basic = false;
                    for (int r = 0; r < n_rows; ++r) {
                        if (basis[r] == j) {
                            is_basic = true;
                            break;
                        }
                    }
                    if (is_basic) continue;
                    const double rc = std::max(0.0, cbar[j]);
                    const double ratio = rc / (-T[min_r][j]);
                    if (ratio < best_ratio - 1e-12 ||
                        (std::abs(ratio - best_ratio) <= 1e-12 && (best_j == -1 || j < best_j))) {
                        best_ratio = ratio;
                        best_j = j;
                    }
                }
            }
            if (best_j == -1) {
                // Retry with tighter pivot tolerance before reporting infeasible
                for (int j = 0; j < tot; ++j) {
                    if (T[min_r][j] < -1e-12) {
                        bool is_basic = false;
                        for (int r = 0; r < n_rows; ++r) {
                            if (basis[r] == j) {
                                is_basic = true;
                                break;
                            }
                        }
                        if (is_basic) continue;
                        const double rc = std::max(0.0, cbar[j]);
                        const double ratio = rc / (-T[min_r][j]);
                        if (ratio < best_ratio - 1e-12 ||
                            (std::abs(ratio - best_ratio) <= 1e-12 && (best_j == -1 || j < best_j))) {
                            best_ratio = ratio;
                            best_j = j;
                        }
                    }
                }
            }

            if (best_j == -1) {
                res.status = 1;
                return;
            }

            const double piv = T[min_r][best_j];
            const double inv_piv = 1.0 / piv;
            for (int j = 0; j < tot; ++j) {
                T[min_r][j] *= inv_piv;
            }
            T[min_r][best_j] = 1.0;
            rhs[min_r] *= inv_piv;

            for (int r = 0; r < n_rows; ++r) {
                if (r == min_r) continue;
                const double f = T[r][best_j];
                if (std::abs(f) > 1e-15) {
                    for (int j = 0; j < tot; ++j) {
                        T[r][j] -= f * T[min_r][j];
                    }
                    T[r][best_j] = 0.0;
                    rhs[r] -= f * rhs[min_r];
                }
            }

            const double fc = cbar[best_j];
            if (std::abs(fc) > 1e-15) {
                for (int j = 0; j < tot; ++j) {
                    cbar[j] -= fc * T[min_r][j];
                }
                cbar[best_j] = 0.0;
            }

            basis[min_r] = best_j;
            ++res.num_pivots;
        }

        if (!inner_ok) {
            res.status = 1;
            return;
        }

        // Reconstruct x_act and check remaining thermal violations
        std::array<double, MAX_BASE_VARS> y_act{};
        for (int r = 0; r < n_rows; ++r) {
            const int bv = basis[r];
            if (bv < k_act) y_act[bv] = rhs[r];
        }
        for (int a = 0; a < k_act; ++a) {
            x_act[a] = flipped[a] ? (u_all[a] - y_act[a]) : y_act[a];
            if (x_act[a] < 0.0 && x_act[a] > -1e-9) x_act[a] = 0.0;
            if (x_act[a] > u_all[a] && x_act[a] < u_all[a] + 1e-9) x_act[a] = u_all[a];
        }

        for (int i = 0; i < n_buses; ++i) net_inj[i] = -demand[i];
        for (int a = 0; a < k_act; ++a) net_inj[bus_of[a]] += x_act[a];

        max_viol = 0.0;
        max_l = -1;
        for (int l = 0; l < n_lines; ++l) {
            if (l == outage_line) {
                flows[l] = 0.0;
                continue;
            }
            double f = 0.0;
            const double* rp = ptdf + l * n_buses;
            for (int i = 0; i < n_buses; ++i) f += rp[i] * net_inj[i];
            flows[l] = f;
            const double vp = f - fmax[l];
            const double vn = -f - fmax[l];
            if (vp > max_viol) {
                max_viol = vp;
                max_l = l;
                max_sgn = 1.0;
            }
            if (vn > max_viol) {
                max_viol = vn;
                max_l = l;
                max_sgn = -1.0;
            }
        }
    }

    if (max_viol > 1e-5) {
        res.status = 1;
        return;
    }

    // Recover primal objective, dispatch, and exact dual nodal LMPs
    double obj = 0.0;
    for (int a = 0; a < k_act; ++a) {
        obj += c_act[a] * x_act[a];
        const int oi = orig_idx[a];
        if (oi < n_gens) {
            res.gen_dispatch[oi] = x_act[a];
        } else {
            res.load_shed[oi - n_gens] = x_act[a];
        }
    }
    res.total_cost = obj;
    res.num_cuts = n_cuts;
    for (int l = 0; l < n_lines; ++l) res.line_flow[l] = flows[l];

    int bgen = -1;
    for (int r = 0; r < n_rows; ++r) {
        if (basis[r] < k_act) {
            bgen = basis[r];
            break;
        }
    }
    if (bgen == -1) {
        res.status = 1;
        return;
    }

    double lam = c_act[bgen];
    for (int c_i = 0; c_i < n_cuts; ++c_i) {
        const double mu = std::max(0.0, cbar[cut_slack[c_i]]);
        const int lc = cut_line[c_i];
        const double sc = cut_sgn[c_i];
        res.line_shadow_price[lc] += sc * mu;
        lam += mu * sc * PM[lc * k_act + bgen];
    }

    res.system_lambda = lam;
    for (int i = 0; i < n_buses; ++i) {
        double cong = 0.0;
        for (int c_i = 0; c_i < n_cuts; ++c_i) {
            const double mu = std::max(0.0, cbar[cut_slack[c_i]]);
            const int lc = cut_line[c_i];
            const double sc = cut_sgn[c_i];
            cong += mu * sc * ptdf[lc * n_buses + i];
        }
        res.lmp[i] = lam - cong;
    }
    res.status = 0;
}

void solve_sced(
    const GridTopology& topo,
    int n_gens,
    int outage_line,
    const double* demand,
    const int* gen_bus,
    const double* gen_cap,
    const double* gen_cost,
    double voll_cost,
    ScedResult& res) {
    std::array<double, MAX_LINES * MAX_BUSES> eff_ptdf{};
    compute_post_outage_ptdf(topo, outage_line, eff_ptdf.data());
    solve_sced_with_ptdf(
        topo.n_buses,
        topo.n_lines,
        n_gens,
        eff_ptdf.data(),
        topo.fmax.data(),
        outage_line,
        demand,
        gen_bus,
        gen_cap,
        gen_cost,
        voll_cost,
        res);
}

}  // namespace nodex
