# Nodex: Technical & Trading Reference Guide

This document covers the physical formulations, optimization duality, and trading mechanics implemented in Nodex. It connects linear DC circuit analysis to DC-OPF, derives Locational Marginal Prices via LP shadow duals, explains structural tail-risk pricing in FTR and storage dispatch, and provides direct interview responses for quantitative and power trading desks.

---

## 1. Network Physics: From Circuit Analysis to DC-OPF (`PTDF` & `LODF`)

### Linear Circuit Equivalence
In nodal analysis of DC linear resistor networks:
$$\mathbf{I} = \mathbf{G}\,\mathbf{V}$$
where $\mathbf{G}$ is the nodal conductance matrix ($1/R$) and $\mathbf{V}$ is the node voltage vector.

High-voltage AC transmission under the DC power flow approximation uses an identical linear structure:
- Replace **Node Voltage $\mathbf{V}$** with **Voltage Phase Angle $\boldsymbol{\theta}$** (measured in radians).
- Replace **Branch Conductance $1/R$** with **Line Series Susceptance $b_\ell = 1/X_\ell$** (where line resistance $R \ll X$ is neglected).
- Replace **Current Injection $\mathbf{I}$** with **Real Power Injection $\mathbf{p} = \mathbf{g} - \mathbf{d}$** (generation minus load at each bus).

Applying Kirchhoff's Current Law at each node yields the linear system:
$$\mathbf{p} = \mathbf{B}\,\boldsymbol{\theta}, \qquad \mathbf{B} = \mathbf{A}^\top \operatorname{diag}(\mathbf{b})\,\mathbf{A}$$
where $\mathbf{A} \in \mathbb{R}^{L \times N}$ is the network branch-to-node incidence matrix ($A_{\ell, u} = 1, A_{\ell, v} = -1$ for line $\ell = (u \to v)$).

Because phase angles are relative, one bus is designated as the slack reference bus ($\theta_0 = 0$). Removing the row and column corresponding to the slack bus produces the invertible reduced matrix $\mathbf{B}_{\text{red}} \in \mathbb{R}^{(N-1) \times (N-1)}$. Defining $\mathbf{X} = \mathbf{B}_{\text{red}}^{-1}$, branch active power flows are given by:
$$\mathbf{f} = \operatorname{diag}(\mathbf{b})\,\mathbf{A}\,\mathbf{X}\,\mathbf{p} = \mathbf{PTDF}\cdot \mathbf{p}$$

### Power Transfer Distribution Factors (PTDF)
Each element $\text{PTDF}_{\ell, i}$ represents the incremental active power flow across line $\ell$ resulting from a 1 MW injection at bus $i$ and withdrawal at the slack reference bus:
$$\text{PTDF}_{\ell, i} = b_\ell \left( X_{u_\ell, i} - X_{v_\ell, i} \right)$$
In physical circuit terms, PTDF acts as a multi-terminal current divider.

### Line Outage Distribution Factors (LODF) & Woodbury Rank-1 Updates
When line $k = (u_k \to v_k)$ disconnects, power redistributes across parallel circuits. Rather than refactoring the complete $\mathbf{B}_{\text{red}}$ matrix for every line contingency, the post-contingency flow on line $\ell$ is calculated using the Sherman-Morrison-Woodbury rank-1 update:
$$f_\ell^{(k)} = f_\ell^0 + \text{LODF}_{\ell, k} \cdot f_k^0$$
where:
$$\text{LODF}_{\ell, k} = \frac{\text{PTDF}_{\ell, u_k} - \text{PTDF}_{\ell, v_k}}{1 - (\text{PTDF}_{k, u_k} - \text{PTDF}_{k, v_k})}$$

If the denominator $1 - \Delta_{k, k} \to 0$, line $k$ is a topological bridge (cut-edge). Its failure partitions the transmission network into isolated islands. Nodex identifies bridge lines during initialization (`cpp/src/grid_physics.cpp`) to prevent numerical divergence.

---

## 2. Market Clearing: SCED Formulation & LP Shadow Duals

### The SCED Linear Program
Independent System Operators (ISOs) solve Security-Constrained Economic Dispatch every five minutes to minimize total generation cost subject to physical grid bounds:
$$\min_{\mathbf{g}} \sum_{g=1}^G c_g g_g$$
subject to:
1. **System Power Balance:** $\sum_{g} g_g - \sum_{i} d_i = 0 \quad (\text{dual multiplier: } \lambda)$
2. **Generator Limits:** $0 \le g_g \le \bar{g}_g \quad (\text{dual multipliers: } \underline{\gamma}_g, \bar{\gamma}_g)$
3. **Transmission Thermal Limits:** $-\bar{\mathbf{f}} \le \mathbf{PTDF}' (\mathbf{g} - \mathbf{d}) \le \bar{\mathbf{f}} \quad (\text{dual multipliers: } \boldsymbol{\mu}^-, \boldsymbol{\mu}^+)$

### LMP Decomposition via the Envelope Theorem
Locational Marginal Price at bus $i$ ($\text{LMP}_i$) is defined as the marginal cost to supply an additional 1 MW of load at bus $i$. By the envelope theorem, this equals the partial derivative of the Lagrangian with respect to demand $d_i$:
$$\text{LMP}_i = \frac{\partial z^*}{\partial d_i} = \lambda - \sum_{\ell=1}^L (\mu_\ell^+ - \mu_\ell^-)\,\text{PTDF}'_{\ell, i}$$
- **System Marginal Energy ($\lambda$):** The unconstrained system-wide marginal generation cost.
- **Congestion Component ($-\sum_\ell \mu_\ell \text{PTDF}'_{\ell, i}$):** The marginal cost of line congestion induced by moving power to bus $i$.

### Physical Drivers of Negative and Scarcity Pricing
- **Negative LMPs:** Federal Production Tax Credits (PTCs) provide renewable generators subsidies of roughly \$20–\$26/MWh. Subsidized wind facilities can profitably bid down to `-$21/MWh`. When transmission lines out of export corridors bind ($\mu^+ > 0$), adding 1 MW of local demand relieves the export constraint, allowing subsidized zero-marginal-cost generation to displace higher-cost gas elsewhere. Consequently, local nodal prices settle negative (e.g., `-$17.50/MWh`).
- **Scarcity Pricing:** When transmission corridors into import-constrained load centers (e.g., Houston) reach thermal capacity, generation from low-cost baseload units cannot access the load. The ISO must dispatch fast-start gas peakers ($c_g \approx \$150\text{–}\$365/\text{MWh}$) or invoke administrative scarcity pricing up to the Value of Lost Load (VOLL = \$5,000/MWh).

### Custom C++20 Lazy-Cut Dual Simplex vs General LP Solvers
General LP libraries (such as HiGHS or CLP) instantiate and factorize all transmission constraints ($2L$) simultaneously. In practice, over 90% of transmission limits are non-binding during any given interval.

Nodex implements a two-stage solver (`cpp/src/sced_simplex.cpp`):
1. **Merit-Order Fast Path:** Sorts available generators by offer price ($O(K \log K)$). If unconstrained merit dispatch satisfies all line flow limits, the solve completes in **1.20 µs**.
2. **Lazy-Cut Bounded-Variable Dual Simplex:** When thermal limits are violated, a stack-allocated tableau (zero dynamic memory allocations) introduces only binding constraints as cuts ($2..6$ rows). The solver pivots to dual feasibility in **9.43 µs**, executing **245.2x faster** than SciPy HiGHS (`2.31 ms`) while maintaining identical shadow price duals ($<10^{-6}$ tolerance).

---

## 3. Trading Sleeves & Operational Mechanics

### Sleeve A: FTR Contingency Pricing & Mean-CVaR95 Allocation (`ftr_portfolio.py`)
- **Contract Specification:** A Financial Transmission Right (FTR) obligation pays the hourly difference in Day-Ahead LMPs between a sink and source node:
  $$\text{Payoff} = \sum_{t=1}^T (\text{LMP}_{\text{sink}, t} - \text{LMP}_{\text{source}, t}) - \text{Auction Price}$$
- **Failure Mode of Historical Mean-Variance:** Trailing Day-Ahead auction prices reflect intact network operations where lines rarely bind. Historical averages ignore low-probability N-1 line outages. In hot summer conditions, a single 345kV line failure reroutes flows through parallel paths according to LODFs, causing localized LMP spikes of several thousand dollars. Traders shorting congested paths based on trailing averages suffer extreme negative skewness (`-6.53` skew, `-$27.5k` PnL, `-3.67` Sharpe).
- **Structural Monte Carlo & CVaR Optimization:** Nodex simulates 100,000 correlated scenarios across temperature, gas prices, and heat-correlated transmission contingencies using a multi-threaded C++20 engine (`475 ms` solve time). Portfolios are optimized using a Rockafellar-Uryasev Mean-CVaR95 linear program, bounding 95% tail losses and capturing `+7.14` positive skew (`+$7.28M` PnL, `2.77` Sharpe).

### Sleeve B: Endogenous DART Virtual Bidding (`dart_virtuals.py`)
- **Virtual Order Types:**
  - **Increment Offer (INC):** Virtual generation. Sells in the Day-Ahead market and buys back in Real-Time ($\text{PnL} = \text{DA} - \text{RT}$). Shifts the Day-Ahead clearing price downward.
  - **Decrement Bid (DEC):** Virtual demand. Buys in the Day-Ahead market and sells back in Real-Time ($\text{PnL} = \text{RT} - \text{DA}$). Shifts the Day-Ahead clearing price upward.
- **Endogenous Impact & Capacity Decay:** Bids clear inside the Day-Ahead SCED LP, changing line flows. Sizing bids independently across nodes that share similar shift factors onto the same transmission interface concentrates volume onto identical constraints, pushing clearing prices against the position. Nodex applies sequential portfolio-aware sizing to model clearing feedback. Strategy edge peaks at `15 MW/signal` (`+$1.60M`) and decays to `-$1.71M` at `42 MW/signal`.
- **Regulatory Safeguard (FERC 18 CFR § 1c.1):** Submitting unprofitable virtual positions to manipulate transmission congestion and inflate cross-product FTR settlement values violates market anti-manipulation rules. Nodex imposes an elevated profitability hurdle (`$1.65/MWh` vs `$1.10/MWh`) on virtual bids submitted at nodes with active FTR holdings.

### Sleeve C: Battery Storage (BESS) Co-Optimization & Tolling Structuring (`bess_tolling.py`)
- **Stochastic Dynamic Programming:** Battery dispatch is formulated as a finite-horizon Markov Decision Process across four price regimes (Curtailment, Normal, Congested, Scarcity). Backward induction over hours $t = 23 \dots 0$ determines the value function:
  $$V_t(e, s) = \max_{a, r_{\text{up}}} \left[ R(a, r_{\text{up}}; P_t^{\text{RT}}, P_t^{\text{AS}}) - C_{\text{deg}}(a) + \sum_{s'} \Pi_t(s' \mid s)\,V_{t+1}(e', s') \right]$$
- **Negative Marginal Value of State of Charge:** Under severe wind curtailment (`-$15/MWh`), unfilled storage capacity possesses negative marginal value ($\partial V / \partial \text{SoC} \approx -\$13.12/\text{MWh}$). Headroom acts as a call option to be compensated for absorbing excess energy.
- **Net-of-Toll Evaluation:** Storage facilities carry substantial fixed lease obligations. Nodex deducts a trailing market tolling rate of `$4.79/kW-month` (`$15,951/day`) from dispatch cash flows. Net of toll, the storage strategy achieves `+$2.43M` alpha (`3.12` Sharpe, `24.2%` win rate, `+5.33` skew) and captures `63.1%` of an ex-post perfect-information oracle ($4.34M gross margin).
- **Duration Structuring:** Solving the Bellman DP across 1-hour (100 MWh), 2-hour (200 MWh), and 4-hour (400 MWh) configurations yields break-even lease rates of `$9.03/kW-mo`, `$13.38/kW-mo`, and `$16.76/kW-mo`, illustrating diminishing marginal returns per unit of storage duration.

---

## 4. Desk Power Greeks & Risk Management (`risk_greeks.py`)

1. **Gas Marginal Heat-Rate Delta:**
   $$\Delta_{\text{gas}} = \frac{\partial \Pi}{\partial P_{\text{gas}}} \quad (+\$1,749/\text{hr per } +\$1/\text{MMBtu})$$
   Because marginal peaking generators burn natural gas while base wind has zero heat rate, higher gas prices steepen the generation supply curve and expand inter-zonal spreads.
2. **Physical Load Gamma:**
   $$\Gamma_{\text{load}} = \frac{\partial^2 \Pi}{\partial D_{\text{sys}}^2} \quad (+\$505.65/\text{hr per } (+100\text{ MW})^2)$$
   The supply stack transitions convexly from low-cost baseload to expensive peakers and scarcity pricing, creating positive load gamma for a long-congestion and storage portfolio.
3. **Transmission Outage Jump Risk vs Continuous Fuel Drift:**
   Regressing daily portfolio returns against front-month Henry Hub gas futures produces a `0.0%` reduction in PnL variance (`$417.3k` vs `$422.2k`). Portfolio variance in nodal electricity markets is dominated by discrete N-1 transmission jumps rather than continuous fuel price movements.

---

## 5. Technical Interview Questions & Reference Responses

### 1. "How do Locational Marginal Prices relate to linear programming duality?"
> "Every five minutes, ISOs solve a Security-Constrained Economic Dispatch linear program to minimize total generation cost subject to power balance, generator capacities, and thermal line limits. By the envelope theorem, the Locational Marginal Price at bus $i$ equals the partial derivative of the optimal dispatch cost with respect to local demand. It decomposes into the system energy balance multiplier $\lambda$ minus the sum of transmission constraint shadow prices $\mu_\ell$ weighted by line-to-bus power transfer distribution factors $\text{PTDF}_{\ell, i}$."

### 2. "Why does naive mean-variance allocation fail in FTR trading?"
> "Historical Day-Ahead auction prices reflect normal operating conditions where transmission lines rarely bind. Pricing FTRs solely on trailing historical spreads underestimates the tail risk of N-1 transmission outages. When a high-voltage line trips, power redistributes instantaneously across parallel circuits based on Line Outage Distribution Factors. Shorting an import corridor because historical spreads appear narrow exposes the desk to catastrophic negative tail risk when an outage occurs. We use a multi-threaded Monte Carlo simulation over correlated outage states and optimize allocation via a Rockafellar-Uryasev Mean-CVaR95 program to bound 95% tail risk."

### 3. "How did your C++20 solver achieve a 245x speedup over HiGHS?"
> "Standard LP solvers allocate dynamic memory and factorize the entire constraint matrix with all $2L$ thermal limits upfront. In DC-OPF, the majority of lines never bind. We first check an uncongested merit-order dispatch in $O(K \log K)$ time, which solves in 1.20 microseconds. If line limits are violated, our solver adds only the binding constraints as lazy cuts into a stack-allocated bounded-variable dual simplex tableau. Congested problems resolve in 9.43 microseconds, avoiding dynamic memory allocation and producing exact shadow duals matching HiGHS to within $10^{-6}$."

### 4. "Why can the shadow value of battery state of charge become negative?"
> "Under severe renewable oversupply, wind generators bid negative prices (down to `-$21/MWh`) to retain federal Production Tax Credits. When export transmission lines bind, local real-time LMPs drop negative. In that regime, unfilled battery capacity allows the asset to get paid for charging. The marginal value of stored energy $\partial V / \partial \text{SoC}$ flips negative (to `-$13.12/MWh`), reflecting the opportunity cost of having an already-full battery."

### 5. "What is the difference between gross asset margin and net tolling alpha?"
> "Reporting battery dispatch revenue without accounting for capital lease costs overstates trading skill. In power markets, trading desks lease assets through tolling agreements priced in dollars per kilowatt-month. We calibrate a market tolling lease at `$4.79/kW-month` ($15,951/day) against trailing history. Subtracting this fixed carrying cost transforms the storage sleeve into a convex option portfolio with a 24.2% win rate, `+5.33` skewness, and a 3.12 net Sharpe ratio, capturing 63.1% of an ex-post perfect-information oracle."

---

## 6. Repository Layout

```
nodex/
├── cpp/
│   ├── include/nodex/     # C++20 headers (grid_physics, sced_simplex, ftr_mc, bess_bellman)
│   └── src/               # Native implementations with C-ABI export
├── src/nodex/
│   ├── native.py          # ctypes wrapper around libnodex_core.dylib/.so
│   ├── network.py         # 24-bus network topology and PTDF generation
│   ├── sced_solver.py     # Python interface comparing HiGHS vs native C++
│   ├── market_simulator.py# 180-day causal DA/RT market environment
│   ├── strategies/
│   │   ├── ftr_portfolio.py   # Mean-CVaR95 FTR auction allocation
│   │   ├── dart_virtuals.py   # Endogenous SCED virtual bidding & FERC guard
│   │   └── bess_tolling.py    # Bellman dynamic program & tolling structurer
│   ├── risk_greeks.py     # Gas Delta, Load Gamma, and factor regressions
│   ├── iso_connector.py   # Live NYISO OASIS parser and empirical backtester
│   ├── backtest.py        # 120-day walk-forward accounting
│   ├── export_dashboard.py# Zero-dependency HTML5 dashboard generator
│   └── run_pipeline.py    # End-to-end execution script
└── tests/                 # Verification suite (13/13 passing)
```
