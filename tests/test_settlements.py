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
        self.assertEqual(len(s.PARTS), 102)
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
        self.assertEqual((prices, otc, missing, earlier), (3559, 1961, 308, 2874))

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
        self.assertEqual(longest, dict(FRCB=67, BBBYQ=85, IRBTQ=11, SAVEQ=33, NKLAQ=13, CLVSQ=14,
                                       REVRQ=19, PRTYQ=15, PTRAQ=35, WEWKQ=14, RADCQ=14, CORZQ=14,
                                       ENDPQ=25, SRNEQ=7, YELLQ=21, AUDAQ=10, GOLLQ=11, BIGGQ=10, SICPQ=10,
                                       JOANQ=10, EXPRQ=8, TCSGQ=5))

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
        self.assertEqual((rows[0][0], rows[-1][0], len(rows)), ("2024-11-19", "2025-03-11", 73))

    def test_review_and_legacy_distributions(self):
        doc = s.close_review()
        outcomes = doc["outcomes"]
        self.assertEqual(sum(x["planCents"] == 0 for x in outcomes.values()), 8)
        self.assertIsNone(outcomes["WEWKQ"]["planCents"])
        self.assertIsNone(outcomes["CORZQ"]["planCents"])
        self.assertEqual(outcomes["CORZQ"]["units"]["CORZZ"], "0.211037")
        for symbol, outcome in outcomes.items():
            last = s.dashboard()[symbol]["rows"][-1][0]
            if "reviewThrough" in outcome:
                self.assertLessEqual(last, outcome["reviewThrough"])
            else:
                self.assertLess(last, outcome["effective"])
        self.assertEqual(len(s.reference_targets()), 76)

    def test_reference_replay_is_strict(self):
        import tempfile
        from pathlib import Path
        from decimal import Decimal
        facts = s.close_review()["facts"]
        lines = ["symbol,session,close_usd"]
        for (symbol, day), cents in s.reference_targets().items():
            # Synthetic within-band tests only. No copied market series.
            offset = Decimal("0.001") if facts[symbol]["review"][day] == "cent-rounded" else 0
            lines.append(f"{symbol},{day},{Decimal(cents)/100+offset}")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test.csv"

            def audit(rows):
                p.write_text("\n".join(rows), encoding="ascii")
                return s.recheck(p)

            self.assertEqual(audit(lines), dict(checked=76, changed=[]))
            for rows in [lines[:-1], lines + lines[1:2], lines[:-1]+["X,2025-02-14,NaN"]]:
                with self.assertRaises(ValueError):
                    audit(rows)
            symbol, day, price = lines[-1].split(",")
            for delta in ("0.005", "0.01"):
                modified = lines[:-1]+[f"{symbol},{day},{Decimal(price)+Decimal(delta)}"]
                self.assertEqual(audit(modified)["changed"], [[symbol,day]])

    def test_windows_against_direct_enumeration(self):
        for symbol, group in s.dashboard().items():
            if not group["memo"]:
                continue
            _, first, last, _ = s.ISSUES[symbol]
            days = [d for d in s.DAYS[:-1] if first <= d <= last]
            rows = {r[0]: r[2] for r in group["rows"]}
            windows = group["coverage"]["windows"]
            for n in (5, 20, 60, 120):
                result = windows[str(n)]
                counts = [sum(rows.get(d) is None for d in days[i:i+n])
                          for i in range(len(days)-n+1)]
                self.assertEqual(result["completeWindows"], counts.count(0))
                if not counts:
                    self.assertEqual(result, dict(status="short", completeWindows=0))
                    continue
                start = counts.index(min(counts))
                interval = days[start:start+n]
                self.assertEqual(result["status"], "gaps" if min(counts) else "covered")
                self.assertEqual((result["first"], result["last"], result["missing"]),
                                 (interval[0], interval[-1], min(counts)))
                expected = [(d, "withheld" if d in rows else "absent")
                            for d in interval if rows.get(d) is None]
                actual = []
                for gap in result["ranges"]:
                    dates = [d for d in days if gap["first"] <= d <= gap["last"]]
                    self.assertEqual(len(dates), gap["count"])
                    actual.extend((d, gap["reason"]) for d in dates)
                self.assertEqual(actual, expected)

    def test_reject_invalid_otc_partitions(self):
        for patch in [dict(kind="estimate"), dict(count=0), dict(count=2), dict(last="b")]:
            with self.assertRaises(ValueError):
                s.window_audit(["a"], [dict(kind="priced", count=1, first="a", last="a") | patch], 1)
        for n in [True, 1.5, 0, -1]:
            with self.assertRaises(ValueError):
                s.window_audit([], [], n)
        with self.assertRaises(ValueError):
            s.window_audit(["a"], [], 1)

    def test_settlement_only_date_and_seven_price_checks(self):
        self.assertNotIn("2025-01-09", s.DAYS)
        for symbol, group in s.dashboard().items():
            self.assertFalse(any(r[1] == "2025-01-10" for r in group["rows"]))
            for ref, day, _, _, part in group["rows"]:
                if day == "2025-01-09":
                    self.assertTrue(group["memo"])
                    self.assertEqual((ref, part), ("2025-01-08", "202501a"))
        cases = s.otc_review()["cases"]
        self.assertEqual(len(cases), 7)
        self.assertEqual([(x["symbol"], x["reference"], x["secCents"]) for x in cases
                          if x["secCents"] is not None], [("SAVEQ", "2025-01-08", 50)])
        for symbol, missing in [("SAVEQ", 2), ("PTRAQ", 4)]:
            window = s.dashboard()[symbol]["coverage"]["windows"]["60"]
            self.assertEqual(window["missing"], missing)
            self.assertEqual([x["reference"] for x in cases
                              if x["symbol"] == symbol and x["secCents"] is None],
                             [gap["first"] for gap in window["ranges"]])
        self.assertEqual(cases[0]["status"], "Conflict")
        self.assertEqual([x["reference"] for x in cases if not x["settlementChecked"]], ["2023-10-06"])

    def test_stale_seven_case_review_rejected(self):
        data = s.dashboard()
        with patch.object(s, "dashboard", return_value=data):
            row = next(r for r in data["SAVEQ"]["rows"] if r[0] == "2025-01-08")
            row[2] = 51
            with self.assertRaises(ValueError):
                s.otc_review()
            row[2] = 50
            data["PTRAQ"]["rows"].append(["2023-10-06", "2023-10-09", 7, 1, "202310a"])
            with self.assertRaises(ValueError):
                s.otc_review()

    def test_raw_identity_scan_before_symbol_filter(self):
        issue = sha256(b"LEGACY").hexdigest()[:24]
        with patch.dict(s.ISSUES, SAVEQ=(issue, *s.ISSUES["SAVEQ"][1:])):
            def check(rows, cents=None, count=1):
                s.check_raw_date(rows, "SAVEQ", "2025-01-09", count, cents)
            match = "20250109|LEGACY|SAVEQ|1|synthetic|0.50"
            other = "20250109|OTHER|OTHER|1|synthetic|0.50"
            check([other])
            check([match, other], 50, 2)
            check([match.replace("0109", "0110")], count=0)
            for row in [match, match.replace("SAVEQ", "OLD"), match.replace("LEGACY", "OTHER"),
                        match.replace("SAVEQ", " saveq "), "20250109|short"]:
                with self.subTest(row=row), self.assertRaises(ValueError):
                    check([row])
            for rows, count in [([match, match], 2), ([match], 2), ([other], 1),
                                ([match.replace("0.50", "0.51")], 1)]:
                with self.assertRaises(ValueError):
                    check(rows, 50, count)

    def test_otc_replay_requires_pinned_archives(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as folder:
            with self.assertRaises(FileNotFoundError):
                s.otc_review(Path(folder))
            (Path(folder) / "cnsfails202412a.zip").write_bytes(b"revision")
            with self.assertRaisesRegex(ValueError, "Unreviewed SEC archive"):
                s.otc_review(Path(folder))
        receipt = s.otc_review()
        self.assertFalse(receipt["rawReplay"])
        unresolved = [x for x in receipt["cases"] if x["secCents"] is None]
        self.assertEqual(len(unresolved), 6)
        self.assertEqual(sum(x["dateRows"] for x in unresolved), 25080)
        self.assertEqual(sum(x["identityCheck"] == "no settlement" for x in unresolved), 1)
