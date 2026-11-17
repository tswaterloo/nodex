# NODEX Trader Masterclass & Interview Study Guide (Written for Tanush)

Everything in `Nodex` connects directly to **1st/2nd-year Waterloo Electrical Engineering**, **poker/game-theory EV intuition**, and **real institutional trading mechanics**. Use this guide to understand every module inside-out so you can talk circles around CS/Finance kids who only know equity pairs trading.

---

## 1. From Waterloo EE Circuits to DC-OPF (`PTDF` & `LODF`)

In your Waterloo circuits courses, you solved DC resistor networks using **Nodal Analysis**:
$$\mathbf{I} = \mathbf{G}\,\mathbf{V}$$
where $G$ is the conductance matrix ($1/R$) and $\mathbf{V}$ is nodal voltage.

An AC high-voltage transmission grid under the **DC Power Flow** approximation is mathematically identical:
- Replace **Voltage $\mathbf{V}$** with **Voltage Phase Angle $\boldsymbol{\theta}$**
- Replace **Conductance $1/R$** with **Line Susceptance $b_\ell = 1/X_\ell$**
- Replace **Current Injection $\mathbf{I}$** with **Real Power Injection $\mathbf{p} = \mathbf{g} - \mathbf{d}$** (Generation minus Demand)

So KCL + Ohm's Law across a 24-bus grid is literally:
$$\mathbf{p} = \mathbf{B}\,\boldsymbol{\theta}, \qquad \mathbf{B} = \mathbf{A}^\top \operatorname{diag}(\mathbf{b})\,\mathbf{A}$$
Wait: just like picking **Ground (`0 V`)** in a circuit, power angles are relative, so we pick Bus `0` as the **Slack Bus** ($\theta_0 = 0$) and invert the reduced $(N-1)\times(N-1)$ matrix $\mathbf{B}_{\text{red}}$ to get $\mathbf{X}$.

Then line flows $\mathbf{f} = \operatorname{diag}(\mathbf{b})\,\mathbf{A}\,\mathbf{X}\,\mathbf{p} = \mathbf{PTDF}\cdot \mathbf{p}$!
- **What is $\text{PTDF}_{\ell, i}$ in plain English?**
  *"If I inject `1 MW` at bus `i` and withdraw `1 MW` at the slack bus, how many MW flow across line $\ell$?"* (Kirchhoff current divider!).
- **What is `LODF` ($\text{Line Outage Distribution Factor}$) in EE terms?**
  It's **Thévenin's Theorem / Sherman-Morrison-Woodbury rank-1 perturbation**! When line $k=(u_k \to v_k)$ trips open-circuit, its pre-outage flow $f_k^0$ instantly splits across parallel paths in proportion to $\text{LODF}_{\ell, k} = \frac{\text{PTDF}_{\ell, u_k} - \text{PTDF}_{\ell, v_k}}{1 - (\text{PTDF}_{k, u_k} - \text{PTDF}_{k, v_k})}$ without re-inverting $\mathbf{B}$ from scratch!
  - If denominator $1 - \Delta_{k,k} \approx 0$, line $k$ is a **bridge (cut-edge)**: removing it islands the grid! ([`cpp/src/grid_physics.cpp`](../cpp/src/grid_physics.cpp) detects bridges automatically.)

---

## 2. Why Nodal Power Prices (`LMP`) Are LP Shadow Duals

Every 5 minutes, ERCOT/PJM/NYISO runs **Security-Constrained Economic Dispatch (SCED)**: minimize total generation cost $\sum c_g g_g$ subject to:
1. System power balance $\sum g_g = \sum d_i$ (dual multiplier = **$\lambda$**, System Energy Price),
2. Generator bounds $0 \le g_g \le \bar{g}_g$,
3. Thermal line limits $-\bar{f}_\ell \le \text{PTDF}'_\ell (\mathbf{g} - \mathbf{d}) \le +\bar{f}_\ell$ (dual multipliers $\mu_\ell^+, \mu_\ell^-$ = **Shadow Congestion Prices**).

By the **Envelope Theorem** (the exact partial derivative of optimal dispatch cost $z^*(\mathbf{d})$ with respect to `1 MW` extra demand at bus $i$):
$$\text{LMP}_i = \frac{\partial z^*}{\partial d_i} = \lambda - \sum_{\ell=1}^L (\mu_\ell^+ - \mu_\ell^-)\,\text{PTDF}'_{\ell, i}$$

### Why does West Texas wind print `-$17/MWh` while Houston prints `+$150/MWh`?
- Federal Production Tax Credits (PTCs) subsidize wind around `~$20–$26/MWh`, so West wind farms profitably bid **`-$21/MWh`** to keep spinning.
- When West export lines bind ($\mu^+ > 0$), serving an extra `1 MW` *at* West (`Bus 0`) relieves export congestion, allowing `1 MW` more of `-21 $/MWh` wind to run instead of burning `+35 $/MWh` gas—so $\text{LMP}_{\text{West}} = -\$17.50/\text{MWh}$!
- Meanwhile, serving `1 MW` at Houston (`Bus 15`) tightens the congested North-to-Houston 345kV corridor, forcing high-heat-rate Houston peakers online ($\text{LMP}_{\text{Houston}} = +\$150\text{–}\$4,600/\text{MWh}$).

### Why did our C++20 solver beat SciPy `HiGHS` by ~245x?
General LP solvers allocate dynamic memory and factorize all `(1 + 2L) × (G + N + 2L)` constraints upfront. In DC-OPF, 85–100% of transmission limits never bind! Our [`cpp/src/sced_simplex.cpp`](../cpp/src/sced_simplex.cpp):
1. Sorts active generators in merit order (`O(K log K)`): if unconstrained flows satisfy all thermal limits, we finish immediately (`cuts=0`, `~1.20 µs`; congested N-1 takes `~9.43 µs`!).
2. Otherwise uses a **stack-allocated** (zero `malloc`) **Lazy-Cut Bounded-Variable Dual Simplex**, adding ONLY violated lines one row at a time (`cuts ≈ 2..6`), maintaining dual optimality at every pivot and extracting exact dual LMPs directly from reduced costs $\bar{c}[s_r]$ of cut slacks.

---

## 3. The Three Trading Sleeves & Real Trader Intuition

### Sleeve A: N-1 FTR Pricing & Mean-CVaR95 (`ftr_portfolio.py`)
- **What is an FTR Obligation?** A monthly swap paying $(\text{LMP}_{\text{sink}} - \text{LMP}_{\text{source}})$ per MW every hour minus the monthly auction clearing price.
- **Why do naive traders blow up (The GreenHat Energy Collapse)?** Historical Day-Ahead FTR averages look mild because N-0 DA rarely triggers cascading scarcity. If a trader shorts `North -> Houston` based on small trailing DA averages, a summer heatwave N-1 trip on one 345kV line pushes flows onto parallel corridors via Woodbury LODF, causing LMP spikes of `$500–$5,000/MWh`—turning a small carry trade into catastrophic negative skewness.
- **What Nodex does:** Runs multi-threaded deterministic C++20 `xoshiro256++` Monte Carlo across correlated `(temp, wind, solar, gas)` shocks + heat-correlated N-1 outages, then solves a **Rockafellar-Uryasev Mean-CVaR95 LP** to size paths within strict 95% tail loss caps.

### Sleeve B: Endogenous DART Virtual Bidding (`dart_virtuals.py`)
- **INC vs DEC:**
  - **INC (Virtual Supply):** Sell in DA, buy back in RT $\implies \text{DA} - \text{RT}$. Pushes DA price **DOWN**.
  - **DEC (Virtual Demand):** Buy in DA, sell back in RT $\implies \text{RT} - \text{DA}$. Pushes DA price **UP**.
- **Trader Insight (Portfolio Coupling & Capacity Decay):** Both INCs and DECs move the DA clearing price *against yourself*! Worse, Buses `14, 15, 16` inside Houston share almost identical shift factors onto the same `North -> Houston` lines. If you size each bus independently, you slam 3x size into one constraint, jump across a peaker step in the supply stack, and destroy your own edge (`Capacity Curve` peaks around `15 MW/signal` and craters negative past `42 MW/signal`!).
- **FERC Anti-Manipulation Guard (18 CFR § 1c.1):** Regulators prosecute funds that deliberately lose money on virtual bids to spike congestion and boost a correlated FTR book. Our guard enforces a stricter standalone positive edge hurdle (`$1.65/MWh` vs `$1.10/MWh`) on FTR-linked nodes.

### Sleeve C: ERCOT RTC+B Stochastic Bellman BESS Tolling (`bess_tolling.py`)
- **Think of Poker / Chess Backward Induction:** At hour `t=23`, you know what remaining State of Charge (SoC) is worth. Step backward `t = 22 -> 0` across 4 Markov price regimes (`Curtailment`, `Normal`, `Congested`, `Scarcity`):
  $$V_t(e, s) = \max_{a, r_{\text{up}}} \left[ R(a, r_{\text{up}}; P_t^{\text{RT}}, P_t^{\text{AS}}) - \text{Deg}(a, r_{\text{up}}) + \sum_{s'} \Pi_t(s' \mid s)\,V_{t+1}(e', s') \right]$$
- **Two killer trader takeaways:**
  1. **Shadow Value $\partial V/\partial \text{SoC}$ turns NEGATIVE (`-$13/MWh`) under curtailment:** When RT price is `-$15/MWh`, empty space in your battery is a revenue-producing call option to get paid for charging!
  2. **Gross Asset Yield vs Net Tolling Alpha:** Power funds rarely own steel without pricing the **Tolling Lease Strike (`$/kW-month`)**. By deducting a competitive lease fee anchored to deterministic LP value, the BESS sleeve behaves like a **real convex option book** (paying small daily carry/toll on calm days and harvesting huge right-tail spikes during scarcity & ancillary co-optimization).
- **Duration Structuring (`1h` vs `2h` vs `4h`):** Battery developers ask traders what duration to build. Using C++20 Bellman DP across 100/200/400 MWh proves **diminishing marginal returns per kWh** (`1h` captures peak spikes + Regulation capacity, while `4h` adds far less marginal `$/kWh-yr`).

---

## 4. Desk Power Greeks & Cross-Hedging (`risk_greeks.py`)

Just like an options trader tracks $\Delta, \Gamma, \mathcal{V}$, a power trader manages:
1. **Natural Gas Heat-Rate Delta (`$/hr per +$1/MMBtu`):** Because marginal Houston peakers have high heat rates (`10–14 MMBtu/MWh`) while West Wind is `0` heat rate, higher Henry Hub gas widens `West -> Houston` spreads. Crucially, dynamic daily Henry Hub regression reduces OOS variance by `0.0%`—proving OOS book variance is jump-dominated (`N-1` outages) rather than smooth linear gas drift!
2. **Smoothed Supply-Stack Load Gamma (`> 0`):** Because generation costs convexify sharply from Nuclear (`$6`) → CCGT (`$26`) → Peakers (`$195–$365`) → VOLL (`$5,000`), an unhedged long-congestion + storage book is **structurally long Load Gamma** (`+$505.65/hr` per `(+100 MW)²`)!
3. **N-1 Tie Jump Matrix:** Exact instantaneous `$/hr` P&L impact if any single inter-zonal 345kV line trips.

---

## 5. Interview Pitch Scripts (Memorize These)

### 30-Second Pitch (Coffee Chat / Cold Call)
> *"Instead of equity pairs or a basic matching engine, I built **Nodex** in C++20 and Python—a full nodal power trading engine modeled on ERCOT and validated on 1,488 hours of live NYISO Summer 2026 prices. I wrote a zero-allocation lazy-cut dual simplex SCED solver from scratch that clears 24-bus DC-OPF in 9.4 microseconds, 245x faster than SciPy HiGHS, with exact Woodbury N-1 outage sensitivity. On top of that, I built three zero-leakage walk-forward sleeves: Mean-CVaR95 N-1 FTR pricing, endogenous-impact DART virtuals with a capacity decay study, and an ERCOT RTC+B Bellman battery co-optimizer priced net of a $/kW-month tolling lease."*

### 2-Minute Resume Walkthrough (Trading Screen)
1. **Physics & Engine (25s):** Explain `PTDF` / `LODF` (nodal circuits -> power flow), lazy-cut dual simplex avoiding full `2L` constraints (`1.20 µs` uncongested, `9.43 µs` congested), and `<1e-6` LMP parity verified vs `HiGHS` + Envelope Theorem.
2. **FTR & Virtuals (40s):** Contrast GreenHat naive historical DA FTR shorts (`-6.53` negative tail skew) vs structural N-1 Monte Carlo Mean-CVaR95 (`+7.14` positive skew). Explain how virtual DEC/INC bids re-clear the Day-Ahead LP simultaneously, causing strategy capacity to peak around `15 MW/signal` (`+$1.60M`) and decay negative past `42 MW`.
3. **BESS Tolling & Power Greeks (40s):** Explain why deterministic forecast LP undervalues storage relative to Markov Bellman DP (`∂V/∂SoC` negative under curtailment + Reg-Up/RRS co-optimization), how subtracting a competitive `$/kW-month` toll turns it into a true convex option trading book (`3.12` net Sharpe, `24.2%` win rate), and why linear HH gas hedging gives `0%` variance reduction when tail variance comes from N-1 jumps.
4. **Verification (15s):** Mention zero-leakage invariance tests (corrupting future prices `10x` gives `0.0` change on prior OOS PnL), bit-reproducible multi-threaded C++ MC, and live 62-day (`1,488h`) NYISO Jul–Aug 2026 empirical validation (`6.36` Zone J BESS Sharpe, while naive trailing-mean virtuals lost `-$37.9k`).

---

## 6. Codebase Map (Know Where Everything Lives)

- `cpp/src/grid_physics.cpp` — Nodal susceptance $B_{\text{red}}^{-1}$, `PTDF`, bridge detection, Woodbury `LODF`.
- `cpp/src/sced_simplex.cpp` — Uncongested merit-order fast path + stack-allocated Lazy-Cut Dual Simplex.
- `cpp/src/ftr_monte_carlo.cpp` — Thread-deterministic `xoshiro256++` correlated N-1 scenario pricer.
- `cpp/src/bess_bellman.cpp` — Backward-induction stochastic BESS energy + AS reserve DP.
- `src/nodex/market_simulator.py` — 180-day causal DA/RT + ORDC ancillary simulator.
- `src/nodex/strategies/ftr_portfolio.py` — Monthly FTR auction pricer + Rockafellar-Uryasev Mean-CVaR95 LP.
- `src/nodex/strategies/dart_virtuals.py` — Causal Ridge signals + sequential portfolio endogenous SCED sizing + FERC guard.
- `src/nodex/strategies/bess_tolling.py` — Causal pre-interval RTC+B offer curve clearing + `$/kW-month` tolling & 1h/2h/4h duration structurer.
- `src/nodex/risk_greeks.py` — Gaussian-smoothed Load Delta/Gamma, Gas Heat-Rate Delta + HH cross-hedge, N-1 tie jump matrix.
- `src/nodex/iso_connector.py` — NYISO OASIS monthly ZIP / daily CSV parser, 5-min to hourly aggregator, Zone J BESS + `WEST->NYC` DART backtester.
- `src/nodex/export_dashboard.py` — Generates zero-CDN 5-tab `dashboard/index.html` and `docs/index.html` (with live JS Dual Simplex & Prop Trader Seat game).
