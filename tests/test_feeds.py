"""Network-free tests. The Atom fixtures are constructed from the pinned Treasury table. Raw monthly captures are also checked."""
import json
from datetime import date, datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import feeds

DAY = date(2026, 12, 26)


def fixture(rows):
    names = ["1MONTH", "1_5MONTH", "2MONTH", "3MONTH", "4MONTH", "6MONTH", "1YEAR",
             "2YEAR", "3YEAR", "5YEAR", "7YEAR", "10YEAR", "20YEAR", "30YEAR"]
    xml = ('<?xml version="1.0" encoding="utf-8"?>'
           '<feed xmlns="http://www.w3.org/2005/Atom" '
           'xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices" '
           'xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">')
    for r in rows:
        xml += '<entry><content type="application/xml"><m:properties>'
        xml += '<d:NEW_DATE m:type="Edm.DateTime">' + r['date'] + 'T00:00:00</d:NEW_DATE>'
        for name, v in zip(names, r["values"]):
            xml += f'<d:BC_{name} m:type="Edm.Double">{v:.2f}</d:BC_{name}>'
        xml += '</m:properties></content></entry>'
    return (xml + '</feed>').encode()


class FeedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = feeds.read_snapshot(feeds.APP, date.max)[:246]
        cls.last = cls.rows[-1]
        cls.raw = fixture([cls.last])

    def test_baseline(self):
        self.assertEqual(self.rows[0]["date"], "2026-01-02")
        self.assertEqual(self.last["date"], "2026-12-24")
        self.assertEqual(len(self.rows), 246)
        self.assertEqual(self.last["values"], [4.35,4.44,4.48,4.46,4.57,4.66,4.77,4.85,
                                               4.85,4.86,4.93,5.04,5.46,5.43])
        self.assertEqual([feeds.TENORS.index(k) for k in ("3M", "2Y", "10Y")], [3, 7, 11])

    def test_all_official_xml_matches_database(self):
        original = []
        for m in range(1, 13):
            month = f"2026{m:02d}"
            root = feeds.APP.parents[1] / "evidence" / month
            raw = (root / "raw.xml").read_bytes()
            receipt = json.loads((root / "receipt.json").read_text())
            self.assertEqual(receipt["rawSha256"], feeds.sha(raw))
            self.assertEqual(receipt["requestUrl"], feeds.feed_url(month, DAY))
            rows = feeds.parse_month(raw, month, DAY)
            self.assertEqual(receipt["rowCount"], len(rows))
            self.assertEqual(receipt["normalizedSha256"], feeds.sha(feeds.canonical(feeds.table(rows))))
            original += rows
        self.assertEqual(self.rows, original)
        self.assertEqual(sum(len(row["values"]) for row in original), 3444)
        self.assertEqual(feeds.sha(feeds.canonical(original[-58:])),
                         'aee5644cf90cb478c6f908b9ff4adf2d596dc8a41540c59adce48918c4741893')

    def test_month_schema_and_chronology(self):
        for month, count in (("10", 21), ("11", 19), ("12", 18)):
            rows = [r for r in self.rows if r["date"][5:7] == month]
            self.assertEqual(len(rows), count)
            self.assertEqual(feeds.parse_month(fixture(rows[::-1]), "2026" + month, DAY), rows)

    def test_bad_period(self):
        for value in ("202502", "202701", "202610&bad", "202600", "../", "202613", "20261"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                feeds.feed_url(value, DAY)

    def test_reject_bad_feeds(self):
        for raw in (b"", self.raw.replace(b"4.85", b"NaN"),
                    self.raw.replace(b"4.85", b"31.00"),
                    self.raw.replace(b"4.85", b"4.851"),
                    self.raw.replace(b"4.85", b""),
                    self.raw.replace(b"BC_2YEAR", b"BC_3YEAR"),
                    self.raw.replace(b"2026-12-24", b"2026-12-27"),
                    self.raw.replace(b"2026-12-24", b"2026-12-19"),
                    self.raw.replace(b"2026-12-24", b"2026-11-24"),
                    self.raw.replace(b"BC_3MONTH", b"unknown"),
                    self.raw.replace(b"<m:properties>", b"<m:properties><d:BC_10YEAR>5</d:BC_10YEAR>"),
                    fixture([self.last, self.last]), fixture([]),
                    b"<!DOCTYPE feed>" + self.raw, b"a" * (feeds.MAX_BYTES + 1)):
            with self.subTest(prefix=raw[:10]), self.assertRaises(ValueError):
                feeds.parse_month(raw, "202612", DAY)

    def test_protect_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "copy.js"
            text = feeds.APP.read_text(encoding="utf-8")
            for bad in (text.replace("2026-10-01", "2026-09-30"),
                        text.replace("4.46", "4.47"), text + " extra;"):
                path.write_text(bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    feeds.read_snapshot(path, date.max)

    def test_reject_changes_gaps_and_dropped_dates(self):
        for records in ([self.last], self.rows[-18:-1],
                        self.rows[-18:-1] + [dict(self.last, values=[3.0] * 14)],
                        [dict(self.last, date="2027-02-01")]):
            with self.assertRaises(ValueError):
                feeds.merge(self.rows, records)

    def test_local_origin_archive(self):
        with tempfile.TemporaryDirectory() as tmp, patch("feeds.fetch") as no_fetch, patch("feeds.datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 26, tzinfo=timezone.utc)
            xml = Path(tmp) / "input.xml"
            xml.write_bytes(self.raw)
            result = feeds.ingest("202612", Path(tmp), local=xml)
            target = Path(result["archive"])
            self.assertIsNone(result["requestUrl"])
            self.assertEqual(result["rawSha256"], feeds.sha((target / "raw.xml").read_bytes()))
            data = (target / "normalized.json").read_bytes()
            self.assertEqual(result["normalizedSha256"], feeds.sha(data))
            self.assertEqual(json.loads(data)["rows"], [self.last])
            self.assertEqual(json.loads((target / "receipt.json").read_text())["rowCount"], 1)
            with self.assertRaises(ValueError):
                feeds.ingest("202612", Path(tmp), local=xml, publish=True)
            no_fetch.assert_not_called()

    def test_refresh_is_explicit_idempotent_and_atomic(self):
        with tempfile.TemporaryDirectory() as tmp, patch("feeds.fetch") as fake, patch("feeds.datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 30, tzinfo=timezone.utc)
            copy = Path(tmp) / "served.js"
            copy.write_text(feeds.PREFIX + json.dumps(feeds.table(self.rows)) + ";", encoding="utf-8")
            original = copy.read_bytes()
            # Test-only additional date, never installed in the application.
            more = self.rows[-18:] + [dict(self.last, date="2026-12-28")]
            fake.return_value = fixture(more)
            result = feeds.ingest("202612", Path(tmp), app=copy)
            self.assertEqual(copy.read_bytes(), original)
            self.assertTrue(result["requestUrl"].startswith("https://home.treasury.gov/"))
            clock.now.return_value = datetime(2026, 12, 31, tzinfo=timezone.utc)
            result = feeds.ingest("202612", Path(tmp), publish=True, app=copy)
            self.assertEqual(result["rowsAddedToDashboard"], 1)
            self.assertEqual(feeds.read_snapshot(copy, date.max)[-1], more[-1])
            self.assertEqual(feeds.install(copy, more, date.max), 0)
            new = copy.read_bytes()
            with self.assertRaises(ValueError):
                feeds.install(copy, more[1:], date.max)
            self.assertEqual(copy.read_bytes(), new)
