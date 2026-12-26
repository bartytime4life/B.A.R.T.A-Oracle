import unittest
from unittest.mock import patch
from pathlib import Path

from vintages import release, snapshot, reproduce
from us_history import ISSUES


class VintageTests(unittest.TestCase):
    def test_filed_after_acceptance(self):
        self.assertEqual([], snapshot("2023-11-02", ISSUES["AAPL"])["filings"])
        apple, = snapshot("2023-11-03", ISSUES["AAPL"])["filings"]
        self.assertEqual(352583000000, apple["usd"]["us-gaap:Assets"])
        self.assertEqual("0000320193-23-000106", apple["id"])

    def test_history_is_not_overwritten(self):
        key = "0000886158-common"
        before = snapshot("2020-07-07", key)["filings"]
        after = snapshot("2020-07-08", key)["filings"]
        self.assertEqual(before, after[:1])
        self.assertEqual([7790515000, 7694347000], [x["usd"]["us-gaap:Assets"] for x in after])

    def test_cancellation_is_not_delisting(self):
        key = "0000886158-common"
        self.assertIsNone(snapshot("2023-07-20", key)["grossCents"])
        self.assertIsNone(snapshot("2023-09-28", key)["grossCents"])
        self.assertEqual(0, snapshot("2023-09-29", key, 999)["grossCents"])
        self.assertIsNone(snapshot("2026-12-26", "0000719739-common")["grossCents"])

    def test_no_price_backfill_or_cash(self):
        key = "0001418091-common"
        self.assertFalse(snapshot("2022-07-25", key)["reportedPrices"])
        self.assertIsNone(snapshot("2022-10-27", key)["grossCents"])
        result = snapshot("2022-10-28", key, 3)
        self.assertEqual([3931, 4893], [x["cents"] for x in result["reportedPrices"]])
        self.assertEqual(16260, result["grossCents"])
        self.assertEqual(0, result["cashCreditedCents"])
        self.assertFalse(result["tradeEligible"])
        for bad in [0, -1, True, 1.5, 1000001]:
            with self.assertRaises(ValueError):
                snapshot("2022-10-28", key, bad)

    def test_binding(self):
        issues = release()["issues"]
        figis = {x["figi"] for x in issues.values() if x["figi"]}
        self.assertEqual(5, len(figis))
        for symbol, key in ISSUES.items():
            self.assertEqual(symbol, issues[key]["symbol"])
            self.assertIn(issues[key]["figi"], figis)
        tape = dict(issue=ISSUES["AAPL"], symbol="AAPL", basis="raw USD cents",
                    rows=[["2023-11-03", 100]], source="synthetic")
        archive = dict(stocks=[tape], sha256={"AAPL-eod.json": "test"})
        self.assertIsNone(snapshot("2023-11-04", tape["issue"], archive=archive)["sessionCloseCents"])
        tape["symbol"] = "TSLA"
        with self.assertRaises(ValueError):
            snapshot("2023-11-03", tape["issue"], archive=archive)

    @patch("vintages.read_limited", return_value=b"wrong filing")
    def test_wrong_document(self, _):
        with self.assertRaisesRegex(ValueError, "Unexpected original"):
            reproduce(Path("."))
