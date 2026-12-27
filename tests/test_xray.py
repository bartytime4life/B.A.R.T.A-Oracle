import unittest
from decimal import Decimal
from tempfile import TemporaryDirectory
from pathlib import Path
import xray as x


def filing():
    return dict(acc="a",cik=1000000000,name="Fixture",fy="2013",fp="Q1",sic=3100,form="10-Q",
                end="20130331",accepted="2013-05-12",filed="20130512",cash=8,due=8,cfo=-1)


class XrayTests(unittest.TestCase):
    def test_receipt(self):
        d=x.release()
        self.assertFalse(d["tradeEligible"])
        self.assertEqual(sum(a["indexed"] for a in d["forms"].values()),70769)
        self.assertEqual((len(d["signals"]),len(d["exceptions"]),len(d["previous"])),(443,98,26))
        self.assertEqual([[a["observed"] for a in g] for g in d["study"]],[[8,0,8],[0,2,2]])
        self.assertEqual(len(set(s["cik"] for s in d["signals"])),443)
        self.assertEqual(len(d["reviews"]),59)
        self.assertEqual(sum("usd" in r for r in d["reviews"]),5)
        self.assertTrue(all("usd" not in r for r in d["reviews"] if r["status"]!="Separate line"))
        self.assertEqual(len(x.LOOKUP),len(x.TAGS))

    def test_instant_flow_and_duration(self):
        r=dict(filing(),fp="Q2",facts={"cfo:2":[["500","tag"]],"cash:1":[["45","tag"]],
                    "due:0":[["10","a"],["11","b"]],"eps:1":[["1.01","a"]]})
        c=x.compact(r)
        self.assertEqual(c["cfoYtd"],500)
        self.assertEqual(x.number(r,"eps",1),Decimal("1.01"))
        for key in ("cash","due","cfo"):
            self.assertNotIn(key,c)
        self.assertIsNone(x.metrics(c)["cashCoverage"])

    def test_followup(self):
        a=filing()
        b=dict(a,end="20130630",acc="b",fp="Q2",accepted="2013-08-13",cfo=0)
        self.assertEqual(x.screen([a,a])[0],[])
        self.assertFalse(x.screen([b,a])[0][0]["positive"])
        for other in [[b,b],[dict(b,accepted=a["accepted"])],[dict(b,fy="2014")],
                      [dict(b,end="20130731")],[dict(b,fp="Q3")],[]]:
            self.assertIsNone(x.screen([a,*other])[0][0]["positive"])
        self.assertEqual(x.screen([dict(a,cik=27904)])[0],[])

    def test_metrics(self):
        self.assertIsNone(x.ratio(0,0))
        self.assertEqual(x.ratio(10,3),"3.333333")
        self.assertEqual(x.metrics(dict(cfo=-10,capex=3))["freeCash"],-13)
        self.assertIsNone(x.metrics(dict(cfo=-10,capex=-3))["freeCash"])

    def test_cache_rejection(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/x.lab.KEYS[0]).write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError,"Cache mismatch"):
                x.cache_files(p,None,x.release())
            with self.assertRaisesRegex(ValueError,"Reserved"):
                x.extract(p,"2016q1")

    def test_untrusted_proposals(self):
        from xray_lab import score
        self.assertEqual(score({},{"usd":0}),"UNSUPPORTED")
        self.assertEqual(score({},{"usd":None}),"WITHHELD")
        self.assertEqual(score({"usd":5},{"usd":None}),"ABSTAIN")
        self.assertEqual(score({"usd":5},{"usd":5}),"MATCH")
        for item in ({"usd":True},{"usd":"5"},{"usd":-1},{"usd":1,"action":"x"},[]):
            self.assertEqual(score({},item),"ERROR")
