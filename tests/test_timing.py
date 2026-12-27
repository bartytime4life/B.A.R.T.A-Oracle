from decimal import Decimal as D
import unittest
from unittest.mock import patch
import timing as t


class EventTime(unittest.TestCase):
    def test_cutoff_and_dst(self):
        for stamp,expected in [
            ("2025-02-14T14:00:00Z","2025-02-14"),
            ("2025-02-14T14:00:01Z","2025-02-18"),
            ("2025-03-10T13:00:00Z","2025-03-10"),
            ("2025-03-10T13:00:01Z","2025-03-11"),
            ("2025-01-09T12:00:00Z","2025-01-10"),
            ("2023-02-17T21:00:00Z","2023-02-21")]:
            self.assertEqual(t.clock(stamp)["first"],expected)
        self.assertEqual(t.clock("2025-03-10T09:30:00-04:00")["phase"],"Regular")
        for stamp in ["2025-02-03T14:00:00","2026-02-05T05:00:00Z","2025-11-28T18:01:00Z"]:
            with self.assertRaises(ValueError):
                t.clock(stamp)

    def test_income_and_suspension(self):
        prices={d:(D(10),D(10)) for d in t.calendar(2025)}
        first="2025-02-13"
        p=t.windows(prices,first,("2025-02-14","1"))["paths"]
        self.assertEqual(t.net(p[0],0),D(".1"))
        self.assertEqual(t.net(p[3],0),0)
        self.assertAlmostEqual(float(t.net(p[0],25)),(10*.9975+1)/10.025-1)
        prices.pop("2025-02-14")
        self.assertIsNone(t.net(t.windows(prices,first)["paths"][2],25))
        for cost in [-1,True,101]:
            with self.assertRaises(ValueError):
                t.net(p[0],cost)

    def test_evidence(self):
        data=t.release()
        self.assertFalse(data["tradeEligible"])
        self.assertEqual(len(data["scores"]),90)
        rows=data["rows"]
        self.assertEqual(sum(x["group"]=="Original" for x in rows),11)
        self.assertEqual(len({x["receipt"]["providerId"] for x in rows if "receipt" in x}),10)
        for x in rows:
            if x.get("notice"):
                self.assertLessEqual(x["notice"]["accepted"],x["report"]["accepted"])
            if x.get("excluded"):
                self.assertNotIn("paths",x)
        nk=next(x for x in rows if x["symbol"]=="NKLA")
        self.assertEqual(nk["first"],"2025-02-19")
        self.assertIn("blocked",nk["paths"][2])
        self.assertEqual(data["scores"]["cash-0-20-25"]["n"],7)
        with patch.object(t,"PIN","bad"),self.assertRaises(ValueError):
            t.release()

    def test_matched_exposure(self):
        for name,count,above in [("cash",3,29),("dual",4,23)]:
            s=t.release()["scores"][name+"-0-20-25"]
            self.assertEqual((s["masks"],s["atLeast"]),(35,above))
            self.assertAlmostEqual(s["matched"],s["hold"]*count/7)
            self.assertAlmostEqual(s["selection"],s["screen"]-s["matched"])
            self.assertLess(s["selection"],0)

    def test_paired(self):
        rows=t.release()["rows"]
        for rule in ("cash","dual"):
            s=t.score(rows,rule)
            selected=[x for x in rows if x["group"]=="Repeat" and "paths" in x]
            delta=[-x["paths"][2]["net"]["25"] if x[rule] else 0 for x in selected]
            self.assertAlmostEqual(s["difference"],sum(delta)/7)
            for i,x in enumerate(selected):
                self.assertAlmostEqual(s["without"][x["symbol"]],(sum(delta)-delta[i])/6)
            with self.assertRaises(ValueError):
                t.score(selected+selected,rule)
