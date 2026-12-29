"""Linking paper orders to locked forecasts. Synthetic contracts and forecasts, no requests."""
import sys
import unittest
from unittest.mock import patch

import field55
import forecast55
from kalshi_links import Forecasts
import kalshi_paper as kp
import kalshi_weather as weather
from test_kalshi import market
import test_kalshi_paper as paper

NOW = paper.NOW
RANGES = [["less", None, 40], ["between", 40, 41], ["between", 42, 43], ["between", 44, 45],
          ["between", 46, 47], ["greater", 47, None]]
CASE = {"case": "DEMO-1", "rule": "Synthetic rule for the demo contract", "cohort": "practice", "prob": 6200,
        "cutoff": NOW + 3600, "model": "demo-1", "locked": NOW - 60}
LINK = {"source": "journal", "case": "DEMO-1"}


class RangeTests(unittest.TestCase):
    def test_event_days(self):
        self.assertEqual(weather.day_of("KXHIGHNY-26DEC30"), "2026-12-30")
        self.assertEqual(weather.event_of("2026-12-30"), "KXHIGHNY-26DEC30")
        for event in ("KXHIGHCHI-26DEC30", "KXHIGHNY-26DEZ30", "KXHIGHNY-26FEB30", "KXHIGHNY-26DEC30-T47"):
            self.assertIsNone(weather.day_of(event))

    def test_ranges_cover_each_degree_once(self):
        spans = [weather.span(r) for r in RANGES]
        self.assertEqual((spans[0], spans[1], spans[-1]), ((None, 39), (40, 41), (48, None)))
        for degree in range(20, 80):
            self.assertEqual(sum((a is None or a <= degree) and (b is None or degree <= b) for a, b in spans), 1)
        for bad in (None, ["between", 41, 40], ["between", 40.5, 42], ["custom", 1, 2], ["greater", None, 47],
                    ["less", None, True], ["greater", 400, None]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                weather.span(bad)

    def test_chances_add_up_and_match_the_study(self):
        for high in (20, 43, 95):
            self.assertAlmostEqual(sum(weather.chance(high, *weather.span(r)) for r in RANGES), 1)
        for row in forecast55.predict("2027-01-06", 59)["estimates"]:
            self.assertAlmostEqual(weather.chance(59, row["threshold"] + 1, None), row["probabilities"]["errors"])


class LinkTests(unittest.TestCase):
    for _name in ("open", "row", "reply", "ticket", "approve", "settle"):
        locals()[_name] = getattr(paper.PaperOrderTests, _name)

    def setUp(self):
        paper.PaperOrderTests.setUp(self)
        self.journal = [dict(CASE)]
        self.desk._forecasts = Forecasts(self.home, lambda: self.journal)

    def test_order_keeps_the_forecast_it_was_written_from(self):
        listed = self.desk.dispatch("paperForecasts", {"event": "DEMO-A"})["forecasts"]
        self.assertEqual([(r["case"], r["chance"]) for r in listed], [("DEMO-1", 6200)])
        order = self.ticket(forecast=LINK)
        self.assertEqual((order["forecast"]["chance"], order["forecast"]["locked"]), (6200, NOW - 60))
        filled = self.approve(order["id"])
        self.assertEqual(filled["positions"][0]["orders"][0]["forecast"], order["forecast"])
        self.journal.clear()
        self.assertEqual(self.settle("1.0000")["history"][0]["forecast"]["case"], "DEMO-1")

    def test_orders_without_a_forecast_still_work(self):
        self.assertIsNone(self.ticket()["forecast"])
        self.assertIsNone(self.approve(2)["positions"][0]["orders"][0]["forecast"])

    def test_missing_late_or_resolved_forecasts_are_refused(self):
        for change in ({"case": "OTHER"}, {"outcome": "yes"}, {"cutoff": NOW}, {"locked": NOW}, {"locked": NOW + 5}):
            self.journal[:] = [{**CASE, **change}]
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.ticket(forecast=LINK)
        for bad in ({"source": "other", "case": "DEMO-1"}, {"case": "DEMO-1"}, "DEMO-1", {**LINK, "chance": 1}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.ticket(forecast=bad)
        self.assertEqual(self.desk.dispatch("paperStatus", {})["waiting"], [])

    def test_a_forecast_changed_before_approval_fills_nothing(self):
        for change in ({"prob": 6300}, {"locked": NOW - 61}, {"rule": "Another rule"}, {"outcome": "rejected"}):
            self.journal[:] = [dict(CASE)]
            order = self.ticket(forecast=LINK)
            self.journal[:] = [{**CASE, **change}]
            result = self.approve(order["id"])
            self.assertEqual((result["cash"], result["history"][0]["state"]), (kp.START, "missed"))
            self.assertIn("forecast", result["history"][0]["note"])

    def test_ledgers_from_before_links_still_open(self):
        apply = kp._Book.apply

        def old(book, seq, now, kind, data):
            data.pop("forecast", None) if kind == "ticket" else None
            apply(book, seq, now, kind, data)
        encode = kp._encode

        def plain(value):
            return encode({k: v for k, v in value.items() if k != "forecast"} if isinstance(value, dict) else value)
        with patch.object(kp, "_encode", plain), patch.object(kp._Book, "apply", old):
            self.ticket()
        self.desk.close()
        self.desk = self.open()
        self.assertNotIn("forecast", self.desk.dispatch("paperStatus", {})["waiting"][0])
        self.assertEqual(self.approve(2)["filledNow"], 10)

    def test_weather_forecast_must_match_the_day_and_the_range(self):
        row = {"case": "CP55-2030-01-01-afternoon", "day": "2030-01-01", "lead": "afternoon", "high": 43,
               "registered": "2029-12-31T20:10:00.000000Z", "receipt": "a" * 64}
        pick = {"source": "weather", "case": row["case"]}
        good, other = "KXHIGHNY-30JAN01-B42.5", "KXHIGHNY-30JAN02-B42.5"
        for ticker in (good, other):
            self.rows[ticker] = market(ticker, rules_primary="Synthetic rules", strike_type="between",
                                       floor_strike=42, cap_strike=43)
        self.fee = {"series": {**paper.FEE["series"], "ticker": "KXHIGHNY"}}
        with patch.object(weather, "locked_cases", return_value={row["case"]: row}):
            options = self.desk.dispatch("paperForecasts", {"event": "KXHIGHNY-30JAN01"})["forecasts"]
            self.assertEqual([r["source"] for r in options], ["weather", "journal"])
            order = self.ticket(good, forecast=pick)
            self.assertEqual(order["forecast"]["chance"], round(weather.chance(43, 42, 43) * 10_000))
            with self.assertRaisesRegex(ValueError, "different day"):
                self.ticket(other, forecast=pick)
            self.rows[good]["cap_strike"] = 44
            self.assertIn("forecast", self.approve(order["id"])["history"][0]["note"])

    @unittest.skipUnless(sys.platform == "linux", "The weather study runs on Linux")
    def test_weather_journal_is_read_and_never_written(self):
        from test_forward55 import AT, fake
        self.assertEqual(weather.locked_cases(self.home), {})
        self.assertFalse((self.home / "forward55").exists())
        self.home.chmod(0o700)
        with patch("field55.sources.endpoints", return_value=field55.sources.BULLETINS):
            field55.collect(self.home, fake, lambda: AT, weather_only=True)
        path = self.home / "forward55" / "public.sqlite3"
        before = path.read_bytes()
        cases = weather.locked_cases(self.home)
        self.assertEqual([(r["day"], r["high"]) for r in cases.values()], [("2027-01-06", 59)])
        self.assertEqual(weather.locked_at(next(iter(cases.values()))), int(AT.timestamp()))
        self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
