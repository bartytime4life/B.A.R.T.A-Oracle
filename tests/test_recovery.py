from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

import recovery


class RecoveryTests(unittest.TestCase):
    def test_snapshot(self):
        data=recovery.dashboard()
        self.assertFalse(data["tradeEligible"])
        self.assertEqual([(r["yes"]["observed"],r["no"]["observed"]) for r in data["supplement"]],[(22,10),(4,3)])
        self.assertEqual((data["entities"],data["reports"]),(2916,9062))
        self.assertEqual(len({x["cik"] for x in data["signals"]}),42)
        self.assertEqual([(g["yes"]["positive"],g["yes"]["observed"],g["no"]["positive"],g["no"]["observed"])
                          for g in data["groups"]],[(8,21,4,9),(8,24,3,5),(0,1,1,3),(1,4,0,0)])
        self.assertTrue(all(x["year"]<2014 and x["cik"] not in recovery.PRIOR for x in data["signals"]))
        self.assertEqual(data["groups"][2]["yes"]["bounds"],[0,0.833333])

    def test_selection_before_matching(self):
        def row(y,cfo=-10,raised=10):
            return [1,y,"Issuer",1200,str(y),"",str(y+1),cfo,1,raised,10,None]
        a=row(2010)
        b=row(2012)
        result=recovery.select([b,row(2013,4),a])
        self.assertEqual(len(result),1)
        self.assertIsNone(result[0]["positive"])
        self.assertIsNone(result[0]["liquid"])
        self.assertTrue(result[0]["funded"])
        self.assertEqual(recovery.select([row(2010,raised=None)]),[])
        self.assertFalse(recovery.select([a,row(2011,0)])[0]["positive"])
        with self.assertRaises(ValueError):
            recovery.select([a,a])

    def test_disclosures(self):
        events=recovery.dashboard()["events"]
        self.assertEqual(len(events),17)
        self.assertTrue(all(x["day"]<=x["available"]<"2016" and x["available"]>=x["filed"] for x in events))
        self.assertEqual(next(x["available"] for x in events if x["name"]=="JetBlue"),"2014-02-19")
        self.assertEqual([x["state"] for x in events if x["name"]=="YRC" and x["available"]<="2014-02-13"],
                         ["Proposed","Equity exchange","Closed"])
        self.assertEqual(sum(x["subject"]!=x["cik"] for x in events),1)

    def test_independent_sql(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"recovery.sqlite"
            recovery.create(p)
            with self.assertRaises(FileExistsError):
                recovery.create(p)
            with closing(sqlite3.connect(p)) as db:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(),("ok",))
                self.assertEqual(db.execute("PRAGMA user_version").fetchone(),(5,))
                rows=db.execute("""
                WITH firsts AS (
                  SELECT cik, min(fy) AS fy FROM annual_fact
                  WHERE fy<2014 AND cfo<0 AND due>0 AND raised>=0 AND paid>0
                  AND cik NOT IN (SELECT DISTINCT cik FROM principal)
                  GROUP BY cik)
                SELECT a.cik,a.fy,a.raised>=a.paid,
                  CASE WHEN a.cash>=0 THEN a.cash>=a.due END,b.cfo>0,b.accession,b.cfo
                FROM firsts JOIN annual_fact a USING(cik,fy)
                LEFT JOIN annual_fact b ON a.cik=b.cik AND a.fy+1=b.fy
                ORDER BY a.cik""").fetchall()
                self.assertEqual(rows,db.execute("SELECT * FROM recovery_sample ORDER BY cik").fetchall())
