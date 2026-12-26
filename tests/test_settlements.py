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
        self.assertEqual((prices, otc, missing, earlier), (2172, 574, 199, 1709))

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

    def test_runs_cannot_cross_missing_or_suppressed_sessions(self):
        longest = {}
        for symbol, group in s.dashboard().items():
            if not group["memo"]:
                continue
            cov = group["coverage"]
            self.assertEqual(sum(x["count"] for x in cov["spans"]), cov["expected"])
            lengths = []
            for span in cov["spans"]:
                if span["kind"] != "priced":
                    continue
                i = span["offset"]
                rows = group["rows"][i:i+span["count"]]
                self.assertTrue(all(r[2] is not None for r in rows))
                self.assertEqual([r[0] for r in rows],
                                 [d for d in s.DAYS if span["first"] <= d <= span["last"]])
                lengths.append(len(rows))
            longest[symbol] = max(lengths)
        self.assertEqual(longest, dict(FRCB=67, BBBYQ=85, IRBTQ=11, SAVEQ=33, NKLAQ=13, CLVSQ=14))

    def test_bad_reference_sequence(self):
        rows = s.dashboard()["IRBTQ"]["rows"]
        for case in (rows[::-1], rows + rows, [[rows[1][0], *rows[0][1:]]]):
            with self.assertRaises(ValueError):
                s.coverage("IRBTQ", case)

    def test_price_definition_review(self):
        for v, label in [("1", "equal"), ("1.005", "withinHalfCent"),
                         ("0.994", "withinCent"), ("1.01", "withinCent"), ("1.011", "overOneCent")]:
            self.assertEqual(s.classify(v, 100), label)
        cases = s.comparison()
        self.assertEqual([sum(r[k] for r in cases.values()) for k in
                          ["overlap","equal","withinHalfCent","withinCent","overOneCent"]],
                         [278,49,67,86,76])
        data = s.dashboard()
        for symbol, item in cases.items():
            self.assertEqual(len(item["exceptions"]), item["overOneCent"])
            dates = {(d, b, p) for d,b,c,_,p in data[symbol]["rows"] if c is not None}
            self.assertTrue(all(tuple(e) in dates for e in item["exceptions"]))

    def test_spirit_old_common_only(self):
        rows = s.dashboard()["SAVEQ"]["rows"]
        self.assertEqual((rows[0][0], rows[-1][0], len(rows)), ("2024-11-19", "2025-03-11", 72))
