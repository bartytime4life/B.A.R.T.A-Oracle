from io import BytesIO
import tempfile
import unittest
import chronology as c
import chronology_fetch as fetch
import filing_review


def q(year,cik=1,cfo=-1,cash=20):
    return dict(acc=str(cik)+"-"+str(year),accepted=f"{year}-05-09 14:00:00",period=f"{year}-03-31",
                fy=str(year),fp="Q1",form="10-Q",sic=3400,cik=cik,name="Fixture",package=str(year)+"q2",
                cfo=cfo,cash=cash,assets=100,capex=1,income=None)


class Chronology(unittest.TestCase):
    def test_reproduce_later_exclusion(self):
        a=[q(2011),q(2011,3)]
        b=[q(2012),q(2012,3,2)]
        eligible={r["cik"] for r in c.roster(b) if r["reason"]=="first"}
        biased=[r["cfo"]>0 for r in b if r["cik"] not in eligible]
        self.assertEqual(biased,[True])
        roster=c.roster(a+b)
        self.assertEqual(roster[:2],c.roster(a))
        self.assertEqual([c.label(r,b,"2014")["y"] for r in roster[:2]],[0,1])

    def test_append(self):
        a=q(2014,2)
        m=c.release()["study"]["model"]
        old=c.roster([a])[0]
        for field in ("bankruptcy","revision","delisting","acquisition","futureIndex","ticker","laterCorrection","economicRevision"):
            z=dict(a,**{field:True})
            new=c.roster([z,dict(q(2015,2),name="Renamed",cash=9999)])[0]
            self.assertEqual(old,new)
            self.assertNotIn(field,new)
            self.assertEqual(c.tr.predict(m,old["values"]),c.tr.predict(m,new["values"]))
        self.assertFalse(old["train"])

    def test_boundaries(self):
        for bad in (dict(q(2011),form="10-Q/A"),dict(q(2011),period="2014-01-01"),q(2016)):
            with self.assertRaises(ValueError):
                c.feature(bad,"2015")
        with self.assertRaises(ValueError):
            c.roster([],cut="2016")
        with self.assertRaises(ValueError):
            c.asof(None,"2016-01-01")
        x=c.roster([q(2012)])[0]
        with self.assertRaises(ValueError):
            c.label(x,[],"2015")
        self.assertIsNone(c.label(x,[dict(q(2013),accepted="2014-01-01")],"2014")["y"])

    def test_missing_and_ties(self):
        a=q(2010,cash=None)
        ledger=c.roster([a,q(2011),q(2012)])
        self.assertEqual([r["reason"] for r in ledger],["first","inside cooldown","spaced repeat"])
        self.assertIsNone(ledger[0]["values"][0])
        self.assertEqual(c.label(ledger[0],[q(2011,cfo=None)],"2014")["status"],"unresolved cash flow")
        self.assertEqual(c.label(ledger[0],[q(2011),q(2011)],"2014")["status"],"ambiguous")
        self.assertEqual(c.roster([a,dict(a,acc="other")])[0]["reason"],"simultaneous tie")
        with self.assertRaises(ValueError):
            c.roster([a,a])

    def test_replay(self):
        r=c.release()
        self.assertEqual(len({x[0] for x in r["records"]}),1574)
        self.assertFalse(r["tradeEligible"])
        self.assertEqual(r["study"]["status"]["positive"],235)
        self.assertEqual(r["study"]["groups"]["first"]["y"]["unknown"],461)
        self.assertEqual(r["study"]["primary"]["scores"]["forward"]["matrix"],[0,0,78,299])
        self.assertAlmostEqual(r["study"]["same159"]["scores"]["expanded"]["brier"],
                         c.pop.release()["experiment"]["paired"]["expanded"]["brier"])
        self.assertTrue(r["study"]["missingDelta"][0]<0<r["study"]["missingDelta"][1])
        self.assertEqual(set(x[2] for x in r["records"] if x[16]=="Form 15 or 25"),
                         set(x["signal"] for x in filing_review.receipts()))

    def test_resume_and_drift(self):
        class Reply(BytesIO):
            def geturl(self):
                return c.pop.SEC+"test"
        with tempfile.TemporaryDirectory() as t:
            folder=c.Path(t)
            def load(request,timeout):
                return Reply(b"fixture")
            item=dict(sha256=c.digest(b"fixture"),url=c.pop.SEC+"test")
            self.assertTrue(fetch.obtain(folder,"x",item,"me@example.org",load))
            self.assertFalse(fetch.obtain(folder,"x",item,"",None))
            with self.assertRaises(ValueError):
                fetch.obtain(folder,"y",dict(item,sha256="bad"),"me@example.org",load)
            self.assertFalse((folder/"y").exists())
            self.assertEqual((folder/"y.partial").read_bytes(),b"fixture")
