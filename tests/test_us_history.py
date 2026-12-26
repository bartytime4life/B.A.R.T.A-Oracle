from decimal import Decimal
import unittest
from us_history import sessions, tape, catalog, check_revision


def quote(day):
    return dict(date=day, open=10, close=Decimal("10.005"), high=11, low=9, volume=401)


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.bars = [quote("2015-01-02"), quote("2015-01-05")]
        self.splits = [dict(date="2020-08-31", split="4.000/1.000")]
        self.div = [dict(date="2015-01-02", paymentDate="2015-01-05",
                         unadjustedValue=Decimal("0.205"), value=Decimal("0.01"), currency="USD")]

    def test_raw_units_and_cent_conversion(self):
        r = tape("AAPL", self.bars, self.div, self.splits, "2015-01-05")
        self.assertEqual(r["rows"][0], ["2015-01-02", 1001, 20.5, "2015-01-05", 1, 1])
        self.assertEqual(r["bars"][1]["volume"], 100)
        self.assertEqual(r["volumeFloors"], 2)

    def test_coverage(self):
        days = list(sessions("2026-12-24"))
        self.assertEqual(len(days), 3013)
        for day in ("2018-12-05", "2025-01-09", "2022-06-20", "2021-12-24"):
            self.assertNotIn(day, days)
        self.assertIn("2021-12-31", days)
        self.assertRaises(ValueError, list, sessions("2027-01-01"))

    def test_bad_inputs_denied(self):
        for bars in [self.bars[:1], self.bars*2, self.bars[::-1], [dict(self.bars[0], volume=0),self.bars[1]]]:
            self.assertRaises(ValueError, tape, "AAPL", bars, self.div, self.splits, "2015-01-05")
        for dividends in [self.div*2, [dict(self.div[0], paymentDate="2015-01-06")],
                          [dict(self.div[0], currency="CAD")]]:
            self.assertRaises(ValueError, tape, "AAPL", self.bars, dividends, self.splits, "2015-01-05")
        for split in [[], self.splits*2, [dict(self.splits[0], split="1.046/1")]]:
            self.assertRaises(ValueError, tape, "AAPL", self.bars, [], split, "2015-01-05")

    def test_delistings_no_survivor_substitution(self):
        header = b"symbol,name,exchange,assetType,ipoDate,delistingDate,status\n"
        rows = b"".join(f"X{i},Example,N,Stock,2010-01-01,2011-01-01,Delisted\n".encode() for i in range(428))
        self.assertEqual(len(catalog(header+rows)), 428)
        for data in (rows.replace(b"Delisted", b"Active"), rows[:200], rows+rows):
            self.assertRaises(ValueError, catalog, header+data)

    def test_archive_revisions(self):
        stock = dict(issue="example", symbol="X", bars=[1, 2], rows=[1, 2])
        old = dict(format="test", through="2025-01-02", delisted=[], stocks=[stock])
        check_revision(old, dict(old, stocks=[dict(stock, bars=[1, 2, 3], rows=[1, 2, 3])]))
        for change in (dict(issue="other"), dict(bars=[1, 3]), dict(rows=[1])):
            self.assertRaises(ValueError, check_revision, old, dict(old, stocks=[dict(stock, **change)]))
