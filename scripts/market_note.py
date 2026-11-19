"""Generate the single-page desk note from the pinned replay. Run with make note."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from nodex.nyiso import ROOT
from nodex.study import bid_result, replay

seasons = replay()
scored = seasons[3:]
case = next(s for s in scored if s["year"] == 2025)
prior_print_error = sum(
    abs(s["clearing"] - s["round6"]["clearing"]) for s in scored
) / len(scored)
prior_print_loss = sum(
    bid_result(s["clearing"], s["round6"]["clearing"], s["receipt"]) for s in scored
)
ink, muted, green, rust = "#18332e", "#4e655b", "#235b4b", "#a45429"
plt.rcParams.update(
    {"font.family": "DejaVu Sans", "text.parse_math": False, "pdf.fonttype": 42}
)
fig = plt.figure(figsize=(8.5, 11), facecolor="#fafaf5")


def line(y, text, size=10.5, color=ink, **kw):
    return fig.text(0.085, y, text, fontsize=size, color=color, va="top", **kw)


def usd(cents):
    return f"{'-' if cents < 0 else ''}${abs(cents) / 100:,.2f}"


line(0.945, "NODEX   /   NEW YORK POWER MARKETS", 9, green, weight="bold")
line(0.899, "What was a summer of congestion worth?", 23, fontfamily="DejaVu Serif")
line(
    0.85,
    "Hudson Valley → NYC   ·   1 MW around the clock   ·   Spring auctions, rounds 5 and 6",
    10,
    muted,
)
line(0.793, "A hedge can lose money and still protect a book", 15, weight="bold")
line(
    0.755,
    f"In 2025 the contract cost {usd(case['clearing'])} and returned {usd(case['receipt'])} in day-ahead congestion.\n"
    f"A holder lost {usd(-case['always_buy'])} before expenses. For a flat physical buyer, the hedge reduced\n"
    f"average cost on the ten most expensive days from {usd(case['tail_unhedged'])} to {usd(case['tail_hedged'])}. Each book’s\n"
    "days are ranked separately, with the premium spread evenly across 184 delivery days.",
    linespacing=1.48,
)
line(0.637, "Six summers, round 5", 14, weight="bold")
line(0.609, "US dollars per MW for May–October delivery", 9, muted)
ax = fig.add_axes([0.14, 0.397, 0.74, 0.156], facecolor=fig.get_facecolor())
years = [s["year"] for s in scored]
ax.plot(
    years,
    [s["receipt"] / 100 for s in scored],
    color=green,
    marker="o",
    label="Realized congestion",
    lw=2,
)
ax.plot(
    years,
    [s["clearing"] / 100 for s in scored],
    color=rust,
    marker="s",
    label="Market clearing price",
    lw=1.6,
)
ax.plot(
    years,
    [s["limit"] / 100 for s in scored],
    color=muted,
    ls="--",
    label="Prior-three-summer bid",
)
ax.set_xticks(years)
ax.set_ylim(0, 8500)
ax.set_yticks([0, 2000, 4000, 6000, 8000])
ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v / 1000:g}k"))
ax.spines[:].set_visible(False)
ax.grid(axis="y", color="#d8ded5")
ax.tick_params(length=0, labelsize=9, pad=4)
ax.legend(
    loc="lower left", bbox_to_anchor=(-0.01, 1.02), ncol=3, fontsize=8, frameon=False
)
line(0.342, "Would you follow the previous clearing price?", 14, weight="bold")
line(
    0.308,
    f"The prior round’s price missed the next clearing price by ${prior_print_error / 100:,.0f} on average (absolute error).\n"
    f"Bidding that prior price in round 6 would have bought twice across six summers and lost\n"
    f"{usd(-prior_print_loss)} before expenses. A trader who stayed flat earned $0.",
    linespacing=1.48,
)
line(0.218, "Method and limits", 12, weight="bold")
line(
    0.19,
    "Nine summers of public NYISO prices, 2018–26. Sum the signed day-ahead congestion\n"
    "spread over 4,416 hours per summer. Match the six-month award at PTIDs 61758 → 61761.\n"
    "Assume a 1 MW price-taking fill above the clearing price. Fees, collateral, financing and\n"
    "invoice adjustments are excluded. Six scored decisions provide limited evidence of edge.",
    9.5,
    muted,
    linespacing=1.4,
)
line(
    0.085,
    "NYISO  /  2025 finalized auction awards",
    9,
    green,
    url="https://tcc.nyiso.com/tcc/public/view_awards_summary.do?display=Y&internal=true&roundVersionId=3453&format=html",
)
fig.text(
    0.52,
    0.085,
    "NYISO  /  July 2025 zonal price archive",
    fontsize=9,
    color=green,
    va="top",
    url="https://mis.nyiso.com/public/csv/damlbmp/20250701damlbmp_zone_csv.zip",
)
fig.savefig(
    ROOT / "docs/market-note.pdf",
    metadata={
        "Title": "What was a summer of congestion worth?",
        "CreationDate": None,
        "ModDate": None,
    },
)
