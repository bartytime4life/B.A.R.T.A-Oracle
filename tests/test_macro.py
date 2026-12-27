from datetime import datetime,timedelta
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
import unittest

import economic
import macro as m


class MacroTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db=sqlite3.connect(":memory:")
        cls.addClassCleanup(cls.db.close)
        economic.populate(cls.db)
        m.extend(cls.db)
        cls.data=m.release()

    def test_precision(self):
        for text,scale,value in [("-.1",10,-1),("10.551",1000,10551),("0.08",100,8)]:
            self.assertEqual(m.scaled(text,scale),value)
        for bad in ["1.245","NaN","1e1","","2,000"]:
            with self.assertRaises(ValueError):
                m.scaled(bad,100)
        self.assertEqual(m.shift("2000-01",-1),"1999-12")

    def test_clock(self):
        q=m.query
        t=datetime.fromisoformat("2015-02-26T08:30:00-05:00")
        self.assertEqual(q(self.db,"CPI-ALL-M",t-timedelta(seconds=1))[-1]["value"],"-0.4")
        self.assertEqual(q(self.db,"CPI-ALL-M",t)[-2]["value"],"-0.3")
        self.assertEqual(q(self.db,"CPI-ALL-M",t,"original")[-2]["value"],"-0.4")
        self.assertEqual(q(self.db,"CPI-CORE-M",t,recorded=t),[])
        for key in ["CPIAUCNS","DFII5","UST-10Y","FEDFUNDS","unknown"]:
            with self.assertRaises(ValueError):
                q(self.db,key,t)
        with self.assertRaises(ValueError):
            q(self.db,"CPI-ALL-M",datetime.fromisoformat("2016-01-01T00:00Z"))

    def test_coverage(self):
        d=self.data
        self.assertEqual(len(d["cpi"]),258)
        self.assertEqual(sum(r[0]>="2008-01" for r in d["cpi"]),95)
        blocked={k for k,r in d["sources"].items() if "excluded" in r}
        self.assertEqual(len(blocked),5)
        self.assertFalse(blocked.intersection(r[2] for r in d["cpi"]))
        self.assertFalse(d["tradeEligible"])
        self.assertEqual(self.db.execute("SELECT count(*) FROM dated").fetchone()[0],82799)
        self.assertEqual(self.db.execute("SELECT max(period) FROM dated").fetchone()[0],"2015-12-31")
        self.assertIsNone(self.db.execute("SELECT value FROM dated WHERE period='2004-01-02' AND series='UST-30Y'").fetchone())
        self.assertEqual(economic.study(self.db)["complete"],253)
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO dated VALUES ('CPI-ALL-M','2002-01',0,'us')")
        self.db.rollback()

    def test_sql_counts(self):
        counts=m.summary(self.data)
        for term in ("2Y","3M"):
            result=self.db.execute("""SELECT count(*),sum(a.value<b.value)
                FROM dated a JOIN dated b USING(period)
                WHERE a.series='UST-10Y' AND b.series=?""",("UST-"+term,)).fetchone()
            self.assertEqual(list(result),counts[term])
        for series in m.SIDS[:2]:
            result=self.db.execute("""SELECT count(*),sum(a.value<>b.value)
                FROM vintage a JOIN intervals b USING(series,period)
                WHERE a.series=? AND a.stage=1 AND b.stage>1
                AND b.superseded_by_next_verified IS NULL""",(series,)).fetchone()
            self.assertEqual(list(result),counts[series])
        self.assertEqual(counts,{"CPI-ALL-M":[257,60],"CPI-CORE-M":[257,20],"2Y":[6506,508],"3M":[6503,384]})

    def test_copy_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            old=Path(tmp)/"old"
            new=Path(tmp)/"new"
            economic.create(old)
            saved=old.read_bytes()
            m.create(new,old)
            self.assertEqual(old.read_bytes(),saved)
            with closing(sqlite3.connect(new)) as fresh:
                self.assertEqual(fresh.execute("PRAGMA user_version").fetchone()[0],2)
                self.assertEqual(fresh.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            with self.assertRaises(FileExistsError):
                m.create(old)
            with closing(sqlite3.connect(old)) as modified:
                modified.execute("DELETE FROM vintage")
                modified.commit()
            with self.assertRaises(ValueError):
                m.create(Path(tmp)/"failed",old)
            self.assertFalse((Path(tmp)/"failed").exists())

    def test_source_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            (path/"us").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"Archive changed"):
                m.rebuild(path,{"us":self.data["sources"]["us"]})
