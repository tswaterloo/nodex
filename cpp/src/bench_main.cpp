#include "nodex/bess_bellman.hpp"
#include "nodex/ftr_monte_carlo.hpp"
#include "nodex/grid_physics.hpp"
#include "nodex/sced_simplex.hpp"

#include <chrono>
#include <cmath>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <thread>
#include <vector>

using Clock = std::chrono::steady_clock;

namespace {

struct BenchGrid {
    int n_buses = 24;
    int n_lines = 38;
    int n_gens = 32;
    std::vector<int> from_bus;
    std::vector<int> to_bus;
    std::vector<double> susceptance;
    std::vector<double> fmax;
    std::vector<double> demand_uncong;
    std::vector<double> demand_cong;
    std::vector<int> gen_bus;
    std::vector<double> gen_cap;
    std::vector<double> gen_cost;
    std::vector<int> gen_type;
    std::vector<double> gen_for;
    std::vector<double> line_outage_prob;
};

BenchGrid make_ercot_bench_grid() {
    BenchGrid g;
    // 24 buses across 4 zones (0-5 West, 6-11 North, 12-17 Houston AI, 18-23 South)
    const int lines_u[38] = {
        0, 1, 2, 3, 4, 0, 2, 3,          // West internal (8)
        6, 7, 8, 9, 10, 6, 8,            // North internal (7)
        12, 13, 14, 15, 16, 12, 14,      // Houston internal (7)
        18, 19, 20, 21, 22, 18, 20,      // South internal (7)
        4, 5, 5,                         // West -> North corridors (3)
        9, 10, 11,                       // North -> Houston constrained corridors (3)
        21, 22,                          // South -> Houston corridors (2)
        11                               // North -> South tie (1)
    };
    const int lines_v[38] = {
        1, 2, 3, 4, 5, 2, 4, 5,
        7, 8, 9, 10, 11, 8, 10,
        13, 14, 15, 16, 17, 14, 16,
        19, 20, 21, 22, 23, 20, 22,
        6, 7, 8,
        12, 14, 15,
        15, 16,
        19
    };
    const double line_b[38] = {
        14.0, 15.0, 12.0, 16.0, 13.0, 10.0, 11.0, 12.0,
        18.0, 16.0, 17.0, 15.0, 16.0, 12.0, 14.0,
        20.0, 22.0, 19.0, 18.0, 21.0, 15.0, 16.0,
        16.0, 14.0, 15.0, 17.0, 15.0, 12.0, 13.0,
        9.5, 9.0, 8.5,
        11.0, 10.5, 10.0,
        9.5, 9.0,
        8.5
    };
    const double line_lim[38] = {
        520, 520, 480, 550, 500, 460, 480, 500,
        750, 720, 740, 700, 720, 650, 680,
        620, 640, 600, 580, 620, 540, 560,
        600, 580, 600, 620, 580, 520, 540,
        360, 340, 350,
        280, 260, 270,
        310, 290,
        380
    };

    g.from_bus.assign(lines_u, lines_u + 38);
    g.to_bus.assign(lines_v, lines_v + 38);
    g.susceptance.assign(line_b, line_b + 38);
    g.fmax.assign(line_lim, line_lim + 38);

    g.demand_uncong = {
        35, 40, 45, 50, 40, 45,
        140, 160, 170, 150, 130, 120,
        120, 130, 160, 175, 140, 135,
        90, 100, 95, 110, 85, 80
    };
    g.demand_cong = {
        30, 35, 35, 45, 35, 40,
        195, 220, 240, 215, 190, 180,
        280, 310, 390, 440, 340, 300,
        125, 135, 130, 145, 115, 110
    };

    const int gb[32] = {
        0, 1, 2, 3, 4, 0, 2, 5,          // West Wind (0-4) + Solar (5-7)
        6, 7, 8, 9, 10, 11, 7, 9,        // North Nuc (8) + CCGT (9-15)
        12, 13, 14, 15, 16, 17, 14, 15,  // Houston CCGT/Peakers/CTs
        18, 19, 20, 21, 22, 23, 18, 21   // South Wind/Gas
    };
    const double gc[32] = {
        320, 340, 300, 360, 280, 260, 280, 240,
        1100, 420, 380, 410, 360, 340, 240, 220,
        210, 190, 160, 150, 140, 120, 110, 120,
        240, 220, 280, 260, 220, 180, 160, 140
    };
    const double gcost[32] = {
        -20.0, -18.5, -17.0, -15.5, -14.0, -2.0, -1.5, -1.0,
        6.2, 24.5, 25.8, 26.4, 27.9, 29.1, 34.5, 36.2,
        33.5, 35.8, 41.2, 46.5, 58.0, 74.0, 185.0, 340.0,
        -12.0, -10.5, 27.2, 28.6, 31.4, 38.0, 52.0, 145.0
    };
    const int gt[32] = {
        1, 1, 1, 1, 1, 2, 2, 2,
        0, 3, 3, 3, 3, 3, 3, 3,
        3, 3, 3, 3, 3, 3, 3, 3,
        1, 1, 3, 3, 3, 3, 3, 3
    };
    g.gen_bus.assign(gb, gb + 32);
    g.gen_cap.assign(gc, gc + 32);
    g.gen_cost.assign(gcost, gcost + 32);
    g.gen_type.assign(gt, gt + 32);
    g.gen_for.assign(32, 0.035);
    g.line_outage_prob.assign(38, 0.0025);
    return g;
}

}  // namespace

int main(int argc, char** argv) {
    bool json_mode = (argc > 1 && std::strcmp(argv[1], "--json") == 0);

    BenchGrid bg = make_ercot_bench_grid();
    nodex::GridTopology topo{};
    if (!nodex::compute_grid_topology(
            bg.n_buses, bg.n_lines, bg.from_bus.data(), bg.to_bus.data(),
            bg.susceptance.data(), bg.fmax.data(), topo)) {
        std::cerr << "Topology build failed\n";
        return 1;
    }

    nodex::ScedResult res{};
    // 1. Uncongested SCED benchmark (spring night merit-order fast path, N-0)
    std::vector<double> dem_uncong = bg.demand_uncong;
    for (double& d : dem_uncong) d *= 0.45;
    std::vector<double> cap_uncong = bg.gen_cap;
    for (size_t g = 0; g < cap_uncong.size(); ++g) {
        if (bg.gen_type[g] == 1 || bg.gen_type[g] == 2) cap_uncong[g] *= 0.15;
    }
    constexpr int N_UNCONG = 500000;
    double sink_acc = 0.0;
    const auto t0 = Clock::now();
    for (int i = 0; i < N_UNCONG; ++i) {
        nodex::solve_sced_with_ptdf(
            topo.n_buses, topo.n_lines, bg.n_gens,
            topo.ptdf.data(), topo.fmax.data(), -1,
            dem_uncong.data(), bg.gen_bus.data(), cap_uncong.data(), bg.gen_cost.data(),
            5000.0, res);
        sink_acc += res.lmp[15];
    }
    const auto t1 = Clock::now();
    const int uncong_cuts = res.num_cuts;
    const double uncong_ns =
        static_cast<double>(std::chrono::duration_cast<std::chrono::nanoseconds>(t1 - t0).count()) /
        static_cast<double>(N_UNCONG);

    // 2. Congested + N-1 outage SCED benchmark
    std::vector<double> ptdf_n1(bg.n_lines * bg.n_buses, 0.0);
    nodex::compute_post_outage_ptdf(topo, 33, ptdf_n1.data());
    constexpr int N_CONG = 100000;
    const auto t2 = Clock::now();
    for (int i = 0; i < N_CONG; ++i) {
        nodex::solve_sced_with_ptdf(
            topo.n_buses, topo.n_lines, bg.n_gens,
            ptdf_n1.data(), topo.fmax.data(), 33,
            bg.demand_cong.data(), bg.gen_bus.data(), bg.gen_cap.data(), bg.gen_cost.data(),
            5000.0, res);
        sink_acc += res.lmp[15];
    }
    const auto t3 = Clock::now();
    const int cong_cuts = res.num_cuts;
    const double cong_ns =
        static_cast<double>(std::chrono::duration_cast<std::chrono::nanoseconds>(t3 - t2).count()) /
        static_cast<double>(N_CONG);
    volatile double sink_out = sink_acc;
    (void)sink_out;

    // 3. Multi-threaded 100,000-scenario N-1 FTR Monte Carlo benchmark
    const double chol[16] = {
        1.0,   0.0,   0.0,  0.0,
        -0.28, 0.96,  0.0,  0.0,
        0.35, -0.10,  0.93, 0.0,
        0.42, -0.15,  0.05, 0.89
    };
    const int p_src[4] = {0, 6, 18, 2};
    const int p_sink[4] = {15, 15, 15, 9};
    constexpr int N_SCEN = 100000;
    std::vector<double> payoffs(static_cast<std::size_t>(N_SCEN) * 4, 0.0);

    nodex::FtrMcParams mc_params{};
    mc_params.n_gens = bg.n_gens;
    mc_params.base_demand = bg.demand_cong.data();
    mc_params.gen_bus = bg.gen_bus.data();
    mc_params.gen_cap = bg.gen_cap.data();
    mc_params.gen_cost = bg.gen_cost.data();
    mc_params.gen_type = bg.gen_type.data();
    mc_params.gen_for = bg.gen_for.data();
    mc_params.line_outage_prob = bg.line_outage_prob.data();
    mc_params.corr_chol = chol;
    mc_params.base_load_mult = 0.95;
    mc_params.base_wind_mult = 0.72;
    mc_params.base_solar_mult = 0.80;
    mc_params.base_gas_mult = 1.0;

    int hw_threads = static_cast<int>(std::thread::hardware_concurrency());
    if (hw_threads <= 0) hw_threads = 4;

    const auto t4 = Clock::now();
    nodex::run_ftr_monte_carlo(
        topo, mc_params, 4, p_src, p_sink, N_SCEN, 20261117ULL, hw_threads, payoffs.data());
    const auto t5 = Clock::now();
    const double mc_ms =
        static_cast<double>(std::chrono::duration_cast<std::chrono::microseconds>(t5 - t4).count()) / 1000.0;

    // 4. BESS Bellman DP (24h x 4 regimes x 181 SoC x 81 actions x 5 reserves)
    std::vector<double> rt_p(24 * 4, 35.0);
    std::vector<double> as_p(24 * 4, 14.0);
    for (int t = 0; t < 24; ++t) {
        rt_p[t * 4 + 0] = -12.0;
        rt_p[t * 4 + 1] = 32.0 + (t >= 15 && t <= 20 ? 25.0 : 0.0);
        rt_p[t * 4 + 2] = 85.0 + (t >= 15 && t <= 20 ? 95.0 : 0.0);
        rt_p[t * 4 + 3] = 480.0 + (t >= 16 && t <= 19 ? 950.0 : 0.0);
        as_p[t * 4 + 0] = 8.0;
        as_p[t * 4 + 1] = 15.0;
        as_p[t * 4 + 2] = 42.0;
        as_p[t * 4 + 3] = 165.0;
    }
    const double deploy_frac[4] = {0.06, 0.10, 0.16, 0.28};
    std::vector<double> trans_p(24 * 16, 0.0);
    for (int t = 0; t < 24; ++t) {
        for (int s = 0; s < 4; ++s) {
            for (int sn = 0; sn < 4; ++sn) {
                trans_p[t * 16 + s * 4 + sn] = (s == sn) ? 0.64 : 0.12;
            }
        }
    }
    std::vector<double> v_tab(25 * 4 * 181);
    std::vector<double> sp_tab(24 * 4 * 181);
    std::vector<double> op_tab(24 * 4 * 181);
    std::vector<double> or_tab(24 * 4 * 181);

    nodex::BessBellmanParams bp{};
    bp.rt_price = rt_p.data();
    bp.as_price = as_p.data();
    bp.as_deploy_frac = deploy_frac;
    bp.trans_prob = trans_p.data();

    const auto t6 = Clock::now();
    nodex::solve_bess_bellman(bp, v_tab.data(), sp_tab.data(), op_tab.data(), or_tab.data());
    const auto t7 = Clock::now();
    const double bellman_ms =
        static_cast<double>(std::chrono::duration_cast<std::chrono::microseconds>(t7 - t6).count()) / 1000.0;

    const double uncong_clears_per_sec = 1e9 / uncong_ns;
    const double cong_clears_per_sec = 1e9 / cong_ns;
    const double mc_scenarios_per_sec = static_cast<double>(N_SCEN) / (mc_ms / 1000.0);

    if (json_mode) {
        std::cout << std::fixed << std::setprecision(2)
                  << "{\n"
                  << "  \"hw_threads\": " << hw_threads << ",\n"
                  << "  \"uncong_cuts\": " << uncong_cuts << ",\n"
                  << "  \"cong_cuts\": " << cong_cuts << ",\n"
                  << "  \"sced_uncongested_ns\": " << uncong_ns << ",\n"
                  << "  \"sced_uncongested_clears_per_sec\": " << uncong_clears_per_sec << ",\n"
                  << "  \"sced_n1_congested_ns\": " << cong_ns << ",\n"
                  << "  \"sced_n1_congested_clears_per_sec\": " << cong_clears_per_sec << ",\n"
                  << "  \"ftr_mc_100k_ms\": " << mc_ms << ",\n"
                  << "  \"ftr_mc_scenarios_per_sec\": " << mc_scenarios_per_sec << ",\n"
                  << "  \"bess_bellman_ms\": " << bellman_ms << "\n"
                  << "}\n";
    } else {
        std::cout << std::fixed << std::setprecision(1)
                  << "=== NODEX C++20 Native Quantitative Benchmark ===\n"
                  << "Hardware threads detected        : " << hw_threads << "\n"
                  << "SCED Uncongested (cuts=" << uncong_cuts << ")        : " << uncong_ns << " ns/solve ("
                  << uncong_clears_per_sec << " clears/sec)\n"
                  << "SCED N-1 Congested (cuts=" << cong_cuts << ")      : " << cong_ns << " ns/solve ("
                  << cong_clears_per_sec << " clears/sec)\n"
                  << "FTR N-1 Monte Carlo (100k scens) : " << mc_ms << " ms ("
                  << mc_scenarios_per_sec << " scenarios/sec)\n"
                  << "BESS Bellman DP (24x4x181x81x5)  : " << bellman_ms << " ms\n";
    }
    return 0;
}
