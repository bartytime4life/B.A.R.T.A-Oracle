import unittest
import json
from unittest.mock import patch
from decimal import Decimal
import statement16 as s
import check_public as privacy


class Statements(unittest.TestCase):
    def test_ledger(self):
        d=s.release()
        prev=s.g.release()["cases"]
        eligible={c["signal"] for c in prev if not c["outcome"]}
        self.assertTrue(set(d["facts"])<=eligible)
        self.assertEqual(len(eligible-set(d["facts"])),405)
        for f in d["facts"].values():
            self.assertEqual(s.bridge(f["amounts"]),(0,0))
            self.assertEqual(f["y"],int(f["amounts"]["O"]>0))
            self.assertNotIn(f["acc"],s.g.CONFLICT)
        self.assertEqual(sum(f["y"] for f in d["facts"].values()),12)
        self.assertFalse(d["tradeEligible"])

    def test_receipt(self):
        d=s.release()
        with patch.object(s,"PIN","bad"),self.assertRaises(ValueError):
            s.release()
        self.assertEqual(len(d["docs"]),51)
        self.assertEqual(sum(bool(x) for x in d["index"].values()),145)
        for key in d["events"]:
            self.assertLess(d["docs"][key]["accepted"],"2016")
            self.assertNotIn("y",d["docs"][key])

    def test_disclosures(self):
        self.assertEqual(s.number("USD (1,230.40) 9"),Decimal("-1230.40"))
        for v in ("— 22","(2","-- 2","none"):
            with self.assertRaises(ValueError):
                s.number(v)
        a=dict(O=4,I=-3,F=-1,B=3,E=3,D=0)
        self.assertEqual(s.bridge(a),(0,0))
        self.assertEqual(s.bridge(dict(a,X=-1,E=4)),(-1,-1))
        del a["I"]
        with self.assertRaises(ValueError):
            s.bridge(a)

    def test_study(self):
        r=s.release()["stats"]
        self.assertEqual(r["same"]["scores"]["forward"]["n"],386)
        self.assertEqual(r["expanded"]["scores"]["timing"]["n"],409)
        self.assertLess(r["lagLoss"]["interval"][0],0)
        self.assertGreater(r["lagLoss"]["interval"][1],0)
        with self.assertRaises(ValueError):
            s.lag(dict(period="2014-03-31",accepted="2014-02-02"))

    def test_privacy(self):
        with self.assertRaises(ValueError):
            privacy.inspect_range("0"*40,"1"*40)
        with patch.object(privacy,"git",side_effect=[b"",b"a"*40,b"unapproved"]):
            with self.assertRaisesRegex(ValueError,"identity|author"):
                privacy.inspect_range("1"*40,"2"*40)
        for name in ("raw/input",".private/file","test.sqlite"):
            with self.assertRaises(ValueError):
                privacy.scan(name,b"")
        for payload in json.loads(s.canonical([s.release(),s.g.release()])):
            privacy.scan("decoded",s.canonical(payload).encode())
