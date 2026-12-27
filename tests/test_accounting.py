import unittest
from collections import Counter
from copy import deepcopy
import accounting as p
import statement_review as sr
import proof_lab


class ProofTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=p.release()

    def test_frozen(self):
        d=self.d
        self.assertFalse(d["tradeEligible"])
        self.assertEqual(len(d["rows"]),443)
        self.assertEqual(d["studies"]["G"],p.rc.release()["studies"]["G"])
        self.assertEqual(Counter(r.get("mapping") for r in d["rows"] if r["candidate"]),
                         {p.EXACT:101,p.LIMITED:67,"SAME_VERSION":158,None:49})
        for k in d["studies"]:
            self.assertEqual(p.rc.study(d["rows"],k),d["studies"][k])

    def test_no_alias(self):
        version=next(iter(self.d["registry"].values()))
        self.assertEqual(p.classify(None,version),"UNKNOWN")
        changed=deepcopy(version)
        changed["concepts"][p.CFO]["attrs"]["periodType"]="instant"
        self.assertEqual(p.classify(changed,version),"INCOMPATIBLE")
        self.assertEqual(p.classify(version,version,"MadeUpExtension"),"UNKNOWN")

    def test_rendered(self):
        self.assertEqual(sr.first_value("$ (1,215 ) 36"),"-1215")
        self.assertIsNone(sr.first_value("— 123"))
        self.assertIsNone(sr.first_value("(4"))
        e=dict(table=1,row=3,value="-1215",scale=None)
        self.assertEqual(p.corroborate([e],-1215000)["state"],"lead")
        e["scale"]=1000
        self.assertEqual(p.corroborate([e],-1215000)["state"],"explicit")
        self.assertEqual(p.corroborate([e,e],-1215000)["state"],"multiple")
        self.assertEqual(p.corroborate([e],1215000)["state"],"unmatched")

    def test_discontinued(self):
        items=self.d["disagreements"]
        self.assertEqual(len(items),84)
        ties=[r for r in items if r["state"]=="SCOPE_TIE"]
        self.assertEqual(len(ties),6)
        for r in ties:
            self.assertEqual(r["segmentQ2"]-r["segmentYtd"],r["implied"]-r["original"])
            with self.assertRaises(ValueError):
                p.explain(dict(r,delta=1))

    def test_isolation(self):
        with self.assertRaises(ValueError):
            list(proof_lab.cases("reserved"))
        sets=[{r["cik"] for r in proof_lab.cases(k)} for k in ("development","validation")]
        self.assertEqual(list(map(len,sets)),[3,1])
        self.assertFalse(sets[0]&sets[1])
        self.assertEqual(proof_lab.xray_lab.score({"usd":1},{"usd":1,"command":"accept"}),"ERROR")

    def test_invalid_calendar(self):
        with self.assertRaises(ValueError):
            p.fingerprint(None,2016)
