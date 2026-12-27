from datetime import date
import unittest
from unittest.mock import patch

import quarterly as q


class Monitor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=q.release()

    def test_span(self):
        timeline=q.timeline()
        self.assertFalse(timeline["tradeEligible"])
        self.assertEqual(len(timeline["frames"]),34)
        for f in timeline["frames"]:
            r=f["item"]["report"]
            self.assertLessEqual(max(r["filed"],r["accepted"][:10]),f["asOf"])
            self.assertEqual(len(f["item"]["sha256"]),64)
            for x in f["deadlines"]:
                self.assertEqual(x["days"],(date.fromisoformat(x["due"])-date.fromisoformat(f["asOf"])).days)

    def test_bridge(self):
        h=q.review(self.d,"YELL","2023-05-03")["history"]
        self.assertEqual([x["margin"]//100000 for x in h],[1914,2067,2017,1431,1254])
        self.assertEqual(h[-2]["netBaseProxyChange"],-40500000)
        self.assertEqual(h[-2]["managedChange"],-34600000)
        self.assertEqual(h[-1]["netBaseProxy"],413400000)
        self.assertEqual(h[-1]["marginChange"],-17700000)

    def test_waiver_and_late_report(self):
        a=q.review(self.d,"YELL","2023-07-09")
        self.assertNotIn("Waiver changes test basis",a["alerts"])
        b=q.review(self.d,"YELL","2023-07-10")
        self.assertIn("Waiver changes test basis",b["alerts"])
        self.assertEqual(b["deadlines"][0]["days"],2)
        self.assertNotIn("YELL2023-06-30",[x["key"] for x in b["history"]])
        c=q.review(self.d,"YELL","2023-08-14")
        self.assertEqual(c["history"][-1]["margin"],-16000000)
        self.assertEqual(c["history"][-1]["test"],"Waived")
        self.assertTrue(c["closed"])
        self.assertFalse(c["deadlines"])

    def test_supersession(self):
        for day,due in [("2024-09-09","2024-09-20"),("2024-09-10","2024-10-21"),("2024-10-18","2024-12-23")]:
            a=q.review(self.d,"SAVE",day)
            self.assertEqual(a["deadlines"][0]["due"],due)
            self.assertEqual(len(a["deadlines"]),2)
        self.assertEqual(a["history"][-1]["unused"],0)
        self.assertFalse(q.review(self.d,"SAVE","2024-11-18")["deadlines"])

    def test_refuse_missing_and_stale(self):
        self.assertEqual(q.review(self.d,"JBHT","2023-01-01")["state"],"ABSTAIN")
        self.assertEqual(q.review(self.d,"JBHT","2027-09-30")["state"],"ABSTAIN")
        with self.assertRaises(ValueError):
            q.parse("YELL2022-06-30",b"Missing table")
        with patch.object(q,"PIN","changed"),self.assertRaises(ValueError):
            q.release()

    def test_new_amendment_held(self):
        pending={"filingDate":"2026-11-05","accession":"new","form":"10-Q/A"}
        with patch.object(q.filings,"index",return_value=({"rows":[pending]},{})):
            result=q.watch(self.d,"JBHT","2026-11-06",b"test")
        self.assertEqual(result["pending"],[pending])
        self.assertEqual(result["state"],"ABSTAIN")
