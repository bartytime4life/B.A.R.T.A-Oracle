from hashlib import sha256
from io import BytesIO
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import settlements as s
import terminal


class SettlementEvidence(unittest.TestCase):
    def test_release(self):
        data = s.release()
        self.assertEqual(sorted(data["archives"]), s.PARTS)
        self.assertEqual(len(s.PARTS), 82)
        prices = otc = missing = earlier = 0
        for symbol, group in s.dashboard().items():
            _, start, end, memo = s.ISSUES[symbol]
            seen = set()
            for ref, day, cents, qty, part in group["rows"]:
                self.assertTrue(start <= ref <= end and ref < day)
                self.assertNotIn(day, seen)
                seen.add(day)
                self.assertIn(part, data["archives"])
                self.assertGreater(qty, 0)
                if cents is None:
                    missing += 1
                else:
                    self.assertGreater(cents, 1)
                    prices += 1
                    otc += bool(memo)
                    earlier += ref < "2024-12-26"
        self.assertEqual((prices, otc, missing, earlier), (2100, 502, 199, 1685))

    def sample(self, price="1.02", id_="test", day="20260121"):
        stream = BytesIO()
        with ZipFile(stream, "w") as z:
            z.writestr("records.txt", "SETTLEMENT DATE|CUSIP|SYMBOL|QUANTITY (FAILS)|DESCRIPTION|PRICE\n"
                       f"{day}|{id_}|IRBTQ|47|Synthetic|{price}\n")
        fake = (sha256(b"test").hexdigest()[:24], *s.ISSUES["IRBTQ"][1:])
        with patch.dict(s.ISSUES, IRBTQ=fake):
            return list(s.parse(stream.getvalue(), "202601b"))

    def test_ineligible(self):
        self.assertEqual(self.sample(id_="different"), [])
        self.assertEqual(self.sample(day="20260126"), [])
        self.assertEqual(self.sample()[0][1][1], 102)
        for price in (".", "0.01"):
            self.assertIsNone(self.sample(price)[0][1][1])
        for price in ("NaN", "-1.00", "1.002"):
            with self.assertRaises(ValueError):
                self.sample(price)

    def test_overlap_not_double_counted(self):
        for bridge, full in zip(terminal.catalog(True), terminal.catalog(), strict=True):
            self.assertEqual(bridge["symbol"], full["symbol"])
            self.assertEqual((bridge["count"], bridge["first"], bridge["last"]),
                             (6, "2024-12-26", "2025-01-03"))
            self.assertEqual(full["first"], "2025-01-02")
            self.assertNotEqual(full["sha256"], bridge["sha256"])
