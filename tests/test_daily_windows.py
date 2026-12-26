import unittest
from copy import deepcopy
from datetime import date, timedelta

from daily_windows import clovis_review, extract, release, snapshot, validate


class WindowTests(unittest.TestCase):
    def test_counts_and_publication(self):
        self.assertEqual([10, 62, 61], [len(w["rows"]) for w in release()])
        for w in release():
            for key, cutoff in [("prices", w["publication"]), ("terms", w["terms"]["filed"])]:
                before = (date.fromisoformat(cutoff) - timedelta(days=1)).isoformat()
                self.assertFalse(snapshot(w["issue"], before)[key])
                result = snapshot(w["issue"], cutoff)
                self.assertTrue(result[key])
                self.assertFalse(result["tradeEligible"])
                self.assertEqual("DENY", result["ranking"])

    def test_fail_closed(self):
        for change in ("missing", "duplicate", "price", "mean", "holiday"):
            w = deepcopy(release()[1])
            rows = w["rows"]
            if change == "missing":
                rows.pop(7)
            elif change == "duplicate":
                rows.insert(2, rows[2])
            elif change == "price":
                rows[0][1] = 0
            elif change == "mean":
                rows[10][2] += 5
            else:
                rows[5][0] = "2010-11-25"
            with self.assertRaises(ValueError):
                validate(w)

    def test_no_rounded_mean_as_close(self):
        self.assertEqual([], extract("11/16/2015  $30.24    12/16/2015  $30.73"))
        self.assertEqual([["2010-11-01",421,421]], extract("11/1/2010   $4.21  $4.21"))
        review = clovis_review()
        self.assertFalse(review["priceEligible"])
        self.assertEqual(61, len(review["means"]))
        self.assertTrue(all(lo < hi for _, lo, hi in review["conditionalBoundsCents"][1:]))
        self.assertNotIn(review["issue"], [x["issue"] for x in release()])
