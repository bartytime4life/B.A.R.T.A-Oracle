from collections import Counter
from contextlib import closing
from decimal import Decimal as D
from pathlib import Path
import sqlite3
import tempfile
import unittest

import rollover as lab


class Review(unittest.TestCase):
    def setUp(self):
        self.data=lab.release()
        self.rows=self.data["rows"]

    def test_coverage(self):
        self.assertEqual(Counter(r["status"] for r in self.rows),
                         {"Recovered":3,"Partial":3,"Original":23,"No long-term debt":3})
        self.assertEqual(len(set(r["accession"] for r in self.rows)),32)
        self.assertFalse(self.data["tradeEligible"])
        for r in self.rows:
            self.assertLess(r["accepted"],"2016")
            if r["pair"]:
                self.assertLess(r["filed"],str(r["year"]+1)+"-12-31")
                self.assertIsNotNone(r["flags"])
            if r["leases"]:
                self.assertEqual(sum(r["leases"]),3100000)
                self.assertIsNone(r["flags"])
        self.assertEqual(sum(bool(r["pair"]) for r in self.rows),7)

    def test_flags(self):
        self.assertEqual(lab.screen([20,10,0,0,0,70]),[True,True])
        for a in [[0]*6,[1]*5,[1]*5+[None],[-1]*6]:
            self.assertIsNone(lab.screen(a))
        with self.assertRaises(ValueError):
            lab.compare(self.rows,bp=-1)
        with self.assertRaises(ValueError):
            lab.check("Issuer 12 15","Issuer","12 14")

    def test_reconciliation(self):
        self.assertEqual([r["paid"]-r["usd"][0] for r in self.rows if "paid" in r],[930000,0,0])
        r=next(x for x in self.rows if "facilityReview" in x)
        f=r["facilityReview"]
        self.assertLess(f["event"],r["filed"])
        self.assertEqual(r["usd"][0]-f["priorABL"]-f["notes"],8600000)
        self.assertEqual(f["totalPaid2014"]-f["priorABL"]-f["notes"]-f["termDue2015"]-f["seriesAPaid"],16800000)

    def test_independent_wealth(self):
        # Dollar ledger using published levels and manually screened flags.
        for c in self.data["cases"]:
            a,b=c["annual"]
            self.assertEqual(a["warnings"],0)
            self.assertEqual(b["warnings"],3 if c["rule"]==0 else 0)
            gains=[D(end)/D(start) for start,end in [(30808,50556),(129,240),(29303,51813),(389,569)]]
            safe=(D(10000)-c["bp"])/10000
            funds=[D(2500)*x for x in gains]
            held=sum(funds)
            sold=funds[0]+3*D(2500)*safe*safe if not c["rule"] else held
            control=held/4+D(7500)*safe*safe if not c["rule"] else held
            for amount,reported in zip([held,sold,(held+sold)/2,control],b["pct"]):
                self.assertAlmostEqual(float(amount/100-100),reported,places=5)
            self.assertEqual(b["protected"],0)
        self.assertEqual(self.data["sensitivity"]["CAR"][1]["pct"][5],0)
        self.assertGreater(self.data["sensitivity"]["JBLU"][1]["pct"][5],0)

    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"test.sqlite"
            lab.create(p)
            with self.assertRaises(FileExistsError):
                lab.create(p)
            with closing(sqlite3.connect(p)) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone(),(4,))
                for name,n in [("principal_gap",9),("rollover_review",32),("capital_proxy",16)]:
                    self.assertEqual(db.execute("SELECT count(*) FROM "+name).fetchone(),(n,))
