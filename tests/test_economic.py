from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
import tempfile
import unittest
import economic as e


class EconomicHistory(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        e.populate(self.db)

    def test_inventory_and_continuity(self):
        d=e.release()
        self.assertFalse(d["tradeEligible"])
        self.assertEqual(len(d["rows"]),774)
        self.assertEqual(len(d["issues"]),9)
        self.assertEqual(sum(r[0]>="2008-01" for r in d["rows"]),279)
        self.assertEqual(len(set((r[0],r[1]) for r in d["rows"]+d["issues"])),783)
        self.assertEqual(e.study(self.db),dict(complete=253,windows=252,
            differences=[("2002-03",35,-53),("2002-10",-9,105)]))
        self.assertEqual(self.db.execute("SELECT count(*) FROM vintage WHERE source='12062002'").fetchone()[0],0)

    def test_each_release_boundary(self):
        seen={}
        for stamp, in self.db.execute("SELECT DISTINCT published FROM vintage ORDER BY published"):
            t=datetime.fromisoformat(stamp)
            before=e.as_of(self.db,t-timedelta(microseconds=1))
            self.assertEqual({r["period"]:r["stage"] for r in before},seen)
            for m,j in self.db.execute("SELECT period,stage FROM vintage WHERE published=?",(stamp,)):
                seen[m]=j
            after=e.as_of(self.db,t)
            self.assertEqual({r["period"]:r["stage"] for r in after},seen)
            self.assertTrue(all("superseded_by_next_verified" not in r for r in after))

    def test_two_axes(self):
        t=datetime.fromisoformat("2009-03-06T08:30:00-05:00")
        def dec(**kw):
            return next(r for r in e.as_of(self.db,t,**kw) if r["period"]=="2008-12")
        self.assertEqual(dec(mode="original")["value"],-524)
        self.assertEqual(dec()["value"],-681)
        self.assertEqual(e.as_of(self.db,t,recorded=t),[])
        self.assertEqual(dec(recorded=datetime.fromisoformat(dec()["acquired"]))["stage"],3)
        with self.assertRaises(ValueError):
            e.as_of(self.db,t,"audit")
        for s in ("2015-12-31T19:00-05:00","2009-03-06T08:30"):
            with self.assertRaises(ValueError):
                e.as_of(self.db,datetime.fromisoformat(s))

    def test_pdf_resolution_and_survey_break(self):
        t=datetime.fromisoformat("2012-12-07T13:30Z")
        self.assertEqual(e.as_of(self.db,t-timedelta(seconds=1))[-1]["period"],"2012-10")
        self.assertEqual(e.as_of(self.db,t)[-1]["value"],146)
        self.assertEqual(self.db.execute("SELECT stage,value FROM vintage WHERE period='2003-04'").fetchall(),[(1,-48)])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM vintage WHERE source IN ('07032008','01082010','12072012','02062015')").fetchone()[0],12)

    def test_no_overwrite_and_tampering(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"history.db"
            e.create(path)
            saved=path.read_bytes()
            with self.assertRaises(FileExistsError):
                e.create(path)
            self.assertEqual(saved,path.read_bytes())
            (Path(root)/"02031995.pdf").write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError,"Changed archive"):
                e.rebuild(Path(root),e.release()["sources"])
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO vintage SELECT * FROM vintage LIMIT 1")
        with self.assertRaises(ValueError):
            e.changes("Total nonfarm..... 123")

    def test_sql_replication(self):
        # Self-join three distinct months on a common release and compare against stage-one rows.
        result=self.db.execute("""
        WITH triples AS (
            SELECT a.period, a.value+b.value+c.value AS current_sum,
                   a.value+f.value+g.value AS original_sum
            FROM vintage a JOIN vintage b ON b.published=a.published AND b.stage=2
            JOIN vintage c ON c.published=a.published AND c.stage=3
            JOIN vintage f ON f.period=b.period AND f.stage=1
            JOIN vintage g ON g.period=c.period AND g.stage=1
            WHERE a.stage=1 AND b.period=strftime('%Y-%m',a.period||'-01','-1 month')
            AND c.period=strftime('%Y-%m',a.period||'-01','-2 months')
        ) SELECT count(*),sum((current_sum<0)!=(original_sum<0)) FROM triples
        """).fetchone()
        self.assertEqual(result,(252,2))
