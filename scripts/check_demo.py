"""Exercise the offline auction flow in a real browser. Run from a checkout."""

from pathlib import Path
from decimal import Decimal
import csv
import shutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=shutil.which("chromium"))
    page = b.new_page(
        viewport={"width": 1240, "height": 900},
        device_scale_factor=1,
        offline=True,
        accept_downloads=True,
    )
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_content((ROOT / "docs/index.html").read_text())
    field = page.locator

    def select(y):
        field("#year").select_option(str(y))

    def submit():
        field("#form button[type=submit]").click()

    def weight(w):
        field("#weight").fill(str(w))

    # 2025 entry, second round and day audit, as displayed in a browser with networking off.
    assert not field("#settled").is_visible()
    assert (
        not field("#priorQuote").is_visible()
        and field("#bid").input_value() == "3553.39"
    )
    submit()
    assert (
        field("#round").text_content().startswith("Round 6")
        and not field("#settled").is_visible()
    )
    assert (
        "$4,959.63" in field("#priorQuote").inner_text()
        and "$5,020.99" not in field("body").inner_text()
    )
    field("#priorQuote button").click()
    assert field("#bid").input_value() == "4959.63"
    submit()
    assert field("#pnl").inner_text() == "$0.00" and field("#tickets tr").count() == 2
    field("#restart").click()
    weight(10)
    assert field("#bid").input_value() == "4976.28"
    submit()
    assert (
        field("#pnl").inner_text() == "-$2,593.97" and field("#tickets tr").count() == 1
    )
    assert "$72.97" in field("#book").inner_text()
    field("#bestDay").click()
    assert field("#date").inner_text() == "2025-07-25"
    field("#hourDetail summary").click()
    assert (
        "$191.62" in field("#hourMath").inner_text()
        and "$2.92" in field("#hourMath").inner_text()
    )
    field("#hour").select_option("0")
    assert "$191.62" not in field("#hourMath").inner_text()
    with page.expect_download() as dl:
        field("#download").click()
    rows = list(csv.DictReader(Path(dl.value.path()).open()))
    assert len(rows) == 184 and Decimal(rows[-1]["own_cumulative_pnl_usd"]) == Decimal(
        "-2593.97"
    )
    # Full matrix: ties in both rounds go unfilled, and a buyer can always change the next limit.
    for y in range(2021, 2027):
        select(y)
        p5, p6 = page.evaluate("[season().clearing,season().round6.clearing]")
        field("#bid").fill(f"{p5 / 100:.2f}")
        submit()
        assert field("#round").text_content().startswith("Round 6")
        field("#bid").fill(f"{p6 / 100:.2f}")
        submit()
        assert (
            field("#pnl").inner_text() == "$0.00" and field("#tickets tr").count() == 2
        )
        field("#restart").click()
        field("#pass").click()
        field("#bid").fill(f"{(p6 + 1) / 100:.2f}")
        submit()
        assert field("#cost").inner_text() == f"${p6 / 100:,.2f}"
        assert field("#tickets tr").count() == 2
    page.set_viewport_size({"width": 375, "height": 812})
    select(2025)
    for action in (
        None,
        lambda: field("#pass").click(),
        lambda: field("#pass").click(),
        lambda: field("#hourDetail summary").click(),
    ):
        if action:
            action()
        assert page.evaluate("document.documentElement.scrollWidth") <= 375
    assert not errors, errors
    print(
        "All six years, two rounds, ties, risk weight, fills, CSV, hourly pricing and mobile layout passed."
    )
    b.close()
