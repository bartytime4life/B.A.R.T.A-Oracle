import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import discovery as d


class DiscoveryTests(unittest.TestCase):
    def test_pinned_scores_and_exits(self):
        data = json.loads(d.bundle()[len("globalThis.EquitAI="):-1])
        a = data["audit"]
        self.assertEqual((68420, 1234, 72, 285), tuple(a[k] for k in
                         ("rows", "identifiers", "dates", "absentAtEnd")))
        self.assertEqual("CC BY 4.0", a["license"])
        self.assertFalse(a["tradeEligible"])
        self.assertIsNone(a["filingsAfterDate"])
        self.assertEqual(0, a["linkedScoreRows"])
        self.assertEqual(["FRC"], [e["symbol"] for e in a["exitChecks"] if e["overlap"]])
        self.assertEqual(3, sum(bool(x["removal"]) for x in a["exitChecks"]))
        for e in a["exitChecks"]:
            if e["removal"]:
                self.assertLess(e["suspended"], e["removal"])
        self.assertEqual(8, a["filingSpotChecks"])
        for f in data["reviews"]["filings"]:
            self.assertIn(f["id"].replace("-", ""), f["url"])
            self.assertLess(f["period"], f["accepted"][:10])
            self.assertLessEqual(f["accepted"][:10], f["filed"])
        apple = next(x for x in data["reviews"]["filings"] if x["symbol"] == "AAPL")
        self.assertEqual("2023-11-02 18:08:27", apple["accepted"])
        self.assertEqual("2023-11-03", apple["filed"])

    def test_candidate_never_inherits_license(self):
        header = ",".join(d.HEADER).encode() + b"\n"
        row = b"2018-01-01,NA,5,7,10,7,4,73,72.8239\n"
        a = d.audit_csv(header + row * 2)
        self.assertEqual((1, 0, "Unknown", "QUARANTINE"),
                         (a["duplicates"], a["missing"], a["license"], a["state"]))
        for bad in [row.replace(b",73,", b",72,"), row.replace(b",10,", b",11,"),
                    row.replace(b"-01,", b"-02,"), b","]:
            with self.assertRaises(ValueError):
                d.audit_csv(header + bad)

    def test_late_filing(self):
        a = d.audit_csv(b"date,symbol,filing_date\n2023-11-01,AAPL,2023-11-03\n")
        self.assertEqual(1, a["filingsAfterDate"])
        self.assertFalse(a["tradeEligible"])

    def test_review_scope(self):
        now = datetime(2026, 12, 26, tzinfo=timezone.utc)
        row = dict(full_name="org/repo", pushed_at="2026-12-01T00:00:00Z", license=dict(spdx_id="MIT"))
        result = d.candidates("GH", json.dumps(dict(items=[row])), now)[0]
        self.assertEqual(("code only", "INVESTIGATE", False),
                         (result["scope"], result["state"], result["tradeEligible"]))
        for override in [dict(archived=True), dict(license=None), dict(pushed_at="2024-10-01T00:00:00Z")]:
            self.assertEqual("HOLD", d.candidates("GH", json.dumps(dict(items=[row | override])), now)[0]["state"])
        with self.assertRaises(ValueError):
            d.candidates("HF", '[{"id":"<a>/bad"}]', now)

    @patch("discovery.build_opener", side_effect=OSError)
    def test_unavailable_sources(self, opener):
        with self.assertRaises(ValueError):
            d.search("https://example.org")
        opener.assert_not_called()
        report = d.search("equity scores")
        self.assertTrue(all("error" in x for x in report["sources"].values()))
        self.assertEqual([], report["results"])
        self.assertFalse(report["tradeEligible"])
