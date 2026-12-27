from datetime import datetime, date, timedelta
import unittest

import payroll as p


class PayrollTests(unittest.TestCase):
    def setUp(self):
        self.data = p.release()
        self.tape = self.data["tape"]

    def test_clock_and_future_invariance(self):
        instant = datetime.fromisoformat("2009-01-09T08:30:00-05:00")
        before = p.as_of(self.tape,instant-timedelta(seconds=1))
        after = p.as_of(self.tape,instant)
        self.assertEqual(before["prints"][-1]["period"],"2008-11")
        self.assertEqual(after["prints"][-1]["first"],-524)
        self.assertEqual(after["threeMonth"],-240-533-524)
        self.assertEqual(after,p.as_of(self.tape[:12],instant))
        self.assertNotIn("retrospective",after)

    def test_block_missing_and_stale(self):
        for t in ["2007-01-01","2008-08-02","2008-09-06","2015-12-31"]:
            self.assertIsNone(p.as_of(self.tape,datetime.fromisoformat(t+"T17:00Z"))["threeMonth"])
        for t in ["2016-01-01T00:00Z","2009-01-01"]:
            with self.assertRaises(ValueError):
                p.as_of(self.tape,datetime.fromisoformat(t))

    def test_evidence(self):
        self.assertEqual(len(self.tape),93)
        self.assertEqual(sum("excluded" in x for x in self.tape),4)
        for row in self.tape:
            self.assertIn(row["source"],self.data["receipts"])
            if "excluded" in row:
                self.assertNotIn("released",row)
                self.assertNotIn("first",row)
            else:
                self.assertEqual(row["first"],self.data["retrospective"][row["period"]][0])
                self.assertLess(row["period"],row["released"][:7])
        self.assertFalse(self.data["tradeEligible"])
        self.assertEqual(self.data["state"],"ABSTAIN")

    def test_rolling_gap(self):
        v=dict(sorted(self.data["retrospective"].items()))
        self.assertEqual(p.stats(v),self.data["stats"])
        self.assertEqual(p.stats(v)["rollingN"],435)
        self.assertEqual(sum((a<0)!=(c<0) for a,b,c in v.values()),27)
        self.assertNotIn("2003-03",v)
        self.assertNotIn("2003-04",v)

    def test_synthetic_headline(self):
        text=b"Embargoed until 8:30 a.m. (EDT) April 5, 2013 Employment Situation -- March 2013 Payroll employment fell by 111,000"
        self.assertEqual(p.headline(text,date(2013,4,5),"2013-03"),("2013-04-05T12:30:00Z",-111))
        for bad in [text.replace(b"EDT",b"UTC"),text.replace(b"March",b"May"),text+b" corrected"]:
            with self.assertRaises(ValueError):
                p.headline(b" "*5+bad,date(2013,4,5),"2013-03")
