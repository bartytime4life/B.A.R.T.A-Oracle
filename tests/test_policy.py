import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import policy


class PolicyTests(unittest.TestCase):
    def test_board(self):
        d = policy.release()
        self.assertFalse(d["tradeEligible"])
        self.assertEqual(len(d["events"]),214)
        self.assertEqual(sum(bool(e[2]) for e in d["events"]),157)
        self.assertEqual(sum(bool(e[4]) for e in d["events"]),177)
        self.assertEqual(len(d["targets"]),61)
        self.assertEqual(d["targets"][-2:], [["2008-12-16",0,25],["2015-12-17",25,50]])
        self.assertEqual(d["events"][-1][2],"2015-12-16")
        self.assertIsNone(d["events"][-1][4])
        self.assertEqual(next(r[2] for r in d["events"] if r[0]=="2008-01-21"),"2008-01-22")
        for e in d["events"]:
            self.assertTrue(all(e[0]<=v<"2016" for v in (e[2],e[4]) if v))

    def test_population(self):
        d = policy.release()
        keys = [(r["code"],int(r["end"][:4])) for r in d["schedules"]]
        keys.extend((k,y) for k,y,_ in d["excluded"])
        self.assertCountEqual(keys,[(k,y) for k in policy.ISSUERS for y in range(2011,2015)])
        self.assertEqual(len(d["schedules"]),23)
        for r in d["schedules"]:
            self.assertEqual(len(r["usd"]),6)
            self.assertIn(r["accession"].replace("-",""),r["url"])
            self.assertTrue(r["end"] < r["accepted"] < "2016")
            self.assertTrue(all(type(v) is int and v>=0 for v in r["usd"]))

    def test_rollover(self):
        self.assertEqual(policy.stress(1111000000,100,100,100)["annualDeltaCents"],2222000000)
        self.assertEqual(policy.stress(1000000,100,200,50),
                         dict(fundedCents=50000000,gapCents=50000000,annualDeltaCents=1500000))
        self.assertEqual(policy.stress(1000,500,500,0)["gapCents"],100000)
        self.assertEqual(policy.stress(50,-1,0,100)["annualDeltaCents"],-1)
        for args in [(None,0,0,0),(100,False,0,50),(-1,0,0,0),(0,1001,0,0),(0,0,0,101)]:
            with self.assertRaises(ValueError):
                policy.stress(*args)

    def test_wrong_table(self):
        for raw in (b"11 2 3 4 5 6", b"1 2 3 4 6 5"):
            with self.assertRaises(ValueError):
                policy.match_table(raw,"DAL",[v*1000000 for v in range(1,7)])

    def test_database(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/"research.sqlite"
            policy.create(path)
            with self.assertRaises(FileExistsError):
                policy.create(path)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone(),(3,))
                self.assertEqual(db.execute("SELECT count(*) FROM principal").fetchone(),(23,))
                self.assertEqual(db.execute("SELECT count(*) FROM policy_target p JOIN fomc f USING(statement_day)").fetchone(),(61,))
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(),("ok",))
