import csv
import gzip
import io
from pathlib import Path
import shutil
import tempfile
import unittest
import zipfile

from nodex.nyiso import DATA, PRICE_FIELDS, month_rows
from nodex.study import bid_result, replay, settle_hour, value_from_history


class TestStudy(unittest.TestCase):
    def test_published_congestion_sign_and_loss_residual(self):
        inputs = dict(
            hud_mcc=-5945,
            nyc_mcc=-25107,
            hud_lbmp=20566,
            nyc_lbmp=40020,
            hud_loss=1306,
            nyc_loss=1597,
        )
        self.assertEqual(settle_hour(inputs), (19162, 19454, 291))
        self.assertEqual(settle_hour(dict(inputs, hud_mcc=-25500))[0], -393)

    def test_uniform_price_and_unallocated_tie(self):
        self.assertEqual(bid_result(500000, 495963, 236566), -259397)
        self.assertEqual(bid_result(495963, 495963, 236566), 0)
        self.assertEqual(bid_result(495962, 495963, 236566), 0)

    def test_pinned_ledger(self):
        seasons = replay()
        self.assertEqual(sum(len(s["daily"]) * 24 for s in seasons), 39744)
        self.assertEqual(sum(s["rule_pnl"] for s in seasons[3:]), -78959)
        self.assertEqual(sum(s["always_buy"] for s in seasons[3:]), -1213235)
        self.assertEqual(
            (seasons[-2]["tail_unhedged"], seasons[-2]["tail_hedged"]), (23712, 7297)
        )
        self.assertEqual(value_from_history(seasons), 292021)

    def test_delivery_and_current_auction_cannot_change_its_bid(self):
        original = replay()
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            shutil.copy(DATA / "auctions.csv", data / "auctions.csv")
            with (data / "auctions.csv").open() as f:
                reader = csv.DictReader(f)
                records = list(reader)
            for row in records:
                if row["year"] == "2025":
                    row["path_usd"] = "0.01"
            with (data / "auctions.csv").open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=reader.fieldnames)
                writer.writeheader()
                writer.writerows(records)
            with (
                gzip.open(DATA / "hourly.csv.gz", "rt") as src,
                gzip.open(data / "hourly.csv.gz", "wt") as dst,
            ):
                rows = csv.DictReader(src)
                writer = csv.DictWriter(dst, fieldnames=rows.fieldnames)
                writer.writeheader()
                for row in rows:
                    if row["hour_beginning_ept"].startswith("2025"):
                        row["hud_mcc"] = int(row["hud_mcc"]) + 1000
                    writer.writerow(row)
            changed = replay(data)
        self.assertEqual(original[:-2], changed[:-2])
        self.assertEqual(original[-2]["limit"], changed[-2]["limit"])
        self.assertEqual(original[-2]["tail_value"], changed[-2]["tail_value"])
        self.assertNotEqual(original[-2]["receipt"], changed[-2]["receipt"])
        self.assertNotEqual(original[-1]["limit"], changed[-1]["limit"])

    def test_prior_print_execution_and_unfunded_tail_budget(self):
        seasons = replay()
        pnl = [
            bid_result(s["clearing"], s["round6"]["clearing"], s["receipt"])
            for s in seasons[3:]
        ]
        self.assertEqual(pnl, [0, -16270, 0, -183574, 0, 0])
        case = seasons[-2]
        self.assertEqual(case["tail_value"], 1778231)
        self.assertEqual(round(0.9 * case["limit"] + 0.1 * case["tail_value"]), 497628)
        self.assertEqual(case["round6"]["posted"], "2025-03-27")
        self.assertEqual(
            case["hourly_prices"][85 * 24 + 17],
            [20566, 1306, -5945, 40020, 1597, -25107],
        )

    def test_duplicate_and_missing_endpoint_rejected(self):
        header = ",".join(("Time Stamp", "Name", "PTID", *PRICE_FIELDS))
        row = "05/01/2025 00:00,HUD VL,61758,0.00,0.00,0.00"
        for lines, message in [([row], "Missing"), ([row, row], "Duplicate")]:
            raw = io.BytesIO()
            with zipfile.ZipFile(raw, "w") as archive:
                archive.writestr(
                    "20250501damlbmp_zone.csv", "\n".join([header, *lines])
                )
            with self.assertRaisesRegex(ValueError, message):
                list(month_rows(raw.getvalue(), 2025, 5))
