import unittest
from unittest.mock import patch
from datetime import date

import liquidity as l


class TestLiquidity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=l.release()
        cls.rows={r["key"]:r for r in cls.data["rows"]}

    def test_coverage(self):
        self.assertEqual(74,len(self.rows))
        self.assertNotIn("PTRA2020",self.rows)
        self.assertFalse(self.data["tradeEligible"])
        self.assertEqual(36,len(self.data["lenders"]))
        self.assertEqual(12,len({r["cik"] for r in self.rows.values()}))
        for r in self.rows.values():
            self.assertLess(r["report"]["period"],r["report"]["filed"])
            self.assertEqual(len(r["schedule"]),6)
            self.assertIn(str(r["cik"]),r["report"]["url"])

    def test_refusal(self):
        with patch.object(l,"PIN","changed"), self.assertRaises(ValueError):
            l.release()
        self.assertIsNone(l.signals(self.rows["PTRA2022"])["combined"])
        self.assertIsNone(l.target(dict(self.rows["DAL2020"],through="2021-03-01"),365))
        self.assertIsNone(l.matrix([(None,True)])["recall"])

    def test_accession_filter(self):
        x=self.rows["YELL2022"]["report"]
        item=dict(accn=x["accession"],end=x["period"],form="10-K",val=100)
        data={l.STOCK["cash"]:{"units":{"USD":[item,dict(item,accn="later",val=99)]}}}
        self.assertEqual(l.extract(data,x)["cash"],100)
        data[l.STOCK["cash"]]["units"]["USD"].append(item)
        with self.assertRaises(ValueError):
            l.extract(data,x)

    def test_disclosures(self):
        self.assertEqual(self.rows["YELL2022"]["facility"],6700000)
        self.assertEqual(self.rows["HTZ2019"]["facility"],526000000)
        self.assertEqual(self.rows["SAVE2023"]["restricted"],119400000)
        self.assertEqual(self.rows["YELL2022"]["schedule"],[71800000,1299200000,4100000,600000,0,199000000])
        self.assertEqual(l.lag(self.rows["SAVE2023"]),283)
        self.assertFalse(l.target(self.rows["HTZ2019"],86))
        self.assertTrue(l.target(self.rows["HTZ2019"],87))

    def test_independent_tally(self):
        complete=[r for r in self.rows.values() if None not in
                  (r["cash"],r["prior"]["cash"],r["cfo"],*r["schedule"][:2])]
        self.assertEqual(len(complete),34)
        fired=[r for r in complete if r["cash"]<min(r["prior"]["cash"],sum(r["schedule"][:2]))]
        self.assertEqual(len(fired),8)
        self.assertEqual({r["key"] for r in fired if r["event"]},{"HTZ2019","YELL2022","SAVE2023"})
        self.assertEqual(self.data["test"]["matched"]["combined"]["fp"],5)
        self.assertEqual(self.data["lenderTest"],l.lender_test(self.data["lenders"]))
        self.assertEqual(self.data["lenderTest"]["matched"]["both"]["fn"],2)

    def test_validation(self):
        self.assertEqual(l.evaluate(list(self.rows.values())),self.data["test"])
        for p in self.data["test"]["model"]["folds"]:
            test=self.rows[p["key"]]
            for key in p["train"]:
                train=self.rows[key]
                self.assertNotEqual(train["cik"],test["cik"])
                self.assertGreater((date.fromisoformat(test["report"]["filed"])-
                    date.fromisoformat(train["report"]["filed"])).days,395)
            self.assertTrue(0<p["ridge"]<1)

    def test_postpetition_isolation(self):
        for k in ("SAVE2023","YELL2022","HTZ2019","PTRA2022"):
            r=self.rows[k]
            self.assertGreater(r["event"]["subsequent"]["filed"],r["event"]["filed"])
            self.assertEqual(l.signals(r),l.signals(dict(r,event=None)))
