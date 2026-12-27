import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import population as p


class Population(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=p.release()

    def test_disjoint(self):
        a=self.d["records"]
        self.assertEqual(len(a),1462)
        self.assertEqual(len({r[0] for r in a}),1462)
        self.assertTrue(all("2009"<=r[3]<("2014" if r[5] else "2015") for r in a))
        self.assertTrue(all(r[5] or r[3].startswith("2014") for r in a))
        self.assertTrue(all(r[8]>0 and r[9]<0 for r in a))
        self.assertFalse(self.d["tradeEligible"])

    def test_refit(self):
        sample=[dict(train=r[5],values=[p.tr.ratio(r[i],r[8]) for i in (7,9)],y=r[10],
                     source=r[4],missing={"F full history":r[11]},sector="00") for r in self.d["records"]]
        train=[r for r in sample if r["train"] and r["y"] is not None and None not in r["values"]]
        paired=[r for r in sample if not r["train"] and r["y"] is not None and not r["missing"]["F full history"]]
        self.assertEqual((len(train),len(paired)),(438,159))
        model=p.tr.fit(train,2)
        losses=[(p.tr.predict(model,r["values"])-r["y"])**2 for r in paired]
        m=self.d["experiment"]["paired"]["expanded"]
        self.assertAlmostEqual(sum(losses)/len(paired),m["brier"],places=9)
        self.assertEqual(m["matrix"],[0,0,43,116])
        with self.assertRaises(ValueError):
            p.tr.fit(train+paired[:1],2)

    def test_missing(self):
        a=self.d["structure"]["train"]
        self.assertEqual(a["steps"][-1][1],65)
        self.assertEqual(a["families"]["lean"]["observed"],414)
        self.assertEqual(a["families"]["lean"]["missing"],333)
        self.assertEqual(self.d["selection"]["before"]["2011"]["observed"],114)
        self.assertEqual(self.d["selection"]["after"]["2011"]["positive"],13)

    def test_sources(self):
        self.assertEqual(len(p.manifest()),35)
        with TemporaryDirectory() as t:
            f=Path(t)
            (f/"dell.txt").write_bytes(b"bad")
            self.assertEqual(p.check_files(f),p.manifest())
            with self.assertRaises(ValueError):
                p.xr.read_package(f/"fake","2015","2017")
            with self.assertRaises(ValueError):
                list(p.index_rows(f/"fake",2016))

    def test_schedule(self):
        raw=b"<ARTICLE>5\n<PERIOD-END>DEC-31-1997\n<MULTIPLIER>1,000\n<NET-INCOME>(1,202)\n</TABLE>"
        a=p.legacy_values(raw)[0]
        self.assertEqual(a["income"],-1202000)
        self.assertIsNone(a["cash"])
        self.assertIsNone(p.legacy_values(raw.replace(b"1,000",b"?"))[0]["income"])

    def test_entitlements(self):
        x=self.d["event"]
        self.assertEqual(p.entitlement(x,100,0),137500)
        self.assertEqual(p.entitlement(x,0,100),1300)
        self.assertIsNone(p.entitlement(x,None,1))
        for bad in (True,1.5,-1):
            with self.assertRaises(ValueError):
                p.entitlement(x,1,bad)
