import unittest
import ghost as g
import check_public as audit


class GhostTests(unittest.TestCase):
    def test_baseline(self):
        d=g.release()
        self.assertFalse(d["tradeEligible"])
        cases=d["cases"]
        self.assertEqual({q["signal"] for q in cases},{r[2] for r in g.cr.release()["records"] if r[12] is None})
        self.assertEqual(len({q["cik"] for q in cases}),461)
        self.assertEqual(sum(bool(q["outcome"]) for q in cases),28)
        self.assertEqual(sum(q["outcome"]["y"] for q in cases if q["outcome"]),6)
        self.assertEqual(sum(len(q["docs"]) for q in cases),370)
        self.assertEqual(sum(v["n"] for v in d["stats"]["groups"].values()),461)
        for q in cases:
            if q["outcome"]:
                self.assertLess(q["outcome"]["accepted"],"2014" if q["train"] else "2016")
                self.assertEqual(q["outcome"]["y"],int(q["outcome"]["usd"]>0))

    def test_no_substitution(self):
        case={"status":"no matching quarter"}
        a=dict(acc="a",form="10-Q",quarter="Q1",accepted="2013",value=dict(usd=5))
        self.assertIsNone(g.resolve(case,[dict(a,form="8-K")]))
        self.assertIsNone(g.resolve(case,[a,a]))
        self.assertIsNone(g.resolve(dict(status="fiscal mismatch"),[a]))
        self.assertEqual(g.resolve(case,[a,dict(a,quarter="Q2")])["y"],1)

    def test_scope_and_period(self):
        case=dict(fy="2011",period="2011-03-31")
        fact=["2012-01-01",1000,"-3","c","taxonomy"]
        doc=dict(fp="Q1",fy="2012",end="2012-03-31",facts=dict(cfo=[fact]))
        proof=dict(displayed=1,scale=1000,end=doc["end"])
        self.assertEqual(g.valid_amount(case,doc,proof)["usd"],1000)
        for bad in [dict(doc,fy="2013"),dict(doc,end="2012-04-30"),dict(doc,facts=dict(cfo=[fact,fact[:1]+[-1]+fact[2:]]))]:
            with self.assertRaises(ValueError):
                g.valid_amount(case,bad,proof)
        with self.assertRaises(ValueError):
            g.valid_amount(case,doc,dict(proof,displayed=-1))

    def test_sign(self):
        raw=b"<table><tr><td>Net cash used in operating activities</td><td>(3,000)</td></tr></table>"
        p=dict(table=1,row=1,column=1,displayed=-3000,scale=1)
        self.assertEqual(g.statement(raw,p),-3000)
        with self.assertRaises(ValueError):
            g.statement(raw,dict(p,displayed=3000))

    def test_preexisting(self):
        dynegy=next(x for x in g.release()["cases"] if x["cik"]==1105055)
        self.assertLess(dynegy["event"]["eventDate"],dynegy["accepted"])
        self.assertEqual(dynegy["event"]["kind"],"Pre-existing Chapter 11")
        self.assertIsNone(dynegy["outcome"])

    def test_terms(self):
        self.assertIsNone(g.shares(None,1))
        self.assertEqual(g.shares(345,101),34845)
        for x in [True,-1,1.5,10**9+1]:
            with self.assertRaises(ValueError):
                g.shares(345,x)

    def test_public_boundary(self):
        for path in ("archive.sqlite","key.pem",".private/data","raw/filing.txt",".env"):
            with self.assertRaises(ValueError):
                audit.scan(path,b"synthetic")
        with self.assertRaises(ValueError):
            audit.scan("test",b"fixture"+b"@" + b"example.org")

    def test_reference(self):
        stats=g.release()["stats"]
        self.assertAlmostEqual(stats["original"]["scores"]["frozen"]["brier"],g.cr.release()["study"]["primary"]["scores"]["forward"]["brier"])
        self.assertEqual(stats["expanded"]["scores"]["forward"]["matrix"],[0,0,81,305])
        lo,hi=stats["expanded"]["contrast"]["interval"]
        self.assertTrue(lo<0<hi)
