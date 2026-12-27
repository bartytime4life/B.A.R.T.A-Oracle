import unittest
from unittest.mock import patch

import distress as d


class Distress(unittest.TestCase):
    def setUp(self):
        self.data = d.release()
        self.rows = self.data["rows"]

    def test_evidence(self):
        self.assertFalse(self.data["tradeEligible"])
        self.assertEqual(36,len(self.rows))
        self.assertEqual(7,len(set(r["cik"] for r in self.rows)))
        for r in self.rows:
            self.assertEqual(r["flags"],d.flags(r))
            self.assertEqual(r["label"],d.outcome(r))
            self.assertLess(r["report"]["period"],r["report"]["filed"])
            self.assertTrue(r["report"]["url"].startswith("https://www.sec.gov/Archives/"))
            if r["event"]:
                self.assertLessEqual(r["event"]["period"],r["event"]["filed"])
        with patch.object(d,"PIN","changed"), self.assertRaises(ValueError):
            d.release()

    def test_case_counts(self):
        strict, loose = self.data["scores"][:2]
        self.assertEqual((0,3,0,31,2),tuple(strict[k] for k in ("tp","fn","fp","tn","censored")))
        self.assertEqual((2,1,16,15,2),tuple(loose[k] for k in ("tp","fn","fp","tn","censored")))
        for r in self.rows:
            if r["label"]=="Acquisition":
                self.assertEqual(2,sum(d.flags(r)))
                self.assertEqual(1,d.evaluate([r])[0]["censored"])

    def test_event_boundary_and_leakage(self):
        r = next(r for r in self.rows if r["name"]=="FINOVA" and r["label"]=="Chapter 11")
        self.assertEqual("No observed filing",d.outcome(r,364))
        self.assertEqual("Chapter 11",d.outcome(r,365))
        self.assertEqual("No observed filing",d.outcome(r,disclosure=True))
        self.assertEqual(d.flags(r),d.flags(dict(r,event=None,label=None)))
        with self.assertRaises(ValueError):
            d.outcome(dict(r,event=dict(r["event"],period=r["report"]["filed"])))

    def test_signed_cash_and_perimeter(self):
        cit = next(r for r in self.rows if "longOnly" in r)
        self.assertEqual([63750700000,66545400000],cit["debt"])
        self.assertFalse(all(d.flags(cit)))
        self.assertTrue(all(d.flags(cit,True)))
        self.assertFalse(all(d.flags(cit,True,1)))
        self.assertEqual([True,True,True],d.flags(dict(volume=[1,2],debt=[2,1],cash=[-5,-1])))
        self.assertEqual([False]*3,d.flags(dict(volume=[1,1],debt=[1,1],cash=[-1,-1])))

    def test_source_mismatch(self):
        with self.assertRaises(ValueError):
            d.pair("debt 200 300","Debt",(300,200),1000)
