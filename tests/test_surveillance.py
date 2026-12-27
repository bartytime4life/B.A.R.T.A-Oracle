import json
import sqlite3
import unittest
from unittest.mock import patch
import monitor
import surveillance as s


class DisclosureTests(unittest.TestCase):
    def test_receipts(self):
        rows=s.release()["records"]
        self.assertEqual(len({r["accession"] for r in rows}),148)
        self.assertEqual(sum(bool(r["counts"]) for r in rows),84)
        seen={}
        for r in rows:
            self.assertEqual(len(r["sha256"]),64)
            if r.get("previous"):
                prev=seen[r["previous"]]
                self.assertEqual((prev["form"],prev["symbol"]),(r["form"],r["symbol"]))
                self.assertLessEqual(prev["accepted"],r["accepted"])
            seen[r["accession"]]=r
        with patch.object(s,"PIN","bad"),self.assertRaises(ValueError):
            s.release()

    def test_landmark(self):
        studies=s.study()
        self.assertEqual(len(studies),6)
        self.assertEqual(studies["30"]["summary"]["dual"]["recall"],None)
        samples=studies["365"]["samples"]
        self.assertEqual(len(set(x["symbol"] for x in samples)),len(samples))
        self.assertEqual(len(samples),11)
        for k,expected in [("cashDown",(2,6,0,1)),("dual",(1,1,1,1))]:
            stats=studies["365"]["summary"][k]
            self.assertEqual(tuple(stats[j] for j in ("tp","fp","fn","missing")),expected)

    def test_negation_is_mention_only(self):
        self.assertEqual(s.terms(b"Securities and Exchange Commission "+b"  annual"*50+b" no event of default"),{"Default":1})

    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        monitor.setup(self.db)

    def sample(self,doc):
        row=dict(form=["4"],accessionNumber=["0000000001-24-000001"],reportDate=["2024-01-02"],
                 filingDate=["2024-01-03"],acceptanceDateTime=["2024-01-03T01:00:00Z"],primaryDocument=[doc])
        return json.dumps(dict(cik=716006,filings=dict(recent=row))).encode()

    def test_capture_revision_and_cutoff(self):
        def read(doc,day="04"):
            return monitor.capture(self.db,"YELL",self.sample(doc),"2024-01-"+day+"T00:00:00Z","local")["new"]
        path="xslF345X05/one.xml"
        self.assertFalse(read(path,"02"))
        self.assertTrue(read(path))
        self.assertFalse(read(path))
        self.assertTrue(read("two.xml"))
        with self.assertRaises(ValueError):
            read("xslF345X05/../one.xml")
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM queue").fetchone()[0],2)

    @patch("monitor.time.sleep")
    @patch("monitor.filings.fetch")
    @patch("monitor.SYMBOLS",("YELL",))
    def test_retry_and_cadence(self,fetch,sleep):
        fetch.side_effect=[ValueError(),self.sample("one.xml")]
        self.assertTrue(next(monitor.run(self.db))["new"])
        self.assertEqual(next(monitor.run(self.db))["reason"],"Not due")
        self.assertEqual(fetch.call_count,2)
