import sqlite3
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path

import coverage_lab as lab


class CoverageTests(unittest.TestCase):
    def test_previous_results(self):
        data=lab.release()
        self.assertFalse(data["tradeEligible"])
        a,b,c,d=data["studies"]
        self.assertEqual(lab.design([],"A")["groups"],a["groups"])
        self.assertEqual([x["n"] for x in a["stages"]],
                         [9062,6859,6834,5645,1615,263,248,79,79,60,56,42])
        self.assertEqual([(len(x["signals"]),sum(g["observed"] for g in x["groups"]))
                          for x in (a,b,c,d)],[(42,34),(50,42),(67,56),(74,69)])
        for study in (a,b,c,d):
            rows=study["signals"]
            self.assertEqual(len({r["cik"] for r in rows}),len(rows))
            self.assertTrue(all(r["end"]<"2014" for r in rows))
            if study!=d:
                self.assertFalse(any(r["proxySignal"] or r["proxyOutcome"] for r in rows))
        self.assertFalse(data["security"]["continuous"])
        self.assertIsNone(data["security"]["finalValue"])
        self.assertEqual(len(data["sources"]),20)

    def test_matching(self):
        def report(end,cfo,acc):
            return dict(cik=111,end=end,name="Test",acc=acc,accepted=end,form="10-K",
                        values=dict(cfo=[cfo],due=[1],issued=[3],paid=[3]),conflicts=[])
        a=report("2011-12-30",-10,"a")
        b=report("2013-01-04",15,"b")
        self.assertTrue(lab.design([a,b],"C")["signals"][0]["positive"])
        self.assertEqual(lab.design([a,b],"B")["signals"],[])
        c=report("2012-12-30",0,"c")
        self.assertIsNone(lab.design([a,b,c],"C")["signals"][0]["positive"])
        del b["values"]["cfo"]
        b["values"]["continuing"]=[10]
        self.assertIsNone(lab.design([a,b],"C")["signals"][0]["positive"])
        self.assertTrue(lab.design([a,b],"D")["signals"][0]["proxyOutcome"])
        b["conflicts"]=["cfo"]
        self.assertIsNone(lab.design([a,b],"D")["signals"][0]["positive"])
        self.assertEqual(lab.annual([a,a,b]),[b])

    def test_context_and_duplicate_control(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            acc="0000000001-12-000001"
            with zipfile.ZipFile(p/"2012q1.zip","w") as z:
                z.writestr("sub.txt","adsh\tcik\tname\tsic\tcountryba\tform\tperiod\tfiled\taccepted\n"+
                           acc+"\t1\tTest\t3000\tUS\t10-K\t20111231\t20120201\t2012-02-01\n")
                z.writestr("num.txt","adsh tag version ddate qtrs uom segments coreg value\n"+
                           "".join(f"{acc}\tLongTermDebtCurrent\tus-gaap/2011\t20111231\t0\tUSD\t\t\t{v}\n" for v in (3,4))+
                           f"{acc}\tAssets\tus-gaap/2011\t20111231\t0\tUSD\tsegment\t\t123\n")
            r=lab.extract(p,"2012q1")[0]
            self.assertEqual(r["conflicts"],["due"])
            self.assertEqual(r["values"],{})
            with self.assertRaises(ValueError):
                lab.extract(p,"2016q1")

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"lab.sqlite"
            data=lab.release()
            lab.create(path,[],data)
            with self.assertRaises(FileExistsError):
                lab.create(path,[],data)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone(),(6,))
                self.assertEqual(db.execute("SELECT sum(continuous) FROM security_event").fetchone(),(0,))
