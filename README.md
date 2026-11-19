# Nodex · What is a summer of New York congestion worth?

In March 2025, a 1 MW transmission congestion contract from Hudson Valley to New York City cleared at **$4,959.63**. Its May–October day-ahead congestion receipts totaled **$2,365.66**. A speculative buyer would have lost **$2,593.97** before expenses. A physical buyer who owed the zonal price difference could use that same contract to bring average daily cost on its ten most expensive days from **$237.12 to $72.97**.

Nodex lets you sit at the auction before seeing the outcome. Name a maximum price, or pass. Then compare your decision with published buy awards, six months of hourly congestion and the physical buyer’s remaining exposure.

**[Download the standalone replay](docs/index.html?raw=true)** · **[One-page research note](docs/market-note.pdf)** · **[Interview walkthrough](docs/walkthrough.md)**

## Try the replay

Download the HTML file and open it in a browser. Everything needed for the replay is inside it. From a checkout, open `docs/index.html` or run `make serve` and visit [localhost:8765](http://localhost:8765).

1. Select **2025**. The last three summer payouts imply a maximum bid of **$3,553.39**. Submit it to see whether it clears.
2. Bid **$5,000**. A price-taking 1 MW buyer pays the clearing price. Compare the seasonal loss with the protection on expensive days.
3. Repeat for **2026**. What does the same valuation rule miss when congestion returns?

## Contract and evidence

The path is HUD VL (PTID 61758) to N.Y.C. (61761). NYISO reported buy awards on it in each of the nine Spring Centralized TCC Auctions studied. Round 5 offers six-month contracts with May 1–October 31 delivery. Each summer contains 4,416 one-hour intervals. The sample includes 39,744 matched hours from 2018–2026. Path selection used award coverage across the historical sample. The exercise is retrospective.

- **Entry.** Read the market clearing price in dollars per MW for the whole season from the finalized awards report. Reconcile it against sink minus source auction nodal prices to within one cent. A hypothetical incremental bid clears at the market price only if its limit exceeds that price. Real allocations depend on simultaneous feasibility, competing orders and credit.
- **Delivery.** NYISO’s published marginal congestion field enters its day-ahead locational price with a minus sign. For one MW over one hour the receipt in dollars equals the Hudson Valley field minus the NYC field. Sum signed receipts for every delivery hour. The physical spread also contains marginal losses.
- **Evidence.** The checked-in inputs include six published price fields per hour in integer cents/MWh and nine auction records in dollars. The manifest lists 72 source URLs and SHA-256 hashes. ZIP hashes cover the raw bytes. For CSV hashes we remove the download-time footer, sort the remaining lines (keeping duplicates), and join with line feeds. The server can vary the order of equal-size awards. The importer checks PTIDs, duplicate and missing hours, contract dates and the hourly price decomposition. [Hourly archive example](https://mis.nyiso.com/public/csv/damlbmp/20250701damlbmp_zone_csv.zip) · [2025 auction](https://tcc.nyiso.com/tcc/public/view_nodal_prices.do?display=Y&internal=true&roundVersionId=3453&format=html) · [Source manifest](data/sources.csv)

## Would a simple bid have worked?

The first three summers supply history. Before each subsequent auction, the rule bids the mean gross receipt of the three previous complete summers. All dollars below are for one MW for one summer. No fee, financing, collateral or settlement adjustment is included.

| Summer | Maximum bid | Market price | Actual gross congestion receipts¹ | Decision | Gross trading P&L |
|---|---:|---:|---:|---|---:|
| 2021 | $6,722.22 | $6,270.72 | $5,481.13 | Buy | −$789.59 |
| 2022 | $5,851.78 | $7,772.19 | $6,348.95 | Pass | $0 |
| 2023 | $5,228.42 | $7,574.26 | $1,563.49 | Pass | $0 |
| 2024 | $4,464.52 | $4,857.60 | $2,747.72 | Pass | $0 |
| 2025 | $3,553.39 | $4,959.63 | $2,365.66 | Pass | $0 |
| 2026 | $2,225.62 | $2,852.15 | $3,647.25 | Pass | $0 |

¹ Reconstructed from published zonal day-ahead prices. An account-level invoice can include adjustments.

Across six decisions, buying every auction lost **$12,132.35**, the three-summer rule lost **$789.59**, and passing every time earned **$0**. The rule’s mean absolute valuation error was **$1,621.56** per MW-season. Using the last summer alone gave **$1,687.85** and using the auction price gave **$2,287.09**. The auction price is available after bidding and serves as a benchmark. Six auctions and one modeled fill provide little evidence of a forecasting advantage.

**A prospective check.** Carry the same rule into spring 2027. The 2024–26 receipts imply a **$2,920.21** limit for this path and delivery term, conditional on the same product being offered. The 2027 price and payout remain open. This is a paper forecast.

## Reproduce

From the repository root, Python 3.10+ and Make are sufficient for the historical replay. No credentials, network access or compiled extensions are needed.

```sh
make study              # print the ledger and rebuild the standalone HTML
make refresh            # optional download from NYISO, cached under build/nyiso
make study              # rerun after a refresh
```

For the **optional physical grid lab**, install CMake 3.16+, a C++20 compiler and the scientific Python dependencies. The lab fixes load and generator offers on a synthetic 24-bus network and trips one line. The example path’s price difference rises from $54.43 to $72.90/MWh. The grid illustrates a mechanism. Historical NYISO prices and auction results supply all inputs to the valuation.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
make test grid
```

The grid tests compare native dispatch, line flows and locational prices with SciPy HiGHS across 50 stressed states. Research tests cover settlement direction, auction units, date cutoffs, incomplete data and benchmark decisions. [Study code](src/nodex/study.py) · [Data importer](src/nodex/nyiso.py) · [Grid verification](tests/test_sced_duality.py)

To regenerate the one-page PDF, install Matplotlib 3.8+ and run `make note`.
