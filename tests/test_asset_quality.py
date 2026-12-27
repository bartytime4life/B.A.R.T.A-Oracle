import unittest
from unittest.mock import patch

import asset_quality as q


class Quality(unittest.TestCase):
    def setUp(self):
        self.data=q.release()
        self.rows=self.data["rows"]

    def test_release(self):
        self.assertIs(self.data["tradeEligible"],False)
        self.assertEqual(49,len({r["report"]["accession"] for r in self.rows}))
        self.assertEqual(8,len({r["cik"] for r in self.rows}))
        with patch.object(q,"PIN","changed"),self.assertRaises(ValueError):
            q.release()

    def test_coverage(self):
        self.assertEqual(dict(tp=3,fn=0,fp=18,tn=17,censored=2,missing=9),self.data["scores"]["late"])
        for score in self.data["scores"].values():
            self.assertEqual(sum(score.values()),49)
        for score in self.data["matched"].values():
            self.assertEqual(score["fp"]+score["tn"],22)
            self.assertEqual(score["missing"],0)
            self.assertEqual(score["censored"],2)

    def test_mixed_cases(self):
        fin=next(r for r in self.rows if r["name"]=="FINOVA" and r["label"]=="Chapter 11")
        self.assertEqual(fin["loss"],[48,60])
        self.assertEqual(fin["late"],[220,200])
        self.assertEqual(q.evaluate([fin])["both"]["fn"],1)
        self.assertEqual(q.evaluate([fin])["late"]["tp"],1)

    def test_boundaries(self):
        row=dict(label="No observed filing",loss=[9,-1],late=[120,110])
        self.assertEqual(q.evaluate([row])["both10"]["fp"],1)
        self.assertEqual(q.evaluate([dict(row,loss=[8,-1])])["both10"]["tn"],1)
        self.assertEqual(q.evaluate([dict(row,loss=None)])["both10"]["missing"],1)
        self.assertEqual(q.evaluate([dict(row,label="Acquisition")])["both10"]["censored"],1)
        self.assertEqual(q.evaluate([dict(row,loss=[9,9])])["both"]["tn"],1)
        with self.assertRaises(ValueError):
            q.evaluate([dict(row,label="unknown")])

    def test_source_integrity(self):
        self.assertEqual(q.bp(["-.01",".00"]),[-1,0])
        with self.assertRaises(ValueError):
            q.bp([".001","0"])
        with self.assertRaises(ValueError):
            q.indicators("no evidence","DVI",{"filed":"2002-10-15"})
