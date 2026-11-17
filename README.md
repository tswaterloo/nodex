# NODEX — Nodal Power Grid Congestion, N-1 FTR Pricing, Endogenous Virtuals & Stochastic Bellman BESS Engine

**C++20 Quantitative Power & Storage Trading System** calibrated to a 24-bus, 38-line, 32-generator ERCOT-style 4-zone transmission topology (*West Wind/Solar → North DFW Hub → Houston AI-Datacenter Load Pocket ← South Coast*), complete with Desk Power Greeks, BESS Tolling Structuring, live Summer 2026 (`1,488h`) NYISO empirical validation, and an interactive zero-CDN 5-tab trading cockpit + **Prop Trader Seat Simulator** ([`docs/index.html`](docs/index.html) / [`dashboard/index.html`](dashboard/index.html)).

> **Zero-Backend Interactive Cockpit:** Open [`docs/index.html`](docs/index.html) directly in any browser or run `make serve` (`http://localhost:8765`) for the live 5-tab N-1 Simulator & Prop Trader Seat game (also GitHub Pages ready via **Settings → Pages → `main` / `/docs`** on public repos or UW GitHub Student Pro private repos).

---

## Why Nodal Power, Tolling Structuring & Optimization Duality?

Most student quant repos implement equity pairs trading or toy matching engines. Modern power & commodities desks (*Citadel Commodities, Jane Street Commodities, DRW, Vitol, Hartree, Macquarie, DC Energy, XO Energy, InCommodities*) and top multi-strategy prop firms value traders who understand **constrained convex duality, asymmetric contingency tail risk, endogenous impact, and real-time asset optionality**:

1. **Nodal Prices Are LP Shadow Duals:** Every 5 minutes, ISOs clear Security-Constrained Economic Dispatch (SCED). Locational Marginal Prices ($\text{LMP}_i$) emerge from the exact Envelope Theorem dual decomposition:
   $$\text{LMP}_i = \lambda - \sum_{\ell=1}^{L} (\mu_\ell^+ - \mu_\ell^-)\,\text{PTDF}'_{\ell, i}$$
2. **N-1 Contingencies Create Fat Asymmetric Tails (The GreenHat Lesson):** Trailing Day-Ahead FTR averages miss rare heatwave N-1 345kV line trips where Sherman-Morrison-Woodbury Line Outage Distribution Factors ($\text{LODF}_{\ell, k}$) instantaneously overload parallel corridors. Naive historical mean-variance FTR traders lose money with `-6.53` negative skew (`-$27.5k`, Sharpe `-3.67`), while our structural C++20 N-1 Monte Carlo + Rockafellar-Uryasev Mean-CVaR95 LP earns **`+$7.28M`** with **`+7.14` positive skew** (`2.77` Sharpe).
3. **Endogenous Market Impact & Strategy Capacity Decay:** DART virtual INC/DEC bids directly shift the Day-Ahead SCED clearing equilibrium along shared PTDF corridors. Our sequential portfolio-aware SCED sizer + FERC anti-manipulation guard earns **`+$810.8k` (`+$7.77/MWh`)** net edge, while an OOS capacity sweep exposes exact alpha saturation (**`+$1.60M`** peak at `15 MW/signal` collapsing to **`-$1.71M`** at `42 MW/signal`).
4. **Net-of-Toll BESS Co-Optimization (ERCOT RTC+B):** Rather than reporting unfinanced gross asset yield, Nodex calibrates a competitive **`$4.79/kW-month`** (`$15,951/day`) market tolling lease strictly on trailing history and executes causal pre-interval RTC+B offer-curve clearing via C++20 Markov Bellman DP (`∂V/∂SoC`), capturing **`63.1%` of Ex-Post Oracle** gross (`$4.34M`, `45.7%` AS reserve share) and **`+$2.43M` Net Tolling Alpha (`3.12` Sharpe, `24.2%` win rate, `+5.33` skew)**.

---

## Verified C++20 Native Benchmarks (`arm64` Apple Silicon, 8 Threads)

Measured from [`artifacts/latest_results.json`](artifacts/latest_results.json):

| Kernel / Workload | Measured Latency | Throughput | Speedup vs Baseline |
| :--- | :--- | :--- | :--- |
| **SCED Uncongested Fast Path** (`cuts=0`, 24 buses) | `1,202 ns` (`1.20 µs`) | `831,918 clears/sec` | — |
| **SCED N-1 Congested** (`cuts=5`, 24 buses, 38 lines) | `9,434 ns` (`9.43 µs`) | `105,999 clears/sec` | **`245.2x` faster** than Python `SciPy HiGHS` (`2.31 ms`) |
| **100,000-Scenario N-1 FTR Monte Carlo** (8 threads) | `475.3 ms` | `210,410 scenarios/sec` | Deterministic (`0.0` diff vs 1-thread) |
| **BESS Stochastic Bellman DP** (`24×4×181×81×5`) | `63.1 ms` | Full daily surface | Re-calibrated weekly online |

---

## 120-Day (2,880-Hour) Strict Walk-Forward Out-of-Sample Results

Days `0..59` (`1,440` hours) used strictly for initial warmup; all strategies update **causally with zero look-ahead** over OOS Days `60..179`:

| Portfolio Sleeve / Benchmark | 120d OOS PnL | Ann. Sharpe | Sortino | Max Drawdown | Win Rate | Key Finding |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Combined Desk Book (Net of Toll)** | **`$10,517,433.43`** | **`3.33`** | `48.74` | `$660,550.21` | `38.3%` | Convex tail profile (`+5.37` skew, PF `7.59`, Calmar `33.44`) |
| **FTR N-1 Structural (`Mean-CVaR95`)** | **`$7,281,576.28`** | **`2.77`** | `34.68` | `$650,735.98` | `40.0%` | Positive skew `+7.14`, active across all 4 auctions |
| *Benchmark: FTR Naive DA Mean-Var* | `-$27,473.92` | `-3.67` | `-3.24` | `$29,042.40` | `20.8%` | Negative skew `-6.53` from shorting N-1 tail paths |
| **Endogenous DART Virtuals** | **`$810,760.04`** | **`1.00`** | `0.72` | `$935,898.01` | `66.7%` | `+$7.77/MWh` net edge; peaks at `15 MW/signal` |
| **Bellman BESS (`Net of $4.79/kW-mo Toll`)** | **`$2,425,097.11`** | **`3.12`** | `108.17` | `$111,791.07` | `24.2%` | Pure option alpha above toll; PF `12.89`, skew `+5.33` |
| *Bellman BESS (Gross Asset Margin)* | `$4,339,236.29` | `5.59` | `7.82` | `$0.00` | `100.0%` | **`63.1%` of Ex-Post Oracle** (`$6,872,359`); `45.7%` AS share |
| *Benchmark: Det. Forecast LP (Net / Gross)* | `$1,725,532` / `$3,639,671` | `2.04` / `4.29` | `15.35` | `$1,012,097` | `10.0%` | Misses stochastic RT option value & AS reserves |
| *Benchmark: Threshold Heuristic (Gross)* | `$60,037.08` | `8.23` | `11.52` | `$0.00` | `42.5%` | Static quartiles miss dynamic congestion spikes |

### Desk Power Greeks, Duration Structuring & NYISO Empirical Backtest
- **Power Greeks ([`src/nodex/risk_greeks.py`](src/nodex/risk_greeks.py))**: Gas Marginal Heat-Rate Delta `+$1,749/hr` per `+$1/MMBtu`; Gaussian-smoothed System Load Delta `+$409/hr` per `+100 MW` & positive physical **Load Gamma `+$505.65/hr` per `(+100 MW)²`**; West Wind Basis Vega `+$1,055/hr` per `+10% CF`. Dynamic daily Henry Hub futures regression reduces OOS variance by `0.0%` (`$417.3k` vs `$422.2k`), confirming OOS book variance is driven by discrete N-1 jump risk rather than linear gas drift.
- **BESS Duration Tolling Structurer ([`src/nodex/strategies/bess_tolling.py`](src/nodex/strategies/bess_tolling.py))**: Fair Bellman break-even toll rises from **`$9.03/kW-mo`** (`1h / 100 MWh`, `$109.8/kWh-yr` marginal) → **`$13.38/kW-mo`** (`2h / 200 MWh`, `$52.9/kWh-yr`) → **`$16.76/kW-mo`** (`4h / 400 MWh`, `$20.6/kWh-yr`), demonstrating diminishing marginal storage duration returns.
- **Live NYISO Summer 2026 (`2026-07-01..2026-08-31`, `1,488h`) Empirical Validation ([`src/nodex/iso_connector.py`](src/nodex/iso_connector.py))**: Downloaded directly from NYISO MIS monthly ZIP archives. Real-Time congestion into `N.Y.C.` (`+$8.53/MWh`) averaged **2.0x** Day-Ahead (`+$4.27/MWh`), widening `WEST → N.Y.C.` spread from `$11.46/MWh` DA to `$15.68/MWh` RT (`N.Y.C.` DART mean `-$1.47`, std `$76.87`). Causal `Zone J (N.Y.C.)` 50MW BESS earns **`+$72,514.92` (`6.36` Sharpe)**, while naive unconditional trailing-mean `WEST → N.Y.C.` virtuals lose **`-$37,852.15` (`-2.61` Sharpe)** during summer RT spikes—empirically demonstrating why structural weather/SCED conditioning matters.

---

## Trader Learning Guide, Recruiting Kit & Quickstart

- **Learn & Explain Everything:** [`docs/TRADER_MASTERCLASS_GUIDE.md`](docs/TRADER_MASTERCLASS_GUIDE.md) (connects EE Nodal Circuits & Thévenin → DC-OPF, Poker EV → Bellman DP, 30s/2m interview scripts, codebase map)
- **Resume Bullets & Cold Emails:** [`docs/resume_and_cold_email_kit.md`](docs/resume_and_cold_email_kit.md)

```bash
# Build C++20 shared library & run all 13 physics, duality, Bellman, Greek, NYISO, and zero-leakage tests
make test

# Full pipeline: benchmarks + 180d sim + 120d OOS backtest + builds dashboard/ & docs/index.html
make all

# Serve interactive 5-tab cockpit & Prop Trader Seat Simulator locally at http://localhost:8765
make serve

# Fetch live historical NYISO OASIS monthly ZIPs (5-min RT aggregated to hourly) & refresh dashboard
make fetch-nyiso START=20260701 END=20260831
```

### Verification Suite (`tests/`, `13/13 OK`)
- [`tests/test_physics_invariants.py`](tests/test_physics_invariants.py): Kirchhoff KCL, slack-bus invariance (`<1e-10`), exact Woodbury N-1 LODFs (`<1e-10`).
- [`tests/test_sced_duality.py`](tests/test_sced_duality.py): 50 stressed grid states (`<1e-6` LMP parity vs `HiGHS`) + Envelope Theorem finite-difference checks.
- [`tests/test_bess_bellman.py`](tests/test_bess_bellman.py): Non-negative monotonicity, negative curtailment headroom (`dV/dE < -5 $/MWh` at `-$15/MWh`), physical SoC/reserve bounds, daily Oracle upper bound.
- [`tests/test_walkforward_no_leakage.py`](tests/test_walkforward_no_leakage.py): Corrupting future Days `80..99` by `10x` yields `0.0` bit-for-bit identical Days `60..79` across all sleeves; `1` vs `8` thread C++20 MC yields `0.0` diff.
- [`tests/test_risk_and_tolling.py`](tests/test_risk_and_tolling.py): Positive smoothed Load Gamma (`>0`), duration tolling monotonicity (`4h > 2h > 1h`) with diminishing marginal `$/kWh-yr`, and NYISO ZIP 5-minute aggregation + backtest checks.
