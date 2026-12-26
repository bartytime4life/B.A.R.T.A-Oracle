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
        self.assertIsNone(snapshot("2024-11-07", "0000719739-common")["grossCents"])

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

    def test_exit_boundaries(self):
        from datetime import date, timedelta
        data = release()
        self.assertEqual(8, len(data["outcomes"]))
        for row in data["outcomes"]:
            key = row["issue"]
            day = max(row["filed"], row["effective"])
            prev = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
            self.assertIsNone(snapshot(prev, key)["grossCents"])
            report = snapshot(day, key, 2)
            self.assertEqual(0, report["cashCreditedCents"])
            symbol = data["issues"][key]["symbol"]
            expected = dict(SIVB=0, ATVI=9500, CERN=9500, TIF=13150, JCP=0, CHK=0, BBBY=0, TWTR=5420)
            self.assertEqual(2 * expected[symbol], report["grossCents"])
            self.assertTrue(row["source"].startswith("https://www.sec.gov/Archives/"))
        with self.assertRaises(KeyError):
            snapshot("2023-12-01", "CHK")

    def test_cohort_does_not_drop_disappearing_names(self):
        from discovery import attrition
        raw = b"date,symbol,x\n01,A,1\n01,B,1\n02,C,1\n03,A,1\n"
        self.assertEqual(attrition(raw)["01"], dict(original=2, absentAtEnd=1,
                         presentAtEnd=1, gapThenReturn=1, ranking="DENY"))
        with self.assertRaises(ValueError):
            attrition(raw+b"01,A,1\n")

    def test_observation_cutoffs(self):
        from datetime import date, timedelta
        data = release()
        self.assertEqual(12, len(data["prices"]))
        self.assertEqual({p["issue"] for p in data["prices"]}, {x["issue"] for x in data["outcomes"]})
        for p in data["prices"]:
            previous = (date.fromisoformat(p["filed"]) - timedelta(days=1)).isoformat()
            self.assertNotIn(p, snapshot(previous, p["issue"])["reportedPrices"])
            self.assertIn(p, snapshot(p["filed"], p["issue"])["reportedPrices"])
        svb = snapshot("2024-11-08", "0000719739-common")
        self.assertEqual((10604, 0), (svb["reportedPrices"][0]["cents"], svb["grossCents"]))

    def test_invalid_observations(self):
        from vintages import check_events
        for bad in (dict(cents=0), dict(cents=True), dict(issue="CHK"),
                    dict(filed="2019-01-01"), dict(date="2022-11-02", filed="2022-11-03")):
            d = release()
            d["prices"][0].update(bad)
            with self.assertRaises(ValueError):
                check_events(d)
        d = release()
        d["prices"].append(d["prices"][0])
        with self.assertRaises(ValueError):
            check_events(d)

    def test_reverse_split(self):
        from vintages import check_events
        d = release()
        chk = next(p for p in d["prices"] if "splitFactor" in p)
        self.assertEqual(284, chk["cents"])
        chk["cents"] = 56800
        with self.assertRaises(ValueError):
            check_events(d)
