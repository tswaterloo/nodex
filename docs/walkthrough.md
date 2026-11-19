# Explaining Nodex at a trading desk

Start with the decision. A New York power buyer buys at the NYC price and receives the Hudson Valley price on a flat 1 MW position. A transmission congestion contract (TCC) pays the day-ahead congestion difference between those locations. What would you bid for six months of that protection?

## Work one hour by hand

Open the July 25 member of NYISO’s July 2025 day-ahead zonal archive. At 17:00 Eastern, the two rows show the following prices, in dollars per MWh. [NYISO daily files in the monthly ZIP](https://mis.nyiso.com/public/csv/damlbmp/20250701damlbmp_zone_csv.zip)

| Published field | Hudson Valley | NYC |
|---|---:|---:|
| Zonal price | $205.66 | $400.20 |
| Marginal losses | $13.06 | $15.97 |
| Marginal congestion (NYISO sign) | −$59.45 | −$251.07 |

The physical buyer owes **$194.54** of basis for one MW for the hour. NYISO’s price formula subtracts the published congestion field, so the contract pays **−59.45 − (−251.07) = $191.62**. The remaining **$2.92** matches the $2.91 loss difference within a cent of publication rounding. If the congestion direction reverses, the contract holder owes money. The contract is an obligation.

## Make the decision before the reveal

In the offline demo, choose 2025. The 2022, 2023 and 2024 full-summer receipts were $6,348.95, $1,563.49 and $2,747.72. Their mean is $3,553.39. The spring bid uses only receipts that had already occurred. Dividing the $4,959.63 clearing price by 4,416 delivery hours gives a market-implied average of about $1.12/MWh.

Bid $5,000 and reveal. The assumed fill costs $4,959.63. July 25 paid $686.74 across the day, yet the whole summer paid just $2,365.66. One spectacular day tells you little about the right price for a six-month obligation.

For a flat physical buyer, the 2025 unhedged basis bill was $5,746.54. Buying the hedge raised its seasonal cost to $8,340.51, including the auction premium. It also reduced expensive-day exposure. Take the ten highest daily costs for each book separately. The unhedged average was $237.12, the hedged average was $72.97 after allocating the premium evenly over delivery days. An inventory-free speculator and a buyer with a physical obligation can rationally have different reservation prices.

## Questions worth practicing

- **What did the rule miss?** In 2026 its $2,225.62 limit missed a $2,852.15 clearing price. The summer paid $3,647.25. Passing cost $795.10 of opportunity before expenses. The same conservatism avoided larger losses in other years.
- **What would you risk?** On the 2025 price, doubling a price-taking paper position doubles both receipts and obligations. Actual depth, collateral, downside under reverse congestion and an existing physical position constrain size. Reported buy awards show activity. They do not tell you where your own incremental MW would clear.
- **Why can the market price exceed the average payout?** Buyers can value protection against a costly delivery day or have different information on outages and load. The historical difference alone cannot identify which explanation mattered.
- **How would you challenge the result?** Check the no-trade baseline first. Six scored auctions produced one rule fill. The path was selected for historical award coverage. Test a fixed rule prospectively and record negative outcomes. Compare new inputs, such as public outage schedules, by their publication time.
- **What does the grid solver contribute?** Run `make grid`. With identical load and generator offers, one transmission outage changes which generators can serve the load pocket. The marginal cost of another MWh changes, and so does the congestion spread. The toy grid supplies no historical New York prices or causal attribution for July 25.
- **What was your own contribution?** Be precise about the AI-assisted implementation. Once you can reproduce a settlement, defend a bid and explain what would change your mind, those research decisions are yours to discuss. Describe implementation work according to what you actually did.

## A cold-email opening

“I’m a Waterloo EE student looking for a Summer 2027 trading co-op. I’ve been studying a New York congestion auction where a 1 MW buyer would have lost $2,594 over the summer, yet cut its physical book’s cost on the ten most expensive days from $237 to $73 per day. I put the auction record, my valuation baseline and a one-hour settlement example into a one-page note.”

A compact project line for applications, once you can reproduce it on your own:

> Analyzed nine NYISO transmission auctions against 39,744 hourly price pairs. Replayed six pre-auction bids and quantified the cost and tail protection of a 1 MW Hudson Valley–NYC hedge.

The former multi-strategy prototype is available in Git history. Its FTR replay settled on real-time spreads at an assumed auction price. Its combined book passed the final auction’s exposures to earlier virtual bids. Its default “empirical snapshot” generated prices from a random seed. The published two-month NYISO battery study used a different threshold strategy from the simulated Bellman battery. Those results cannot substantiate a live trading record or validate the new TCC study. [Original prototype](https://github.com/tswaterloo/nodex/tree/0aa5f62)
