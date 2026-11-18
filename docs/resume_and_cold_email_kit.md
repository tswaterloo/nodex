# Nodex: Resume Bullets & Technical Outreach Templates

All metrics reported below are verified directly from [`artifacts/latest_results.json`](../artifacts/latest_results.json).

---

## 1. Resume Project Bullets

### Variant A — Quantitative Trading & Market Making
*(Jane Street, Citadel Securities, Optiver, SIG, Five Rings, DRW, HRT, IMC, Jump)*

**Nodex — C++20 Constrained Optimization, Stochastic Control & Market Impact Engine** | *C++20, Python, SciPy HiGHS*
- Implemented a zero-allocation C++20 Lazy-Cut Bounded Dual Simplex and Sherman-Morrison-Woodbury perturbation solver clearing 24-bus DC-OPF in **9.4 µs** (**245x faster** than SciPy HiGHS, `<1e-6` dual price parity) and running **210k N-1 Monte Carlo scenarios/sec** deterministically across 8 threads.
- Formulated a causal Markov-switching Stochastic Bellman DP co-optimizing 100MW/200MWh battery energy and ancillary reserves; captured **63.1% of ex-post Oracle** gross (**$4.34M**) and a **3.12 Sharpe** net of a **$4.79/kW-mo** market tolling lease across 120 out-of-sample days.
- Designed a Rockafellar-Uryasev Mean-CVaR95 portfolio optimizer (**2.77 vs -3.67 naive Sharpe**, **+7.14 vs -6.53 skew**), an endogenous SCED-impact virtual bidder (**+$7.77/MWh** edge; capacity decay from `15 MW` peak to `-3.55 $/MWh` at `42 MW`), and finite-difference risk Greeks (**+$506** Load Gamma).

### Variant B — Commodities & Energy Trading
*(Citadel Commodities, Vitol, Hartree, Macquarie, DC Energy, XO Energy, InCommodities, Jane Street Commodities)*

**Nodex — Nodal ERCOT Congestion, N-1 FTR Pricing, Virtuals & RTC+B BESS Tolling Engine** | *C++20, Python, NYISO OASIS*
- Built a 24-bus, 38-line ERCOT DC-OPF and Woodbury N-1 LODF engine solving nodal LMPs in **9.4 µs** (**245x** vs HiGHS) and pricing **100k N-1 FTR scenarios in 475 ms**; combined 120-day zero-leakage net book achieved **3.33 Sharpe** (**+5.37 skew**, **7.59** profit factor).
- Shifted FTR tail risk from **-6.53 to +7.14 skew** (**+$7.28M** vs **-$27.5k** naive) using Mean-CVaR95 allocation; implemented sequential portfolio-aware DART virtuals (**+$811k**, **+$7.77/MWh** net edge) with a FERC 18 CFR § 1c.1 safeguard and 62-day (`1,488h`) live NYISO Zone J validation (**6.36 Sharpe**).
- Co-optimized a 100MW/200MWh Houston load pocket battery via causal RTC+B Bellman offer curves (**63.1% Oracle** gross, **45.7%** AS share; **$2.43M** net alpha above `$4.79/kW-mo` toll) and structured `1h/2h/4h` break-even lease rates (`$9.03–$16.76/kW-mo`).

### Variant C — Multi-Asset & Quantitative Research
*(Goldman Sachs, JPMorgan, Morgan Stanley, Balyasny, Millennium, Point72, Brevan Howard)*

**Nodex — Physical Optimization, Tail-Risk Pricing & Dynamic Control Trading System** | *C++20, Python, Convex Optimization*
- Built a multi-strategy trading engine combining N-1 tail-risk FTR pricing, endogenous market-impact virtual bidding, and stochastic dynamic programming over 120 out-of-sample days (**$10.52M** net-of-toll PnL, **3.33 Sharpe**, **33.4** Calmar, **+5.37** skewness).
- Developed a C++20 bounded dual-simplex and multi-threaded Monte Carlo risk engine (**245x faster** than HiGHS, **210k scenarios/sec**) with factor risk Greeks (Gas Heat-Rate Delta `+$1,749/MMBtu`, positive Load Gamma `+$506`) and single-line N-1 jump stress matrices.
- Validated models on 1,488 hours of historical NYISO zonal data, and created a browser-based 5-tab trading cockpit with a live N-1 contingency simulator, storage duration structurer, and allocation interface.

---

## 2. Technical Outreach Templates

### Template 1 — Commodities & Power Desks
*(Citadel Commodities, Vitol, Hartree, DC Energy, XO Energy, InCommodities)*

**Subject:** Waterloo EE ('29) / 5th of 86 UW Quant Comp — C++20 N-1 FTR & BESS Tolling Engine

Hi [First Name],

I'm a sophomore Electrical Engineering student at the University of Waterloo (US citizen, 5th/86 in Waterloo's Quant Trading Tournament, currently trading a $100K live systematic book at StageRail Capital) targeting Summer 2027 power and commodities trading internships.

I built **Nodex** in C++20 and Python to model physical power grid economics and transmission congestion. The system includes:
- A stack-allocated lazy-cut dual simplex DC-OPF solver running 245x faster than SciPy HiGHS (9.4 µs congested clears, verified $<10^{-6}$ dual parity)
- Structural N-1 Monte Carlo FTR pricing with Mean-CVaR95 allocation (`+7.14` vs `-6.53` naive skew)
- An ERCOT RTC+B Bellman storage engine evaluated net of a market tolling lease (`3.12` net Sharpe, validated on 1,488h of live NYISO data)

I've attached my resume and would welcome 10 minutes to discuss your power trading desk.

Best regards,  
Tanush Shah  
Waterloo Electrical Engineering '29 | US Citizen

---

### Template 2 — Quantitative Trading & Market Making Desks
*(Optiver, SIG, Five Rings, DRW, IMC, Jane Street)*

**Subject:** Waterloo EE ('29) — 9.4 µs C++20 Simplex & Bellman Control System

Hi [First Name],

I'm a 2nd-year Electrical Engineering student at Waterloo (US citizen, 1580 SAT, 5th/86 Waterloo Quant Trading Tournament, trading a $100K live systematic book) applying for Summer 2027 quantitative trading roles.

To explore constrained optimization and stochastic control in physical markets, I built **Nodex**: a C++20 and Python trading system modeling transmission network flow and asset dispatch. The engine features:
- A zero-allocation bounded dual-simplex solver clearing 24-bus DC-OPF in 9.4 µs (245x faster than HiGHS) with multi-threaded Woodbury N-1 simulation (210k scenarios/sec)
- Rockafellar-Uryasev Mean-CVaR95 optimization that captures asymmetric contingency tail risk (`+7.14` vs `-6.53` naive skew)
- Endogenous market impact modeling and Markov Bellman dynamic programming for battery storage dispatch (`3.33` combined book Sharpe over 120 walk-forward days)

I would appreciate the chance to speak briefly about opportunities for Summer 2027.

Best regards,  
Tanush Shah

---

### Template 3 — Multi-Asset & Bank S&T Desks
*(Goldman Sachs, JPMorgan, Morgan Stanley, Macquarie)*

**Subject:** Waterloo EE ('29) / Systematic Trader — Physical Power Convexity & Tolling Engine

Hi [First Name],

I'm a sophomore Electrical Engineering student at Waterloo (US citizen, 5th/86 UW Quant Comp, managing a $100K systematic equity/futures allocation) targeting Summer 2027 Markets / Commodities trading roles.

I recently developed **Nodex** in C++20 and Python: a 24-bus nodal power trading platform featuring Woodbury N-1 contingency analysis, Mean-CVaR95 FTR pricing (`2.77` vs `-3.67` naive Sharpe), power risk Greeks (Gas Heat-Rate Delta and Load Gamma), and storage duration tolling valuation (`$9.03–$16.76/kW-mo`), validated against 1,488 hours of historical NYISO zonal data.

My resume is attached, and I would value 10 minutes to learn more about your desk's Summer 2027 hiring process.

Best regards,  
Tanush Shah

---

## 3. Core Technical Concepts Reference

1. **N-1 Contingency Tail Risk:** Day-Ahead N-0 auctions clear intact network topologies where transmission lines rarely bind. In real-time operations, unexpected line outages redistribute power according to Line Outage Distribution Factors (LODF). Shorting import paths based on historical Day-Ahead spreads incurs heavy negative skew (`-6.53`, `-$27.5k`), whereas structural N-1 Monte Carlo pricing with Mean-CVaR95 allocation achieves positive skew (`+7.14`, `+$7.28M`, `2.77` Sharpe).
2. **Dual Simplex Speedup (245x vs HiGHS):** Uncongested intervals solve via an $O(K \log K)$ merit-order fast path (`1.20 µs`). For congested intervals, a stack-allocated tableau adds only the 2–6 binding line constraints as lazy cuts, solving in `9.43 µs` without dynamic memory allocation.
3. **Negative Storage Shadow Value (`-$13.12/MWh`):** During renewable over-generation (`-$15/MWh`), empty battery capacity allows the asset to receive payments for charging. Unfilled headroom has a negative shadow price ($\partial V / \partial \text{SoC}$), reflecting the opportunity cost of an already-full asset.
4. **Gross Asset Margin vs Net Tolling Alpha:** Evaluating storage dispatch revenue without financing costs distorts performance. Nodex deducts a trailing market tolling lease of `$4.79/kW-month` ($15,951/day), producing a convex return profile with a `24.2%` win rate, `+5.33` skewness, and `3.12` net Sharpe ratio (`$2.43M` net alpha).
5. **Endogenous Impact & Risk Greeks:** Sizing virtual orders independently across adjacent buses concentrates capital on identical constraints, accelerating capacity decay (performance turns negative beyond `42 MW/signal`). Linear regression against Henry Hub futures yields zero variance reduction (`0.0%`), confirming that nodal portfolio risk is driven by discrete N-1 transmission jumps rather than continuous fuel price drift.
