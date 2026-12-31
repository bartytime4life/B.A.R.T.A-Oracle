"""Invented companies and replies only. Nothing here contacts a provider."""
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import expansion
import filings
import fleet_watch
import news
import physical
from test_news import CIK, DeskCase, accession, row, submissions

TODAY = date(2030, 3, 1)
Y29, Y28, Y27 = ("2029-01-01", "2029-12-31"), ("2028-01-01", "2028-12-31"), ("2027-01-01", "2027-12-31")


def fact(value, span, n, filed, form="10-K"):
    start, end = span
    return {**({"start": start} if start else {}), "end": end, "val": value, "accn": accession(n),
            "fy": 2029, "fp": "FY", "form": form, "filed": filed}


def facts(tags, cik=101):
    return json.dumps({"cik": cik, "entityName": "Demo", "facts": {"us-gaap": {
        tag: {"units": {"USD": rows}} for tag, rows in tags.items()}}}).encode()


def two(new, old, first=Y29, second=Y28):
    return [fact(new, first, 9, "2030-02-10"), fact(old, second, 8, "2029-02-10")]


class NumberTests(unittest.TestCase):
    def read(self, tags, **kwargs):
        found = expansion.numbers(facts(tags, **kwargs), CIK, TODAY)
        return found, {r["key"]: r for r in found["rows"]}

    def test_first_filed_figures_ratio_and_missing(self):
        spend, wear = "PaymentsToAcquirePropertyPlantAndEquipment", "Depreciation"
        found, rows = self.read({
            "Revenues": two(500, 400) + [fact(390, Y28, 9, "2030-02-10")],
            spend: two(120, 60), wear: two(100, 100),
            "CashAndCashEquivalentsAtCarryingValue": two(7, 5, (None, Y29[1]), (None, Y28[1]))})
        self.assertEqual(found["periods"][0], {"start": Y29[0], "end": Y29[1]})
        revenue = rows["revenue"]["years"]
        self.assertEqual([y["value"] for y in revenue], [500, 400])  # Not the later 390
        self.assertEqual([y["restated"] for y in revenue], [False, True])
        self.assertIn(accession(8), revenue[1]["url"])
        self.assertEqual((found["ratios"], found["hint"]), (["1.20", "0.60"], "above"))
        self.assertEqual(rows["cash"]["years"][1]["value"], 5)
        for key in ("operatingLeases", "commitments", "debt"):
            self.assertEqual(rows[key]["years"], [None, None])

    def test_competing_tags_keep_one_definition(self):
        _, rows = self.read({
            "Revenues": [fact(500, Y29, 9, "2030-02-10")],
            "SalesRevenueNet": two(480, 300),
            "LongTermDebtNoncurrent": two(50, 40, (None, Y29[1]), (None, Y28[1])),
            "LongTermDebtCurrent": two(5, 4, (None, Y29[1]), (None, Y28[1]))})
        self.assertEqual(rows["revenue"]["tags"], ["SalesRevenueNet"])
        self.assertEqual([y["value"] for y in rows["debt"]["years"]], [55, 44])
        self.assertIn("Leaves out other short-term", rows["debt"]["note"])

    def test_total_debt_with_leases_is_read(self):
        """Some carriers report total debt only under this tag."""
        day, before = (None, Y29[1]), (None, Y28[1])
        tags = {"Revenues": two(500, 400), "DebtAndCapitalLeaseObligations": two(40, 60, day, before),
                "LongTermDebtAndCapitalLeaseObligations": two(20, 40, day, before),
                "LongTermDebtCurrent": two(20, 20, day, before)}
        _, rows = self.read(tags)
        self.assertEqual([y["value"] for y in rows["debt"]["years"]], [40, 60])
        self.assertEqual(rows["debt"]["note"], "Debt and finance leases")
        del tags["DebtAndCapitalLeaseObligations"]
        self.assertEqual(self.read(tags)[1]["debt"]["years"], [None, None])

    def test_zero_or_negative_depreciation_gives_no_ratio(self):
        for wear in (0, -3):
            found, rows = self.read({"PaymentsToAcquireProductiveAssets": two(10, 10), "Depreciation": two(wear, 5)})
            self.assertEqual((found["ratios"], found["hint"]), ([None, "2.00"], ""))
        self.assertIsNone(rows["depreciation"]["years"][0])
        self.assertIn("negative", rows["depreciation"]["note"])

    def test_odd_years_match_only_adjacent_periods(self):
        weeks53, weeks52 = ("2028-12-31", "2030-01-05"), ("2028-01-02", "2028-12-30")
        found, rows = self.read({"Revenues": two(5, 4, weeks53, weeks52)})
        self.assertEqual([p["end"] for p in found["periods"]], ["2030-01-05", "2028-12-30"])
        found, rows = self.read({"Revenues": two(5, 4, Y29, Y27)})
        self.assertEqual(len(found["periods"]), 1)
        self.assertEqual(rows["revenue"]["years"][1], None)
        short = ("2029-10-01", "2029-12-31")
        self.assertEqual(self.read({"Revenues": [fact(5, short, 9, "2030-02-10")]})[0]["periods"], [])
        impossible = {"Revenues": two(5, 4) + [fact(7, ("2031-01-01", "2031-12-31"), 9, "2030-02-10")]}
        self.assertEqual(self.read(impossible)[0]["periods"][0]["end"], Y29[1])
        old = expansion.numbers(facts({"Revenues": two(5, 4, Y28, Y27)}), CIK, date(2031, 1, 1))
        self.assertTrue(old["old"])

    def test_quarterly_foreign_and_conflicting_facts(self):
        rows = [fact(9, Y29, 9, "2030-02-10", "10-Q")]
        self.assertEqual(self.read({"Revenues": rows})[0]["periods"], [])
        clash = two(5, 4) + [fact(6, Y29, 9, "2030-02-10")]
        self.assertIsNone(self.read({"Revenues": clash})[1]["revenue"]["years"][0])

    def test_bad_replies_are_refused(self):
        for bad in (b"", b"[]", b'{"cik": NaN}', facts({}, cik=202), facts({"Revenues": [fact("5", Y29, 9, "2030-02-10")]}),
                    facts({"Revenues": [fact(True, Y29, 9, "2030-02-10")]})):
            with self.subTest(bad=bad[:60]), self.assertRaises((ValueError, KeyError)):
                expansion.numbers(bad, CIK, TODAY)


class SignalTests(DeskCase):
    def test_events_are_grouped_for_a_year(self):
        self.add()
        rows = [row("8-K", 1, items="5.02,2.05,9.01", document="a.htm"), row("8-K", 2, items="1.01,2.03", hour=11, document="b.htm"),
                row("S-3ASR", 3, hour=10, document="c.htm"), row("425", 4, hour=9, document="d.htm"),
                row("8-K/A", 5, items="1.02", hour=8, document="e.htm"),
                row("8-K", 6, "2029-02-20", "2029-02-18", items="5.02", document="f.htm")]
        self.replies[filings.endpoint(CIK)] = submissions(rows)
        found = self.company()["signals"]
        groups = {g["key"]: [r["form"] for r in g["rows"]] for g in found["groups"]}
        self.assertEqual(groups, {"leadership": ["8-K"], "deals": ["8-K", "425"], "money": ["8-K", "S-3ASR"], "retreat": ["8-K", "8-K/A"]})
        self.assertEqual(found["groups"][3]["rows"][0]["items"], [["2.05", "Restructuring costs"]])
        self.assertFalse(found["partial"])

    def test_events_survive_many_insider_reports_and_say_when_partial(self):
        self.add()
        rows = [row("4", n) for n in range(1, 60)] + [row("8-K", 90, "2030-01-10", "2030-01-08", items="2.01", document="a.htm")]
        reply = json.loads(submissions(rows))
        reply["filings"]["files"] = [{"name": "older.json"}]
        self.replies[filings.endpoint(CIK)] = json.dumps(reply).encode()
        found = self.company()
        self.assertEqual(len(found["rows"]), news.MAX_ROWS)
        self.assertEqual(len(found["signals"]["groups"][1]["rows"]), 1)
        self.assertTrue(found["signals"]["partial"])

    def test_numbers_need_a_listed_company_and_fail_alone(self):
        ask = lambda: self.desk.dispatch("newsNumbers", {"cik": CIK, "optIn": True})
        with self.assertRaises(ValueError):
            ask()
        self.add()
        with self.assertRaises(ValueError):
            self.desk.dispatch("newsNumbers", {"cik": CIK})
        url = expansion.FACTS.format(CIK)
        self.replies[url] = b"{}"
        self.replies[filings.endpoint(CIK)] = submissions([])
        with self.assertRaisesRegex(news.Unavailable, "expected format"):
            ask()
        self.assertEqual(self.company()["rows"], [])
        self.replies[url] = facts({"Revenues": two(5, 4)})
        self.assertEqual(ask()["rows"][0]["years"][0]["value"], 5)
        self.assertTrue(ask()["repeated"])
        self.assertEqual({p.name for p in self.home.iterdir()}, {"news.json"})


class TruckTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def rows(self, symbols, units="100", form="20250101 0000"):
        return [dict(dot_number=spec[2], legal_name=spec[3][-1], power_units=units, total_drivers="90",
                     status_code="A", mcs150_date=form) for symbol, spec in physical.CARRIERS.items() if symbol in symbols]

    def save(self, day, rows, **extra):
        data, held = physical.snapshot(rows, day)
        return physical.save_fleet(self.folder, day, "0" * 64, data, held, **extra)

    def test_registry_is_small_distinct_and_keeps_the_pinned_pair(self):
        specs = physical.CARRIERS.values()
        self.assertEqual(len(specs), 10)
        self.assertEqual(len({s[2] for s in specs}), 10)
        self.assertEqual(list(physical.COMPANIES), ["ODFL", "JBHT"])
        for spec in specs:
            self.assertTrue(filings.cik10(spec[0]) == spec[0] and spec[2].isdigit() and spec[4])
        self.assertIn("90849", fleet_watch.API)
        self.assertEqual(fleet_watch.API.count("legal_name"), 1)
        for private in ("phone", "email", "officer", "street"):
            self.assertNotIn(private, fleet_watch.API)

    def test_old_journal_opens_and_new_carriers_start_without_a_jump(self):
        first = {"source": physical.FMCSA, "observed": "2025-01-02", "sha256": "0" * 64, "published": "2025-01-02T00:00:00+00:00",
                 "carriers": {s: dict(dot=physical.CARRIERS[s][2], form="2025-01-01", units=100, drivers=90) for s in physical.COMPANIES}}
        with closing(sqlite3.connect(self.folder / "fleet.sqlite3")) as db, db:
            db.execute("CREATE TABLE census(day TEXT PRIMARY KEY, body TEXT NOT NULL, received TEXT NOT NULL)")
            db.execute("INSERT INTO census VALUES(?,?,?)", ("2025-01-02", physical.canonical(first), "x"))
        self.assertEqual(set(fleet_watch.report(self.folder)["latest"]["carriers"]), {"ODFL", "JBHT"})
        # The same release can be read again after the upgrade, now with more carriers.
        saved = self.save(date(2025, 1, 3), self.rows({"ODFL", "JBHT", "SAIA"}), published="2025-01-02T00:00:00+00:00")
        self.assertEqual(set(saved["changes"]), {"ODFL", "JBHT"})
        self.assertIn("WERN", saved["held"])
        report = fleet_watch.report(self.folder)
        self.assertEqual((report["events"], report["first"]["SAIA"]["day"]), ([], "2025-01-03"))

    def test_problem_carrier_is_held_and_compared_after_the_gap(self):
        three = {"ODFL", "JBHT", "SAIA"}
        self.save(date(2025, 1, 2), self.rows(three))
        bad = self.rows(three, form="20250102 0000")
        next(r for r in bad if r["dot_number"] == "29124")["legal_name"] = "SOMEONE ELSE"
        self.assertIn("SAIA", self.save(date(2025, 1, 3), bad)["held"])
        self.save(date(2025, 1, 4), self.rows(three, "110", "20250104 0000"))
        event = next(e for e in fleet_watch.report(self.folder)["events"] if e["symbol"] == "SAIA")
        self.assertEqual((event["delta"], event["prior"], event["direction"]), (10, "2025-01-02", "Expansion"))
        double = self.rows(three) + self.rows({"SAIA"})
        self.assertIn("SAIA", physical.snapshot(double, date(2025, 1, 4))[1])
        self.assertEqual(physical.snapshot(self.rows({"ODFL", "SAIA"}), date(2025, 1, 4))[1]["JBHT"], "not in the reply")

    def test_form_date_formats_and_the_shape_of_a_refused_one(self):
        for text in ("20250707", "20250707 1200", "20250707 000", " 20250707 ", "2025-07-07", "2025-07-07T00:00:00.000", "2025-07-07 12:30:00"):
            with self.subTest(text=text):
                self.assertEqual(physical.form_date(text), date(2025, 7, 7))
        # Month and day could be swapped in these, or the date does not exist. Never guess.
        for text, shape in (("07/08/2025", "99/99/9999"), ("08-JUL-25", "99-AAA-99"), ("20250230", "99999999"),
                            ("2025-13-01", "9999-99-99"), ("20250707<b>", "99999999?A?"), (" ", "blank"),
                            ("7" * 60, "9" * 24), ("٢٠٢٥٠٧٠٧", "99999999")):
            with self.subTest(text=text), self.assertRaises(physical.Rejected) as caught:
                physical.form_date(text)
            self.assertEqual(str(caught.exception), "form date is unreadable, shaped like "+shape)
        rows = self.rows(set(physical.CARRIERS))
        for row in rows:
            row["mcs150_date"] = "20250102"
        data, held = physical.snapshot(rows, date(2025, 1, 4))
        self.assertEqual((len(data), held, data["ODFL"]["form"]), (10, {}, "2025-01-02"))

    def test_any_carrier_can_be_held_with_its_reason(self):
        day, everyone = date(2025, 1, 4), set(physical.CARRIERS)
        cases = [("power_units", None, "truck count is missing"), ("total_drivers", "", "driver count is missing"),
                 ("power_units", 100, "truck count is not text"), ("power_units", "-1", "truck count is not a number"),
                 ("mcs150_date", "secret", "form date is unreadable, shaped like AAAAAA"), ("mcs150_date", "20250201 0000", "form date is in the future"),
                 ("legal_name", "secret", "legal name differs"), ("status_code", "I", "status is not active")]
        for symbol in physical.COMPANIES:
            for field, value, reason in cases:
                with self.subTest(symbol=symbol, reason=reason):
                    rows = self.rows(everyone)
                    row = next(r for r in rows if r["dot_number"] == physical.CARRIERS[symbol][2])
                    row.pop(field)
                    if value is not None:
                        row[field] = value
                    data, held = physical.snapshot(rows, day)
                    self.assertEqual((len(data), held), (9, {symbol: reason}))
        rows = self.rows(everyone)
        for row in rows:
            row["power_units"] = 100
        with self.assertRaisesRegex(physical.Rejected, "^No valid carrier: truck count is not text$"):
            physical.snapshot(rows, day)

    def test_report_opens_when_an_original_carrier_is_held(self):
        saved = self.save(date(2025, 1, 2), self.rows({"ODFL", "SAIA"}))
        self.assertIn("JBHT", saved["held"])
        latest = fleet_watch.report(self.folder)["latest"]
        self.assertEqual((set(latest["carriers"]), latest["reasons"]["JBHT"]), ({"ODFL", "SAIA"}, "not in the reply"))
        self.save(date(2025, 1, 3), self.rows({"ODFL", "JBHT", "SAIA"}))
        report = fleet_watch.report(self.folder)
        self.assertEqual((report["events"], report["first"]["JBHT"]["day"]), ([], "2025-01-03"))

    def test_history_problem_holds_only_that_carrier(self):
        three, saia = {"ODFL", "JBHT", "SAIA"}, physical.CARRIERS["SAIA"][2]
        release = "2025-01-02T00:00:00+00:00"
        self.save(date(2025, 1, 2), self.rows(three), published=release)
        older = self.rows(three, "105", "20250102 0000")
        next(r for r in older if r["dot_number"] == saia)["mcs150_date"] = "20241201 0000"
        saved = self.save(date(2025, 1, 3), older, published="2025-01-03T00:00:00+00:00")
        self.assertIn("SAIA", saved["held"])
        self.assertEqual((set(saved["carriers"]), saved["changes"]["ODFL"]["powerUnits"]), ({"ODFL", "JBHT"}, 5))
        # The same file again is a repeat, and the held day does not reset the comparison.
        self.assertTrue(self.save(date(2025, 1, 3), older, published="2025-01-03T00:00:00+00:00")["repeated"])
        still = self.rows(three, "105", "20250102 0000")
        next(r for r in still if r["dot_number"] == saia)["mcs150_date"] = "20241231 0000"
        self.assertIn("SAIA", self.save(date(2025, 1, 4), still, published="2025-01-04T00:00:00+00:00")["held"])
        for symbol in physical.COMPANIES:
            bad = self.rows(three, "105", "20250102 0000")
            next(r for r in bad if r["dot_number"] == physical.CARRIERS[symbol][2])["mcs150_date"] = "20241201 0000"
            day = date(2025, 1, 5 + list(physical.COMPANIES).index(symbol))
            saved = self.save(day, bad, published=day.isoformat() + "T00:00:00+00:00")
            self.assertEqual(saved["reasons"][symbol], "form date is older than before")

    def test_first_check_survives_a_long_journal(self):
        rows = self.rows({"ODFL", "JBHT"})
        self.save(date(2024, 1, 1), self.rows({"ODFL", "JBHT"}, "80", "20231201 0000"))
        with closing(sqlite3.connect(self.folder / "fleet.sqlite3")) as db, db:
            for step in range(1, 401):
                day = (date(2024, 1, 1) + timedelta(days=step)).isoformat()
                data = physical.snapshot(rows, date(2025, 12, 1))[0]
                db.execute("INSERT INTO census VALUES(?,?,?)", (day, physical.canonical(dict(
                    source=physical.FMCSA, observed=day, sha256="0" * 64, carriers=data)), "x"))
        self.assertEqual(fleet_watch.report(self.folder)["first"]["ODFL"], {"day": "2024-01-01", "units": 80})

    def test_update_keeps_the_daily_limit_and_hides_storage_errors(self):
        now = datetime.now(timezone.utc)
        meta = dict(id="az4n-8mr2", rowsUpdatedAt=now.timestamp() - 60, metadata={"custom_fields": {"Common Core 3": {"Rights": "public"}}})
        calls = []

        def fetch(url):
            calls.append(url)
            return json.dumps(meta if url == fleet_watch.META else self.rows(set(physical.CARRIERS))).encode()
        found = fleet_watch.update(self.folder, fetch)
        self.assertEqual((found["update"]["status"], len(found["latest"]["carriers"])), ("OK", 10))
        self.assertTrue(fleet_watch.update(self.folder, fetch)["update"]["skipped"])
        self.assertEqual(len(calls), 2)
        with patch("fleet_watch.tick", side_effect=sqlite3.OperationalError("secret path")):
            with self.assertRaises(fleet_watch.Unavailable) as caught:
                fleet_watch.update(self.folder, fetch)
        self.assertNotIn("secret", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
