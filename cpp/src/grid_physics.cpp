#include "nodex/grid_physics.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace nodex {

bool compute_grid_topology(
    int n_buses,
    int n_lines,
    const int* from_bus,
    const int* to_bus,
    const double* susceptance,
    const double* fmax,
    GridTopology& out) {
    if (n_buses < 2 || n_buses > MAX_BUSES || n_lines < 1 || n_lines > MAX_LINES) {
        return false;
    }

    out = GridTopology{};
    out.n_buses = n_buses;
    out.n_lines = n_lines;

    std::array<double, MAX_BUSES * MAX_BUSES> B{};
    for (int l = 0; l < n_lines; ++l) {
        const int u = from_bus[l];
        const int v = to_bus[l];
        if (u < 0 || u >= n_buses || v < 0 || v >= n_buses || u == v) {
            return false;
        }
        if (susceptance[l] <= 0.0 || fmax[l] < 0.0) {
            return false;
        }
        out.from_bus[l] = u;
        out.to_bus[l] = v;
        out.susceptance[l] = susceptance[l];
        out.fmax[l] = fmax[l];

        B[u * n_buses + u] += susceptance[l];
        B[v * n_buses + v] += susceptance[l];
        B[u * n_buses + v] -= susceptance[l];
        B[v * n_buses + u] -= susceptance[l];
    }

    // Invert reduced (n_buses - 1) x (n_buses - 1) nodal susceptance matrix B[1:, 1:]
    const int m = n_buses - 1;
    std::array<double, MAX_BUSES * MAX_BUSES> A_mat{};
    std::array<double, MAX_BUSES * MAX_BUSES> A_inv{};
    for (int i = 0; i < m; ++i) {
        for (int j = 0; j < m; ++j) {
            A_mat[i * m + j] = B[(i + 1) * n_buses + (j + 1)];
        }
        A_inv[i * m + i] = 1.0;
    }

    for (int col = 0; col < m; ++col) {
        int piv_row = col;
        double max_val = std::abs(A_mat[col * m + col]);
        for (int r = col + 1; r < m; ++r) {
            const double cand = std::abs(A_mat[r * m + col]);
            if (cand > max_val) {
                max_val = cand;
                piv_row = r;
            }
        }
        if (max_val < 1e-11) {
            return false;  // Disconnected graph
        }
        if (piv_row != col) {
            for (int j = 0; j < m; ++j) {
                std::swap(A_mat[col * m + j], A_mat[piv_row * m + j]);
                std::swap(A_inv[col * m + j], A_inv[piv_row * m + j]);
            }
        }
        const double inv_piv = 1.0 / A_mat[col * m + col];
        for (int j = 0; j < m; ++j) {
            A_mat[col * m + j] *= inv_piv;
            A_inv[col * m + j] *= inv_piv;
        }
        for (int r = 0; r < m; ++r) {
            if (r == col) continue;
            const double factor = A_mat[r * m + col];
            if (std::abs(factor) < 1e-16) continue;
            for (int j = 0; j < m; ++j) {
                A_mat[r * m + j] -= factor * A_mat[col * m + j];
                A_inv[r * m + j] -= factor * A_inv[col * m + j];
            }
        }
    }

    std::array<double, MAX_BUSES * MAX_BUSES> X{};
    for (int i = 0; i < m; ++i) {
        for (int j = 0; j < m; ++j) {
            X[(i + 1) * n_buses + (j + 1)] = A_inv[i * m + j];
        }
    }

    for (int l = 0; l < n_lines; ++l) {
        const int u = out.from_bus[l];
        const int v = out.to_bus[l];
        const double b = out.susceptance[l];
        for (int i = 0; i < n_buses; ++i) {
            out.ptdf[l * n_buses + i] = b * (X[u * n_buses + i] - X[v * n_buses + i]);
        }
    }

    // Exact Sherman-Morrison-Woodbury Line Outage Distribution Factors (LODF)
    for (int k = 0; k < n_lines; ++k) {
        const int uk = out.from_bus[k];
        const int vk = out.to_bus[k];
        const double ptdf_kk = out.ptdf[k * n_buses + uk] - out.ptdf[k * n_buses + vk];
        const double denom = 1.0 - ptdf_kk;
        if (std::abs(denom) < 1e-8) {
            out.is_bridge[k] = 1;
            for (int l = 0; l < n_lines; ++l) {
                out.lodf[l * n_lines + k] = 0.0;
            }
        } else {
            out.is_bridge[k] = 0;
            for (int l = 0; l < n_lines; ++l) {
                if (l == k) {
                    out.lodf[l * n_lines + k] = -1.0;
                } else {
                    const double ptdf_lk = out.ptdf[l * n_buses + uk] - out.ptdf[l * n_buses + vk];
                    out.lodf[l * n_lines + k] = ptdf_lk / denom;
                }
            }
        }
    }

    return true;
}

void compute_post_outage_ptdf(
    const GridTopology& topo,
    int outage_line,
    double* out_ptdf) {
    const int n_buses = topo.n_buses;
    const int n_lines = topo.n_lines;
    if (outage_line < 0 || outage_line >= n_lines || topo.is_bridge[outage_line]) {
        std::memcpy(out_ptdf, topo.ptdf.data(), static_cast<std::size_t>(n_lines * n_buses) * sizeof(double));
        return;
    }

    for (int l = 0; l < n_lines; ++l) {
        if (l == outage_line) {
            for (int i = 0; i < n_buses; ++i) {
                out_ptdf[l * n_buses + i] = 0.0;
            }
        } else {
            const double lodf_lk = topo.lodf[l * n_lines + outage_line];
            for (int i = 0; i < n_buses; ++i) {
                out_ptdf[l * n_buses + i] =
                    topo.ptdf[l * n_buses + i] + lodf_lk * topo.ptdf[outage_line * n_buses + i];
            }
        }
    }
}

}  // namespace nodex
