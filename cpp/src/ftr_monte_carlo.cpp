#include "nodex/ftr_monte_carlo.hpp"
#include "nodex/sced_simplex.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <thread>
#include <vector>

namespace nodex {
namespace {

inline uint64_t splitmix64(uint64_t& x) {
    uint64_t z = (x += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

inline uint64_t rotl64(uint64_t x, int k) {
    return (x << k) | (x >> (64 - k));
}

struct Xoshiro256PP {
    std::array<uint64_t, 4> s{};

    explicit Xoshiro256PP(uint64_t seed_val) {
        uint64_t x = seed_val;
        s[0] = splitmix64(x);
        s[1] = splitmix64(x);
        s[2] = splitmix64(x);
        s[3] = splitmix64(x);
    }

    inline uint64_t next_u64() {
        const uint64_t result = rotl64(s[0] + s[3], 23) + s[0];
        const uint64_t t = s[1] << 17;
        s[2] ^= s[0];
        s[3] ^= s[1];
        s[1] ^= s[2];
        s[0] ^= s[3];
        s[2] ^= t;
        s[3] = rotl64(s[3], 45);
        return result;
    }

    inline double next_uniform() {
        // Upper 53 bits in [0, 1)
        return static_cast<double>(next_u64() >> 11) * (1.0 / 9007199254740992.0);
    }

    inline void next_normal_pair(double& z0, double& z1) {
        double u1 = next_uniform();
        if (u1 < 1e-15) u1 = 1e-15;
        const double u2 = next_uniform();
        const double r = std::sqrt(-2.0 * std::log(u1));
        constexpr double TWO_PI = 6.28318530717958647692;
        const double theta = TWO_PI * u2;
        z0 = r * std::cos(theta);
        z1 = r * std::sin(theta);
    }
};

}  // namespace

void run_ftr_monte_carlo(
    const GridTopology& topo,
    const FtrMcParams& params,
    int n_paths,
    const int* path_src,
    const int* path_sink,
    int n_scenarios,
    uint64_t seed,
    int n_threads,
    double* out_payoffs) {
    if (n_scenarios <= 0 || n_paths <= 0 || params.n_gens <= 0) return;

    const int n_buses = topo.n_buses;
    const int n_lines = topo.n_lines;
    const int n_gens = params.n_gens;
    const int ptdf_stride = n_lines * n_buses;

    // Precompute N-0 and all N-1 post-contingency PTDF matrices once before worker launch
    std::vector<double> ptdf_bank(static_cast<std::size_t>(n_lines + 1) * ptdf_stride, 0.0);
    std::copy(topo.ptdf.begin(), topo.ptdf.begin() + ptdf_stride, ptdf_bank.begin() + n_lines * ptdf_stride);
    for (int k = 0; k < n_lines; ++k) {
        compute_post_outage_ptdf(topo, k, ptdf_bank.data() + k * ptdf_stride);
    }

    int workers = n_threads;
    if (workers <= 0) {
        workers = static_cast<int>(std::thread::hardware_concurrency());
        if (workers <= 0) workers = 4;
    }
    workers = std::min(workers, n_scenarios);

    auto worker_fn = [&](int s_begin, int s_end) {
        std::array<double, MAX_BUSES> scen_demand{};
        std::array<double, MAX_GENS> scen_cap{};
        std::array<double, MAX_GENS> scen_cost{};
        ScedResult sced_res{};

        for (int s = s_begin; s < s_end; ++s) {
            const uint64_t scen_seed =
                seed ^ (static_cast<uint64_t>(s + 1) * 0x9E3779B97F4A7C15ULL + 0xBF58476D1CE4E5B9ULL);
            Xoshiro256PP rng(scen_seed);

            double z_ind[4];
            rng.next_normal_pair(z_ind[0], z_ind[1]);
            rng.next_normal_pair(z_ind[2], z_ind[3]);

            double shock[4] = {0.0, 0.0, 0.0, 0.0};
            for (int i = 0; i < 4; ++i) {
                double acc = 0.0;
                for (int j = 0; j <= i; ++j) {
                    acc += params.corr_chol[i * 4 + j] * z_ind[j];
                }
                shock[i] = acc;
            }

            const double temp_s = shock[0];
            const double wind_s = shock[1];
            const double solar_s = shock[2];
            const double gas_s = shock[3];

            const double pos_t = std::max(0.0, temp_s);
            const double tail_t = std::max(0.0, temp_s - 1.0);
            const double load_mult = params.base_load_mult * std::clamp(
                1.0 + 0.065 * pos_t + 0.045 * tail_t * tail_t - 0.025 * std::max(0.0, -temp_s),
                0.65,
                1.95);
            const double wind_mult = std::clamp(params.base_wind_mult * std::exp(0.32 * wind_s), 0.02, 1.15);
            const double solar_mult = std::clamp(params.base_solar_mult * (1.0 + 0.22 * solar_s), 0.0, 1.15);
            const double gas_mult = std::clamp(params.base_gas_mult * std::exp(0.24 * gas_s), 0.45, 3.20);

            for (int i = 0; i < n_buses; ++i) {
                scen_demand[i] = params.base_demand[i] * load_mult;
            }

            for (int g = 0; g < n_gens; ++g) {
                const double u_out = rng.next_uniform();
                if (u_out < params.gen_for[g]) {
                    scen_cap[g] = 0.0;
                    scen_cost[g] = params.gen_cost[g];
                    continue;
                }
                const int gtype = params.gen_type[g];
                double cap = params.gen_cap[g];
                double cost = params.gen_cost[g];
                if (gtype == 1) {
                    cap *= wind_mult;
                } else if (gtype == 2) {
                    cap *= solar_mult;
                } else if (gtype == 3) {
                    cost *= gas_mult;
                }
                scen_cap[g] = cap;
                scen_cost[g] = cost;
            }

            // N-1 line contingency draw with heat-stress hazard scaling
            const double heat_scale = 1.0 + params.heat_outage_alpha * std::max(0.0, temp_s - 0.85);
            const double u_line = rng.next_uniform();
            double cum_p = 0.0;
            int outage_line = -1;
            for (int l = 0; l < n_lines; ++l) {
                if (topo.is_bridge[l]) continue;
                const double p_l = params.line_outage_prob[l] * heat_scale;
                cum_p += p_l;
                if (u_line < cum_p) {
                    outage_line = l;
                    break;
                }
            }

            const int ptdf_idx = (outage_line >= 0) ? outage_line : n_lines;
            const double* ptdf_ptr = ptdf_bank.data() + ptdf_idx * ptdf_stride;

            solve_sced_with_ptdf(
                n_buses,
                n_lines,
                n_gens,
                ptdf_ptr,
                topo.fmax.data(),
                outage_line,
                scen_demand.data(),
                params.gen_bus,
                scen_cap.data(),
                scen_cost.data(),
                params.voll_cost,
                sced_res);

            double* row_out = out_payoffs + static_cast<std::size_t>(s) * n_paths;
            if (sced_res.status == 0) {
                for (int p = 0; p < n_paths; ++p) {
                    row_out[p] = sced_res.lmp[path_sink[p]] - sced_res.lmp[path_src[p]];
                }
            } else {
                for (int p = 0; p < n_paths; ++p) {
                    row_out[p] = 0.0;
                }
            }
        }
    };

    if (workers == 1) {
        worker_fn(0, n_scenarios);
        return;
    }

    std::vector<std::thread> threads;
    threads.reserve(workers);
    const int base_chunk = n_scenarios / workers;
    const int rem = n_scenarios % workers;
    int start = 0;
    for (int w = 0; w < workers; ++w) {
        const int len = base_chunk + (w < rem ? 1 : 0);
        threads.emplace_back(worker_fn, start, start + len);
        start += len;
    }
    for (auto& th : threads) {
        th.join();
    }
}

}  // namespace nodex
