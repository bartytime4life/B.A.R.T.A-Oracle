import json
import unittest

import auctions
import settlements


class AuctionTests(unittest.TestCase):
    def sample(self, **patch):
        row = dict(symbol="HES", day="2025-07-10", venue="XNYS", price="100.00",
                   condition="closing_print", size=100, printed_at="2025-07-10T20:00:00Z")
        row.update(patch)
        return json.dumps(row).encode()

    def test_full_synthetic_input_cannot_certify_or_leak_prices(self):
        request = auctions.audit()
        self.assertEqual(request["missing"], 76)
        lines = []
        for row in request["sessions"]:
            day = row["day"]
            stamp = day + ("T20:00:02Z" if "2025-03-09" < day < "2025-11-02" else "T21:00:02Z")
            lines.append(self.sample(symbol=row["symbol"], day=day, printed_at=stamp, venue=row["venue"]))
        report = auctions.audit(b"\n".join(lines))
        self.assertEqual((report["verified"], report["missing"], report["supplied"]), (0, 0, 76))
        self.assertTrue(report["requiresSourceReview"])
        self.assertNotIn("100.00", json.dumps(report))

    def test_reject_wrong_market_marks_time_and_duplicates(self):
        for patch in (dict(venue="XNAS"), dict(condition="official_close"), dict(condition="corrected_close"),
                      dict(size=True), dict(size=0), dict(price="NaN"), dict(price=-1),
                      dict(printed_at="2025-07-10T21:00:00Z"), dict(printed_at="2025-07-10T20:15:00Z"),
                      dict(day="2025-07-09"), dict(symbol="HESQ")):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                auctions.audit(self.sample(**patch))
        for raw in (self.sample().decode().encode("utf-16le"), self.sample()+b"\n"+self.sample(), b'{"size":3,'+self.sample()[1:], b""):
            with self.assertRaises(ValueError):
                auctions.audit(raw)

    def test_partial_evidence_retains_gaps(self):
        report = auctions.audit(self.sample())
        self.assertEqual(report["missing"], 75)
        self.assertEqual(sum(r["comparison"] == "review" for r in report["sessions"]), 1)

    def test_extended_source_paths_and_exits(self):
        self.assertIn("/other/", settlements.archive_url("202605a"))
        self.assertNotIn("/other/", settlements.archive_url("202606a"))
        with self.assertRaises(ValueError):
            settlements.archive_url("202612b")
        data = settlements.dashboard()
        self.assertTrue(all(row[0] < "2024-09-30" for row in data["AUDAQ"]["rows"]))
        outcomes = settlements.close_review()["outcomes"]
        self.assertEqual(outcomes["AUDAQ"]["planCents"], 0)
        for name in ["YELLQ", "SICPQ", "BIGGQ", "SRNEQ", "WEWKQ"]:
            self.assertIsNone(outcomes[name]["planCents"])

    def test_old_equity_notice_dates_are_distinct_from_price_cutoffs(self):
        outcomes = settlements.close_review()["outcomes"]
        groups = settlements.dashboard()
        for symbol, count in {"JOANQ": 11, "EXPRQ": 57, "TCSGQ": 10}.items():
            outcome = outcomes[symbol]
            self.assertEqual(outcome["planCents"], 0)
            self.assertLessEqual(outcome["effective"], outcome["noticeDate"])
            rows = groups[symbol]["rows"]
            self.assertEqual(sum(row[2] is not None for row in rows), count)
            self.assertTrue(all(row[0] < outcome["effective"] for row in rows))
        self.assertEqual(outcomes["EXPRQ"]["effective"], "2024-12-31")
        self.assertEqual(outcomes["EXPRQ"]["noticeDate"], "2025-01-02")
        self.assertIsNone(outcomes["ENDPQ"]["planCents"])
