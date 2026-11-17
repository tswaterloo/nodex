# NODEX v2 Career & Recruiting Weaponization Kit (Tanush Shah)

All metrics below are verified verbatim from [`artifacts/latest_results.json`](../artifacts/latest_results.json) (`make all`).

---

## 1. Resume Project Bullets (Pick Variant Matching Target Desk)

### Variant A — Pure Prop / Market Making / Quantitative Trading
*(Jane Street, Citadel Securities, Optiver, SIG, Five Rings, DRW, HRT, IMC, Jump)*

**Nodex — C++20 Constrained Optimization, Stochastic Control & Endogenous Impact Engine** | *C++20, Python, SciPy HiGHS, JS*
- Engineered a zero-allocation C++20 Lazy-Cut Bounded Dual Simplex & Woodbury perturbation solver clearing 24-bus DC-OPF in **9.4 µs** (**245x faster** than HiGHS, **<1e-6** dual shadow-price parity) and **210k N-1 Monte Carlo scenarios/sec** bit-reproducibly across 8 threads.
- Solved a causal Markov-switching Stochastic Bellman DP (`24×4×181×81×5`) co-optimizing 100MW/200MWh battery energy & Regulation reserves; captured **63.1% of ex-post Oracle** gross (**$4.34M** vs **$3.64M** Det-LP) and **3.12 Sharpe** net of a **$4.79/kW-mo** market tolling lease across 120 walk-forward days.
- Built a Rockafellar-Uryasev Mean-CVaR95 portfolio optimizer (**2.77 vs -3.67 naive Sharpe**, **+7.14 vs -6.53 skew**), an endogenous SCED-impact virtual bidder (**+$7.77/MWh** edge; capacity decay from `15 MW` peak to `-3.55 $/MWh` at `42 MW`), and finite-difference Power Greeks (**+$506** Load Gamma).

### Variant B — Power, Energy & Commodities Trading Desks
*(Citadel Commodities, Vitol, Hartree, Macquarie, DC Energy, XO Energy, InCommodities, Jane Street Commodities)*

**Nodex — Nodal ERCOT Congestion, N-1 FTR Pricing, Virtuals & RTC+B BESS Tolling Engine** | *C++20, Python, NYISO OASIS, HTML5*
- Built a 24-bus, 38-line ERCOT DC-OPF & Woodbury N-1 LODF engine solving nodal LMPs in **9.4 µs** (**245x** vs HiGHS) and pricing **100k N-1 FTR scenarios in 475 ms** with correlated weather/gas shocks; combined 120d zero-leakage net book achieved **3.33 Sharpe** (**+5.37 skew**, **7.59** profit factor).
- Flipped FTR tail risk from **-6.53 to +7.14 skew** (**+$7.28M** vs **-$27.5k** naive) via Mean-CVaR95 allocation; implemented sequential portfolio-aware DART virtuals (**+$811k**, **+$7.77/MWh** net edge) with a FERC 18 CFR § 1c.1 manipulation guard & 62d (`1,488h`) live NYISO Zone J validation (**6.36 Sharpe**).
- Co-optimized a 100MW/200MWh Houston AI-pocket BESS via causal RTC+B Bellman offer curves (**63.1% Oracle** gross, **45.7%** AS share; **$2.43M** net alpha above `$4.79/kW-mo` toll), structured `1h/2h/4h` break-even tolls (`$9.03–$16.76/kW-mo`), and built an interactive 5-tab N-1 simulator & Trader Seat game.

### Variant C — Macro, Multi-Asset & Bank Sales & Trading Desks
*(Goldman Sachs, JPMorgan, Morgan Stanley, Balyasny, Millennium, Point72, Brevan Howard)*

**Nodex — Physical Convexity, Tail-Risk Pricing & Optimal Control Trading Platform** | *C++20, Python, Convex LP, DP*
- Built a multi-sleeve quantitative trading engine combining N-1 tail-risk FTR pricing, endogenous market-impact virtual bidding, and stochastic dynamic programming over 120 zero-leakage OOS days (**$10.52M** net-of-toll PnL, **3.33 Sharpe**, **33.4** Calmar, **+5.37** skewness).
- Engineered a C++20 bounded dual-simplex & multi-threaded Monte Carlo risk engine (**245x faster** than HiGHS, **210k scenarios/sec**) plus Gaussian-smoothed Factor Greeks (Gas Heat-Rate Delta `+$1,749/MMBtu`, positive Load Gamma `+$506`) and single-line N-1 jump stress tables.
- Built a GitHub-Pages-ready interactive 5-tab HTML5 trading cockpit with a live N-1 outage simulator, BESS duration tolling structurer, live `1,488h` NYISO empirical backtest, and Prop Trader Seat allocation game.

---

## 2. High-Conversion Cold Emails (<110 Words Each)

### Email 1 — Power / Commodities Prop & Trading Desks (Citadel, Vitol, Hartree, DC Energy, XO, InCommodities)
**Subject:** Waterloo EE ('29) / 5th of 86 UW Quant Comp — C++20 N-1 FTR, Greeks & BESS Tolling Engine

Hi [First Name],

I'm a 2nd-year Electrical Engineering student at Waterloo (5th/86 in UW's Quant Trading Tournament, currently trading $100K live systematic capital at StageRail) targeting Summer 2027 trading seats.

Instead of another equity pairs project, I built **Nodex** in C++20/Python: a 245x-vs-HiGHS lazy-cut dual simplex DC-OPF + Woodbury N-1 engine (210k FTR scenarios/sec), Mean-CVaR95 FTR pricing (`+7.14` vs `-6.53` naive skew), Power Greeks, endogenous DART virtuals, and an ERCOT RTC+B Bellman BESS book priced net of a $/kW-mo tolling lease (`3.12` net Sharpe), validated on 1,488h of live NYISO data (`6.36` Zone J BESS Sharpe).

Live interactive 5-tab demo & GitHub link below — would love 10 minutes to talk power markets.

Best,
Tanush Shah | Waterloo EE '29 | US Citizen

---

### Email 2 — Top Prop / Market Making Firms (Optiver, SIG, Five Rings, DRW, IMC, Jane Street)
**Subject:** Waterloo '29 (5th/86 UW Quant Comp, $100K live book) — 9.4µs C++20 Simplex + Bellman Control

Hi [First Name],

I'm a sophomore EE at Waterloo (US citizen, 1580 SAT, 5th/86 UW Quant Comp, trading a $100K live systematic futures/equity book) applying for Summer 2027 trading internships.

Knowing GPA screens filter before interviews, I built **Nodex**: a zero-allocation C++20 bounded dual-simplex & Markov Bellman DP engine (`9.4 µs` congested LP clears, `245x` faster than HiGHS, verified `<1e-6` dual parity). Across 120 zero-leakage OOS days, it flips fat negative contingency skew (`-6.53 -> +7.14`), maps endogenous virtual capacity decay, and prices convex optionality net of asset lease cost (`3.33` book Sharpe).

Would appreciate a quick look at my resume / live interactive demo for Summer '27 Trading.

Best,
Tanush Shah

---

### Email 3 — Bank Markets / Macro / Commodities S&T (GS, JPM, MS, Macquarie)
**Subject:** Waterloo EE '29 / $100K Systematic Trader — Physical Power Convexity & BESS Tolling Platform

Hi [First Name],

I'm a 2nd-year Waterloo Electrical Engineering co-op student (US citizen, 5th/86 UW Quant Comp, currently managing $100K systematic capital) targeting Summer 2027 Commodities / Markets trading roles.

I recently built **Nodex** in C++20 and Python: a 24-bus nodal power engine using Woodbury N-1 sensitivity, Mean-CVaR95 FTR pricing (`2.77` vs `-3.67` naive Sharpe), Power Greeks (Heat-Rate Delta & Load Gamma), endogenous virtuals, and `1h/2h/4h` Bellman BESS tolling structuring (`$9.03–$16.76/kW-mo`), validated against 62 days (`1,488h`) of live NYISO LBMP data (`6.36` Zone J BESS Sharpe) with a browser trader simulator.

Attached my resume — would value 10 minutes to discuss your Summer '27 desk process.

Best,
Tanush Shah

---

## 3. Hard Technical Questions (Quick Reference — Full Guide in `TRADER_MASTERCLASS_GUIDE.md`)

1. **GreenHat N-1 Tail Risk:** Day-Ahead N-0 auctions hide parallel flow redistribution (`LODF`); shorting import paths produces `-6.53` skewness (`-$27.5k`) whereas C++20 N-1 MC + Mean-CVaR95 captures `+7.14` right-tail skew (`+$7.28M`, `2.77` Sharpe).
2. **245x vs HiGHS Speedup:** Merit-order `O(K log K)` fast path (`1.20 µs`, `cuts=0`) + zero-malloc stack tableau adding only the 2–6 binding lines lazily rather than factorizing all `2L` limits (`9.43 µs`).
3. **Negative Battery Shadow Price (`-$13.12/MWh`):** Under `-$15/MWh` wind curtailment, empty SoC headroom acts as a paid-to-charge option (`(-15 + 2.50)/0.94`), flipping `∂V/∂SoC` negative near `E_MAX`.
4. **Gross Asset Yield vs Net Tolling Alpha:** Leasing a 100MW/200MWh battery at `$4.79/kW-mo` (`$15,951/day`) transforms the book from `100%` gross win rate into a realistic `24.2%` win rate / `+5.33` skew / `3.12` Sharpe convex option book (`$2.43M` net alpha).
5. **Endogenous Virtual Coupling & Gas Hedge:** Sizing Houston buses independently slams 3x volume onto the same `North->Houston` 345kV interface; our sequential SCED sizer keeps `+$7.77/MWh` net edge. Dynamic linear Henry Hub regression gives `0.0%` daily vol reduction because OOS variance is jump-dominated (`N-1` outages), proving why convex option/FTR structuring dominates linear delta hedging.
