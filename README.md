# Nodex: Nodal Power Grid Congestion, N-1 FTR Pricing & Bellman BESS Engine

A C++20 and Python quantitative power trading system calibrated to a 24-bus, 38-line, 32-generator transmission topology modeled after ERCOT (West renewable generation, North hub, Houston load pocket, and South coast). The platform includes physical DC optimal power flow (DC-OPF), N-1 transmission contingency pricing, endogenous market impact modeling, real-time battery storage co-optimization, desk power Greeks, and an interactive 5-tab trading cockpit ([`docs/index.html`](docs/index.html) / [`dashboard/index.html`](dashboard/index.html)).

The system is validated across a 120-day zero-leakage walk-forward out-of-sample simulation and 1,488 hours of empirical Summer 2026 NYISO nodal market data.

---

## System Design & Mathematical Formulation

Power grid operations and electricity markets differ fundamentally from continuous equity or derivative markets due to transmission constraints, non-storable flow physics, and five-minute clearing auctions:

1. **Locational Marginal Pricing (LMP) via Convex Duality**
   Every five minutes, system operators clear Security-Constrained Economic Dispatch (SCED). Locational Marginal Prices ($\text{LMP}_i$) are derived from the dual multipliers of the power balance and line flow constraints using the envelope theorem:
   $$\text{LMP}_i = \frac{\partial z^*}{\partial d_i} = \lambda - \sum_{\ell=1}^L (\mu_\ell^+ - \mu_\ell^-)\,\text{PTDF}'_{\ell, i}$$
   where $\lambda$ is the system energy price, $\mu_\ell^\pm$ are transmission shadow prices, and $\text{PTDF}_{\ell, i}$ is the power transfer distribution factor from bus $i$ to line $\ell$.

2. **N-1 Contingencies & Asymmetric Tail Risk**
   Unplanned transmission line outages redistribute power across parallel paths based on Line Outage Distribution Factors ($\text{LODF}$), calculated via the Sherman-Morrison-Woodbury rank-1 formula. Naive historical mean-variance FTR allocations that price contracts using trailing Day-Ahead spreads fail to capture low-probability line trips, producing heavy negative skewness (`-6.53` skew, `-$27.5k` PnL, `-3.67` Sharpe). Structural N-1 Monte Carlo simulation paired with a Rockafellar-Uryasev Mean-CVaR95 linear program models these tail distributions directly, achieving `+7.14` positive skew (`+$7.28M` PnL, `2.77` Sharpe).

3. **Endogenous Impact & Capacity Decay in Virtual Arbitrage**
   Day-Ahead virtual transactions (INCs and DECs) shift dispatch points on binding transmission interfaces. Sizing orders independently across electrically adjacent nodes causes cross-bus self-competition, rapidly eroding trade margin. Nodex implements a sequential portfolio-aware SCED sizer with a regulatory safeguard under FERC 18 CFR § 1c.1, yielding `+$810.8k` (`+$7.77/MWh`). Out-of-sample sweeps identify optimal capacity at `15 MW/signal` (`+$1.60M`), decaying to `-$1.71M` at `42 MW/signal`.

4. **BESS Co-Optimization & Tolling Valuation**
   Battery energy storage systems operating under Real-Time Co-optimization (RTC+B) dispatch energy and ancillary services (Regulation Up and Responsive Reserves). Dispatch bids are determined causally via backward-induction Bellman dynamic programming on the marginal value of state of charge ($\partial V / \partial \text{SoC}$). Asset returns are evaluated net of a trailing market tolling lease at `$4.79/kW-month` (`$15,951/day`), delivering `+$2.43M` net alpha (`3.12` Sharpe, `24.2%` win rate, `+5.33` skew) and capturing `63.1%` of an ex-post perfect-information oracle ($4.34M gross margin).

---

## C++20 Benchmarks (`arm64` Apple Silicon, 8 Threads)

Measured from [`artifacts/latest_results.json`](artifacts/latest_results.json):

| Kernel / Workload | Measured Latency | Throughput | Speedup vs Baseline |
| :--- | :--- | :--- | :--- |
| **SCED Uncongested Fast Path** (`cuts=0`, 24 buses) | `1,202 ns` (`1.20 µs`) | `831,918 clears/sec` | — |
| **SCED N-1 Congested** (`cuts=5`, 24 buses, 38 lines) | `9,434 ns` (`9.43 µs`) | `105,999 clears/sec` | **`245.2x` faster** than Python `SciPy HiGHS` (`2.31 ms`) |
| **100,000-Scenario N-1 FTR Monte Carlo** (8 threads) | `475.3 ms` | `210,410 scenarios/sec` | Deterministic (`0.0` diff vs 1-thread) |
| **BESS Stochastic Bellman DP** (`24×4×181×81×5`) | `63.1 ms` | Full daily surface | Re-calibrated weekly online |

---

## 120-Day (2,880-Hour) Out-of-Sample Performance

Days `0..59` (`1,440` hours) are used strictly for initial model calibration. All strategies execute causally with zero look-ahead across out-of-sample Days `60..179`:

| Portfolio Sleeve / Benchmark | 120d OOS PnL | Ann. Sharpe | Sortino | Max Drawdown | Win Rate | Characteristics |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Combined Desk Book (Net of Toll)** | **`$10,517,433.43`** | **`3.33`** | `48.74` | `$660,550.21` | `38.3%` | Convex tail profile (`+5.37` skew, PF `7.59`, Calmar `33.44`) |
| **FTR N-1 Structural (`Mean-CVaR95`)** | **`$7,281,576.28`** | **`2.77`** | `34.68` | `$650,735.98` | `40.0%` | Positive skew `+7.14`, active across all 4 auctions |
| *Benchmark: FTR Naive DA Mean-Var* | `-$27,473.92` | `-3.67` | `-3.24` | `$29,042.40` | `20.8%` | Negative skew `-6.53` from shorting N-1 contingency paths |
| **Endogenous DART Virtuals** | **`$810,760.04`** | **`1.00`** | `0.72` | `$935,898.01` | `66.7%` | `+$7.77/MWh` net edge; capacity peaks at `15 MW/signal` |
| **Bellman BESS (`Net of $4.79/kW-mo Toll`)** | **`$2,425,097.11`** | **`3.12`** | `108.17` | `$111,791.07` | `24.2%` | Pure option alpha above toll; PF `12.89`, skew `+5.33` |
| *Bellman BESS (Gross Asset Margin)* | `$4,339,236.29` | `5.59` | `7.82` | `$0.00` | `100.0%` | **`63.1%` of Ex-Post Oracle** (`$6,872,359`); `45.7%` AS share |
| *Benchmark: Det. Forecast LP (Net / Gross)* | `$1,725,532` / `$3,639,671` | `2.04` / `4.29` | `15.35` | `$1,012,097` | `10.0%` | Ignores real-time volatility and AS co-optimization |
| *Benchmark: Threshold Heuristic (Gross)* | `$60,037.08` | `8.23` | `11.52` | `$0.00` | `42.5%` | Static dispatch levels miss transmission price spikes |

### Risk Management, Tolling Valuation & NYISO Validation

- **Power Greeks ([`src/nodex/risk_greeks.py`](src/nodex/risk_greeks.py))**: Gas marginal heat-rate delta `+$1,749/hr` per `+$1/MMBtu`; system load delta `+$409/hr` per `+100 MW`; physical **load gamma `+$505.65/hr` per `(+100 MW)²`**; West wind basis vega `+$1,055/hr` per `+10% CF`. Dynamic regression against front-month Henry Hub futures produces a `0.0%` reduction in daily PnL variance, demonstrating that nodal portfolio risk is driven by discrete N-1 transmission jumps rather than continuous gas price drift.
- **BESS Duration Structuring ([`src/nodex/strategies/bess_tolling.py`](src/nodex/strategies/bess_tolling.py))**: Break-even lease rates scale from **`$9.03/kW-mo`** (`1h / 100 MWh`, `$109.8/kWh-yr` marginal) to **`$13.38/kW-mo`** (`2h / 200 MWh`, `$52.9/kWh-yr`) and **`$16.76/kW-mo`** (`4h / 400 MWh`, `$20.6/kWh-yr`), reflecting diminishing marginal storage value per unit duration.
- **NYISO Empirical Validation ([`src/nodex/iso_connector.py`](src/nodex/iso_connector.py))**: Tested on 1,488 hours of historical NYISO zonal data (July 1 to August 31, 2026). Real-Time congestion into NYC averaged `$8.53/MWh` (2.0x Day-Ahead `$4.27/MWh`), widening the WEST to NYC spread from `$11.46/MWh` DA to `$15.68/MWh` RT. A causal 50 MW BESS in Zone J achieved **`+$72,514.92` (`6.36` Sharpe)**, while naive trailing-mean virtual arbitrage lost **`-$37,852.15` (`-2.61` Sharpe)** during real-time summer price spikes.

---

## Documentation & Repository Structure

- **Technical Reference & Interview Guide:** [`docs/TRADER_MASTERCLASS_GUIDE.md`](docs/TRADER_MASTERCLASS_GUIDE.md) (DC-OPF derivation, LP duals, trading mechanics, and codebase map)
- **Resume Bullets & Outreach Templates:** [`docs/resume_and_cold_email_kit.md`](docs/resume_and_cold_email_kit.md)
- **Interactive UI:** Open [`docs/index.html`](docs/index.html) locally or run `make serve` for the browser cockpit (`http://localhost:8765`).

```bash
# Build C++20 shared library and execute verification test suite (13 tests)
make test

# Execute full pipeline: benchmarks, simulation, backtest, and HTML dashboard export
make all

# Start local HTTP server on port 8765
make serve

# Fetch historical NYISO monthly archives and update empirical backtest
make fetch-nyiso START=20260701 END=20260831
```

### Verification Suite (`tests/`, 13/13 passing)
- [`tests/test_physics_invariants.py`](tests/test_physics_invariants.py): Kirchhoff Current Law, slack-bus invariance (`<1e-10`), Woodbury N-1 LODFs (`<1e-10`).
- [`tests/test_sced_duality.py`](tests/test_sced_duality.py): 50 stressed grid configurations (`<1e-6` LMP parity vs HiGHS) and envelope theorem gradient checks.
- [`tests/test_bess_bellman.py`](tests/test_bess_bellman.py): State of charge monotonicity, curtailment headroom sensitivity (`dV/dE < -5 $/MWh` at `-$15/MWh`), operational bounds, and oracle parity bounds.
- [`tests/test_walkforward_no_leakage.py`](tests/test_walkforward_no_leakage.py): Causal data verification; modifying future intervals produces identical past performance. Thread determinism verification.
- [`tests/test_risk_and_tolling.py`](tests/test_risk_and_tolling.py): Positive load gamma validation, duration tolling monotonicity, and NYISO 5-minute data aggregation.
