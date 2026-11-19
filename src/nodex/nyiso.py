"""Build the pinned summer dataset from public NYISO day-ahead and TCC reports."""

from __future__ import annotations

import argparse
import calendar
import csv
import gzip
import hashlib
import io
import os
import tempfile
import zipfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
ROUND_IDS = dict(
    zip(range(2018, 2027), (3189, 3230, 3266, 3306, 3343, 3378, 3416, 3453, 3489))
)
ROUND_SIX_IDS = dict(
    zip(range(2018, 2027), (3190, 3231, 3267, 3307, 3344, 3380, 3417, 3455, 3491))
)
SOURCE, SINK = "61758", "61761"
PRICE_FIELDS = (
    "LBMP ($/MWHr)",
    "Marginal Cost Losses ($/MWHr)",
    "Marginal Cost Congestion ($/MWHr)",
)
HOUR_FIELDS = (
    "hour_beginning_ept",
    "hud_lbmp",
    "hud_loss",
    "hud_mcc",
    "nyc_lbmp",
    "nyc_loss",
    "nyc_mcc",
)
AUCTION_FIELDS = (
    "year",
    "round",
    "round_id",
    "posted",
    "source_usd",
    "sink_usd",
    "path_usd",
    "buy_awards_mw",
)


def cents(value: str) -> int:
    amount = Decimal(value) * 100
    if not amount.is_finite() or amount != amount.to_integral_value():
        raise ValueError(f"Expected a published cent price, got {value!r}")
    return int(amount)


def month_rows(raw: bytes, year: int, month: int):
    """Require both PTIDs once per local hour. May–October has no clock changes."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for day in range(1, calendar.monthrange(year, month)[1] + 1):
            date = datetime(year, month, day)
            member = f"{date:%Y%m%d}damlbmp_zone.csv"
            paired = {}
            with archive.open(member) as f:
                for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
                    ptid = row["PTID"]
                    if ptid not in (SOURCE, SINK):
                        continue
                    stamp = row["Time Stamp"]
                    key = (stamp, ptid)
                    if key in paired:
                        raise ValueError(f"Duplicate {key} in {member}")
                    paired[key] = tuple(cents(row[k]) for k in PRICE_FIELDS)
            for hour in range(24):
                stamp = date.replace(hour=hour)
                key = stamp.strftime("%m/%d/%Y %H:%M")
                try:
                    src, sink = paired.pop((key, SOURCE)), paired.pop((key, SINK))
                except KeyError as exc:
                    raise ValueError(f"Missing endpoint for {key}") from exc
                # NYISO LBMP = reference energy + loss - published MCC.
                mismatch = (sink[0] - src[0]) - (sink[1] - src[1] + src[2] - sink[2])
                if abs(mismatch) > 3:
                    raise ValueError(
                        f"Zonal price decomposition differs by {mismatch} cents at {key}"
                    )
                yield (stamp.isoformat(timespec="minutes"), *src, *sink)
            if paired:
                raise ValueError(f"Unexpected timestamps in {member}")


def report_rows(raw: bytes, year: int, round_number: int):
    lines = raw.decode("utf-8-sig").splitlines()
    header = next(i for i, line in enumerate(lines) if line.startswith("Period ID,"))
    meta = [r[0] for r in csv.reader(lines[:header]) if r]
    required = {
        f"Spring {year}",
        f"Round {round_number} - Six Month TCCs",
        "Current Status - Finalized",
    }
    if not required.issubset(meta):
        raise ValueError(f"Unexpected report for {year}: {meta}")
    posted = next(s.removeprefix("Posted: ") for s in meta if s.startswith("Posted: "))
    posted = datetime.strptime(posted, "%B %d, %Y").date()
    if posted.year != year or posted.month >= 5:
        raise ValueError(f"Unexpected auction publication date {posted}")
    rows = [
        r
        for r in csv.DictReader(lines[header:])
        if r["Start Date"] == f"05/01/{year}" and r["End Date"] == f"10/31/{year}"
    ]
    return posted.isoformat(), rows


def auction_row(year, round_number, rid, prices, awards):
    posted, nodes = report_rows(prices, year, round_number)
    posted_awards, lots = report_rows(awards, year, round_number)
    locs = {r["PTID"]: cents(r["Nodal Price ($/TCC-Period Duration)"]) for r in nodes}
    path = locs[SINK] - locs[SOURCE]
    buys = [
        r
        for r in lots
        if (r["POI"], r["POW"], r["Award Type"]) == (SOURCE, SINK, "Bid")
    ]
    quotes = {cents(r["MCP ($/TCC-Period Duration)"]) for r in buys}
    if (
        posted != posted_awards
        or len(quotes) != 1
        or abs(next(iter(quotes)) - path) > 1
    ):
        raise ValueError(f"Award and nodal reports do not reconcile in {year}")
    mcp = quotes.pop()
    mw = sum(Decimal(r["TCCs Awarded"]) for r in buys)
    return (
        year,
        round_number,
        rid,
        posted,
        f"{locs[SOURCE] / 100:.2f}",
        f"{locs[SINK] / 100:.2f}",
        f"{mcp / 100:.2f}",
        mw,
    )


def refresh(cache: Path, target: Path = DATA) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    sources = []

    def read(name, url):
        path = cache / name
        if path.exists():
            raw = path.read_bytes()
        else:
            with urlopen(url, timeout=45) as response:
                raw = response.read()
            path.write_bytes(raw)
        # CSV exports can reorder equal-size awards and stamp each download.
        payload = raw
        if name.endswith(".csv"):
            payload = b"\n".join(
                sorted(
                    line
                    for line in raw.splitlines()
                    if not line.startswith(b"Report Created:,")
                )
            )
        sources.append((name, hashlib.sha256(payload).hexdigest(), url))
        return raw

    with tempfile.TemporaryDirectory(dir=target) as tmp:
        stage = Path(tmp)
        with (
            (stage / "hourly.csv.gz").open("wb") as binary,
            gzip.GzipFile(
                fileobj=binary, filename="", mode="wb", mtime=0
            ) as compressed,
            io.TextIOWrapper(compressed, encoding="utf-8", newline="") as hours,
            (stage / "auctions.csv").open("w", newline="") as auctions,
        ):
            hw, aw = (
                csv.writer(hours, lineterminator="\n"),
                csv.writer(auctions, lineterminator="\n"),
            )
            hw.writerow(HOUR_FIELDS)
            aw.writerow(AUCTION_FIELDS)
            for year, rid in ROUND_IDS.items():
                for month in range(5, 11):
                    name = f"{year}{month:02}01damlbmp_zone_csv.zip"
                    raw = read(name, "https://mis.nyiso.com/public/csv/damlbmp/" + name)
                    hw.writerows(month_rows(raw, year, month))
                for round_number, report_id in [(5, rid), (6, ROUND_SIX_IDS[year])]:
                    reports = []
                    for kind in ("nodal_prices", "awards_summary"):
                        url = (
                            f"https://tcc.nyiso.com/tcc/public/view_{kind}_xls_view.do"
                            f"?display=Y&format=csv&roundVersionId={report_id}"
                        )
                        reports.append(read(f"{report_id}-{kind}.csv", url))
                    aw.writerow(auction_row(year, round_number, report_id, *reports))
        with (stage / "sources.csv").open("w", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(("file", "sha256", "url"))
            writer.writerows(sources)
        for path in stage.iterdir():
            os.replace(path, target / path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "build" / "nyiso")
    refresh(parser.parse_args().cache)
