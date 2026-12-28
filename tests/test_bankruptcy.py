import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import bankruptcy as b
import statement16 as s


class BankruptcyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=b.release()
        cls.pool=b.unknowns()

    def test_scope(self):
        self.assertFalse(self.d["tradeEligible"])
        self.assertEqual((len(self.d["cases"]),len(self.d["linked"]),self.d["unknown"]),(12,8,405))
        rows=self.d["cases"]+self.d["linked"]
        self.assertEqual(len({r["cik"] for r in rows}),20)
        for r in rows:
            self.assertIn(r["cik"],self.pool)
            self.assertIsNone(self.pool[r["cik"]]["outcome"])
            self.assertNotIn("y",r)

    def test_sealed(self):
        for r in self.d["cases"]+self.d["linked"]:
            for key in ("signal","petition","filed"):
                self.assertLess(r.get(key,""),"2016")
        for bad in (dict(filed="2016-01-04"),dict(petition="2016-01-04",filed="2016-01-05"),
                    dict(petition="2015-12-31",filed="2015-12-30"),dict(cik=1518909),dict(registrant=False)):
            with self.assertRaises(ValueError):
                b.check(dict(self.d["cases"][0],**bad),self.pool)

    def test_timing(self):
        before={r["cik"] for r in self.d["cases"]+self.d["linked"] if r["timing"]==b.BEFORE}
        self.assertEqual(before,{821483,1014763,1065059,1105055})
        for r in self.d["cases"]+self.d["linked"]:
            self.assertEqual(r["timing"]==b.AFTER,r["petition"]>r["signal"])
        with self.assertRaises(ValueError):
            b.timing("2014-05-15","2014-05-15")

    def test_correction(self):
        row=next(r for r in self.d["linked"] if r["cik"]==57055)
        self.assertEqual((row["petition"],row["recorded"],row["timing"]),("2012-08-04","2012-08-06",b.AFTER))
        self.assertEqual(self.pool[57055]["event"]["eventDate"],"2012-08-06")
        self.assertEqual(sum("recorded" in r for r in self.d["linked"]),1)
        for bad in (dict(recorded="2012-08-05"),dict(cik=32878),dict(register="statement16.py"),dict(corrected="2012-08-06")):
            with self.assertRaises(ValueError):
                b.linked(self.pool,[dict(self.d["corrections"][0],**bad)])

    def test_changed_file(self):
        changed=copy.deepcopy(json.loads(b.FILE.read_bytes()))
        changed["cases"][0]["petition"]="2011-12-08"
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"bankruptcy.json"
            path.write_text(json.dumps(changed),encoding="utf8")
            with patch.object(b,"FILE",path),self.assertRaisesRegex(ValueError,"receipt changed"):
                b.release()

    def test_totals_unchanged(self):
        known=[r[12] for r in b.ghost.cr.release()["records"] if r[12] is not None]
        known+=[q["outcome"]["y"] for q in b.ghost.release()["cases"] if q["outcome"]]
        known+=[f["y"] for f in s.release()["facts"].values()]
        self.assertEqual((sum(known),len(known)-sum(known),self.d["unknown"]),(253,916,405))
        self.assertEqual(len(known)+self.d["unknown"],1574)


if __name__=="__main__":
    unittest.main()
