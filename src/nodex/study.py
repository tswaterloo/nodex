"""Replay one seasonal 1 MW congestion obligation. All internal cash is integer cents."""

from __future__ import annotations

import csv
import gzip
import json
from itertools import groupby
from statistics import mean

from nodex.nyiso import DATA, ROOT, ROUND_IDS, HOUR_FIELDS, cents


def settle_hour(row):
    """Cash to the TCC owner, cost of the physical basis, marginal-loss spread (cents)."""
    receipt = int(row["hud_mcc"]) - int(row["nyc_mcc"])
    basis = int(row["nyc_lbmp"]) - int(row["hud_lbmp"])
    loss = int(row["nyc_loss"]) - int(row["hud_loss"])
    return receipt, basis, loss


def value_from_history(seasons):
    """Equal weight on the last three completed summer receipts, rounded to the cent."""
    if len(seasons) < 3:
        return None
    return round(sum(s["receipt"] for s in seasons[-3:]) / 3)


def bid_result(limit, clearing, receipt):
    """Price-taking replay. A tie has uncertain allocation and is treated as unfilled."""
    return receipt - clearing if limit > clearing else 0


def hedge_tail_value(history):
    """Premium per 1 MW-season that equalizes average cost of the ten worst days.

    Use each of the three completed summers equally, ranking both physical books
    separately inside each summer. The premium is spread evenly over 184 days.
    """
    if len(history) < 3:
        return None
    savings = [s["tail_saving_before_premium"] for s in history[-3:]]
    return round(184 * mean(savings))


def read_auctions(data):
    auctions = {}
    with (data / "auctions.csv").open() as f:
        for row in csv.DictReader(f):
            key = int(row["year"]), int(row["round"])
            if key in auctions:
                raise ValueError(f"Duplicate auction {key}")
            auctions[key] = row
    return auctions


def replay(data=DATA):
    auctions = read_auctions(data)
    seasons = []
    with gzip.open(data / "hourly.csv.gz", "rt") as f:
        for year, hours in groupby(
            csv.DictReader(f), lambda r: int(r["hour_beginning_ept"][:4])
        ):
            auction = auctions[year, 5]
            next_round = auctions[year, 6]
            if next_round["posted"] <= auction["posted"]:
                raise ValueError(f"Expected ordered spring publication dates in {year}")
            tail_value = hedge_tail_value(seasons)
            limit = value_from_history(seasons)
            daily = []
            hourly_prices = []
            daily_basis = []
            basis = loss = 0
            for day, rows in groupby(hours, lambda r: r["hour_beginning_ept"][:10]):
                receipts = []
                day_basis = 0
                for row in rows:
                    payment, physical, losses = settle_hour(row)
                    if limit is not None:
                        hourly_prices.append([int(row[col]) for col in HOUR_FIELDS[1:]])
                    receipts.append(payment)
                    day_basis += physical
                    basis += physical
                    loss += losses
                if len(receipts) != 24:
                    raise ValueError(f"Incomplete delivery day {day}")
                daily_basis.append(day_basis)
                daily.append([day, sum(receipts)])
            if len(daily) != 184:
                raise ValueError(f"Incomplete summer {year}")
            receipt = sum(x[1] for x in daily)
            clearing = cents(auction["path_usd"])
            # Allocate the auction premium evenly only for the daily cost comparison.
            residuals = [b - day[1] for b, day in zip(daily_basis, daily)]
            tail_unhedged = sum(sorted(daily_basis)[-10:]) / 10
            residual_tail = mean(sorted(residuals)[-10:])
            tail_hedged = residual_tail + clearing / len(daily)
            seasons.append(
                dict(
                    year=year,
                    posted=auction["posted"],
                    round_id=auction["round_id"],
                    mw=int(auction["buy_awards_mw"]),
                    clearing=clearing,
                    receipt=receipt,
                    basis=basis,
                    losses=loss,
                    daily=daily,
                    hourly_prices=hourly_prices,
                    limit=limit,
                    daily_basis=daily_basis,
                    tail_value=tail_value,
                    tail_saving_before_premium=tail_unhedged - residual_tail,
                    residual_tail=residual_tail,
                    round6=dict(
                        posted=next_round["posted"],
                        round_id=next_round["round_id"],
                        mw=int(next_round["buy_awards_mw"]),
                        clearing=cents(next_round["path_usd"]),
                    ),
                    tail_unhedged=round(tail_unhedged),
                    tail_hedged=round(tail_hedged),
                    always_buy=receipt - clearing,
                    rule_pnl=None
                    if limit is None
                    else bid_result(limit, clearing, receipt),
                )
            )
    if [s["year"] for s in seasons] != list(ROUND_IDS):
        raise ValueError("Expected consecutive summer seasons from 2018 through 2026")
    return seasons


def main():
    seasons = replay()
    print("Summer    Market $    Receipt $    Prior-3 bid $   Rule P&L $ / 1 MW")
    for s in seasons:
        estimate = "warm-up" if s["limit"] is None else f"{s['limit'] / 100:,.2f}"
        pnl = "—" if s["rule_pnl"] is None else f"{s['rule_pnl'] / 100:,.2f}"
        print(
            f"{s['year']}   {s['clearing'] / 100:10,.2f}   {s['receipt'] / 100:10,.2f}   {estimate:>13}   {pnl:>13}"
        )
    scored = seasons[3:]
    for name, predictions in [
        ("Three summers", [s["limit"] for s in scored]),
        ("Last summer", [s["receipt"] for s in seasons[2:-1]]),
        ("Auction price", [s["clearing"] for s in scored]),
    ]:
        mae = (
            sum(abs(pred - s["receipt"]) for pred, s in zip(predictions, scored))
            / len(scored)
            / 100
        )
        print(f"{name} mean absolute valuation error: ${mae:,.2f} / MW-season")
    print(
        f"Buy every auction: ${sum(s['always_buy'] for s in scored) / 100:,.2f}; "
        f"prior-three limit: ${sum(s['rule_pnl'] for s in scored) / 100:,.2f}; pass: $0.00"
    )
    print("\nWait until round 6 with a fresh 1 MW ticket (same six summers)")
    print("Year  Prior print $   New clear $   Receipt $   P&L at prior-print limit $")
    for s in scored:
        price = s["round6"]["clearing"]
        pnl = bid_result(s["clearing"], price, s["receipt"])
        print(
            f"{s['year']}   {s['clearing'] / 100:11,.2f}   {price / 100:11,.2f}   "
            f"{s['receipt'] / 100:9,.2f}   {pnl / 100:12,.2f}"
        )
    for key in ("clearing", "limit"):
        error = mean(abs(s[key] - s["round6"]["clearing"]) for s in scored)
        print(f"Round 6 clearing-price MAE using {key}: ${error / 100:,.2f}")
    template = (ROOT / "src/nodex/replay.html").read_text(encoding="utf-8")
    report = template.replace(
        "__SEASONS__", json.dumps(seasons, separators=(",", ":"), allow_nan=False)
    )
    (ROOT / "docs/index.html").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
