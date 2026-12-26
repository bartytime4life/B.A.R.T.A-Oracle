import io
import unittest
import tempfile
from pathlib import Path
from zipfile import ZipFile

from fx_history import compare_xml, read, extract, digest, verify, stage


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.data = read()

    def test_baseline(self):
        first = self.data["rows"][:7165]
        self.assertEqual(first[-1][0], "2026-12-24")
        self.assertEqual(digest(first), "9435fa72bdf2b4a3ecf26bcc32fffee01522d87b3f972ee631eccd8dc0fb123a")

    def test_gaps_duplicates_bad_quotes(self):
        rows = self.data["rows"]
        for changed in (rows[:8] + rows[9:], rows[:8] + rows[7:],
                        [[rows[0][0], "N/A", "1", "1"]] + rows[1:]):
            with self.assertRaises(ValueError):
                verify(dict(self.data, rows=changed, sha256=digest(changed)))

    def test_ingest_stage_and_refuse_revision(self):
        buf = io.BytesIO()
        with ZipFile(buf,"w") as z:
            z.writestr("eurofxref-hist.csv",
                       "Date,USD,JPY,GBP,\n1999-01-05,1.179,130.96,0.7122,\n1999-01-04,1.1789,133.73,0.7111,\n")
        data = extract(buf.getvalue(), self.data["captured"])
        self.assertEqual(data["rows"], self.data["rows"][:2])
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            with self.assertRaises(ValueError):
                stage(data, directory, self.data)
            stage(data, directory, None)
            with self.assertRaises(ValueError):
                read(directory / "ecb.js")
            with self.assertRaises(FileExistsError):
                stage(data, directory, data)

    def test_xml_cross_check(self):
        panel = dict(self.data, rows=self.data["rows"][:1])
        xml = (b'<root><Cube time="1999-01-04"><Cube currency="USD" rate="1.17890"/>'
               b'<Cube currency="GBP" rate="0.7111"/><Cube currency="JPY" rate="133.73"/></Cube></root>')
        self.assertEqual(len(compare_xml(panel, xml)), 64)
        with self.assertRaises(ValueError):
            compare_xml(panel, xml.replace(b"133.73", b"133.74"))
        with self.assertRaises(ValueError):
            compare_xml(self.data, xml)
