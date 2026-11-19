"""Replay one seasonal 1 MW congestion obligation. All internal cash is integer cents."""

from __future__ import annotations

import csv
import gzip
import json
from itertools import groupby

from nodex.nyiso import DATA, ROOT, ROUND_IDS, cents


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


def replay(data=DATA):
    with (data / "auctions.csv").open() as f:
        auctions = {int(row["year"]): row for row in csv.DictReader(f)}
    seasons = []
    with gzip.open(data / "hourly.csv.gz", "rt") as f:
        for year, hours in groupby(
            csv.DictReader(f), lambda r: int(r["hour_beginning_ept"][:4])
        ):
            auction = auctions[year]
            limit = value_from_history(seasons)
            daily = []
            daily_basis = []
            basis = loss = 0
            for day, rows in groupby(hours, lambda r: r["hour_beginning_ept"][:10]):
                receipts = []
                day_basis = 0
                for row in rows:
                    payment, physical, losses = settle_hour(row)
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
            tail_hedged = sum(sorted(residuals)[-10:]) / 10 + clearing / len(daily)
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
                    limit=limit,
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
    template = (ROOT / "src/nodex/replay.html").read_text(encoding="utf-8")
    report = template.replace(
        "__SEASONS__", json.dumps(seasons, separators=(",", ":"), allow_nan=False)
    )
    (ROOT / "docs/index.html").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
