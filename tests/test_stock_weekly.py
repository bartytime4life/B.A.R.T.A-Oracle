"""The fixed asking day of the real price account. The prices and the model are stand-ins."""
from datetime import date
import sqlite3
from statistics import stdev
from unittest import TestCase
from unittest.mock import patch

import ai_test
import ai_test_power
import analyst
import baseline
import stock_evidence as se
from stock_forecasts import over_mix
import stock_paper as sp
import stock_prices as sm
from test_stock_forecasts import ForecastCase, Priced
from test_stock_paper import SETUP


class Real(Priced):
    """A second price service, so the account keeps a separate file and a weekly schedule."""
    id, real = "test-real-1", True


class WeeklyCase(ForecastCase):
    def setUp(self):
        super().setUp()
        self.desk.close()
        self.study, self.feed = self.feed, Real()
        self.desk = self.open(public=self, ask=self.ask, study=self.study)
        model = patch("analyst.version", side_effect=lambda **_: self.digest)
        model.start()
        self.addCleanup(model.stop)
        self.start(maxLossPct=60)
        self.switch(True)
        self.lock()

    def lock(self):
        return self.desk.dispatch("managedLock", {"confirm": "lock"})

    def shown(self):
        return self.status()["weekly"]["tests"][0]

    def at(self, day, clock=(10, 0)):
        self.now = sm.stamp(day, clock)
        return self.status()

    def week(self):
        for fund in self.status()["toAsk"]:
            self.forecast(fund)


class WeeklyTests(WeeklyCase):
    def test_the_first_trading_day_of_a_week(self):
        for day, first in ((date(2027, 1, 4), date(2027, 1, 4)), (date(2027, 1, 10), date(2027, 1, 4)),
                           (date(2027, 1, 20), date(2027, 1, 19)), (date(2027, 1, 18), date(2027, 1, 19))):  # A holiday Monday
            self.assertEqual(sm.weekly(day), first)
        self.assertEqual(sm.next_weekly(sm.stamp(date(2027, 1, 4), (15, 59))), date(2027, 1, 4))
        self.assertEqual(sm.next_weekly(sm.stamp(date(2027, 1, 4), (16, 0))), date(2027, 1, 11))
        self.assertEqual(sm.next_weekly(sm.stamp(date(2027, 1, 16), (12, 0))), date(2027, 1, 19))

    def test_only_that_day_can_be_asked(self):
        self.assertEqual(self.status()["toAsk"], ["us", "world", "bonds"])
        self.week()
        self.assertEqual(self.at(date(2027, 1, 5))["toAsk"], [])
        with self.assertRaisesRegex(ValueError, "first trading day of each week. The next one is January 11."):
            self.forecast()
        self.assertEqual((len(self.asks), self.weekly()), (3, ("2027-01-11", [])))
        self.at(date(2027, 1, 11))
        self.week()
        self.assertEqual(len(self.asks), 6)

    def test_a_missed_week_is_kept_and_cannot_be_filled_in(self):
        self.forecast("us")
        self.assertEqual(self.at(date(2027, 1, 4), (15, 59))["weekly"]["missed"], [])
        first = {"day": "2027-01-04", "funds": ["world", "bonds"]}
        self.assertEqual(self.at(date(2027, 1, 4), (16, 0))["weekly"]["missed"], [first])
        with self.assertRaises(ValueError):
            self.forecast("world")
        self.desk.dispatch("managedStop", {"stopped": True})
        self.switch(False)
        self.at(date(2027, 1, 13))
        # A new setup and a restart do not change what was missed under the old one.
        self.start(restart=True, funds=["us"])
        self.desk.close()
        self.desk = self.open(public=self, ask=self.ask, study=self.study)
        missed = [{"day": "2027-01-11", "funds": ["us", "world", "bonds"]}, first]
        self.assertEqual(self.status()["weekly"]["missed"], missed)
        self.assertEqual(self.at(date(2027, 1, 20))["weekly"]["missed"], [{"day": "2027-01-19", "funds": ["us"]}, *missed])

    def weekly(self, desk=None):
        found = (desk or self.desk).dispatch("managedStatus", {})["weekly"]
        return found["next"], found["missed"]

    def test_nothing_is_missed_before_the_test_is_locked(self):
        desk = sp.StockPaper(self.home / "new", prices=self.feed)
        self.addCleanup(desk.close)
        desk.dispatch("managedSetup", {"setup": self.status()["setup"], "restart": False})
        desk.dispatch("managedAISwitch", {"on": True})
        self.now = sm.stamp(date(2027, 2, 3), (12, 0))
        self.assertEqual(self.weekly(desk)[1], [])
        desk.dispatch("managedLock", {"confirm": "lock"})
        self.assertEqual(self.weekly(desk), ("2027-02-08", []))

    def test_the_invented_account_has_no_fixed_day(self):
        desk = sp.StockPaper(self.home / "plain", prices=Priced(), public=self, ask=self.ask)
        self.addCleanup(desk.close)
        desk.dispatch("managedSetup", {"setup": self.status()["setup"], "restart": False})
        self.now += 86400
        found = desk.dispatch("managedAISwitch", {"on": True})
        self.assertEqual((found["weekly"], found["toAsk"]), (None, ["us", "world", "bonds"]))


class LockTests(WeeklyCase):
    def desk_without_a_test(self):
        desk = sp.StockPaper(self.home / "new", prices=self.feed, public=self, ask=self.ask, study=self.study)
        self.addCleanup(desk.close)
        desk.dispatch("managedSetup", {"setup": self.status()["setup"], "restart": False})
        desk.dispatch("managedAISwitch", {"on": True})
        return desk

    def test_real_prices_need_a_locked_test(self):
        desk = self.desk_without_a_test()
        self.assertEqual(desk.dispatch("managedStatus", {})["toAsk"], [])
        with self.assertRaisesRegex(ValueError, "Lock the AI's test first"):
            desk.dispatch("managedForecast", {"fund": "us"})
        with patch("analyst.version", side_effect=ValueError("Install the model")), self.assertRaisesRegex(ValueError, "Install"):
            desk.dispatch("managedLock", {"confirm": "lock"})
        with self.assertRaisesRegex(ValueError, "Confirm"):
            desk.dispatch("managedLock", {"confirm": True})
        self.assertEqual(self.asks, [])
        self.assertEqual(len(desk.dispatch("managedLock", {"confirm": "lock"})["toAsk"]), 3)

    def test_the_locked_terms_never_change(self):
        first = self.shown()
        self.assertEqual((first["periods"], first["sure"], first["tries"], first["state"], first["done"]), (52, 95, 1, "running", 0))
        self.assertEqual((first["usual"], first["earliest"]), ({"us": 63, "world": 57, "bonds": 63}, "2031-12-24"))
        with self.assertRaisesRegex(ValueError, "already locked"):
            self.lock()
        with patch.object(ai_test, "PERIODS", 20), patch.object(ai_test, "SURE", 50):
            self.assertEqual(self.shown(), first)
        self.desk.dispatch("managedStop", {"stopped": True})
        self.start(restart=True)
        self.assertEqual(self.shown(), first)
        with sqlite3.connect(self.home / sp.FILES[True]) as db, self.assertRaises(sqlite3.Error):
            db.execute("DELETE FROM events WHERE kind='lock'")
        db.close()

    def test_a_changed_ai_needs_a_new_and_stricter_test(self):
        self.assertFalse(self.desk.dispatch("managedAI", {})["changed"])
        self.digest = "b" * 64
        self.assertTrue(self.desk.dispatch("managedAI", {})["changed"])  # The page then offers a new test.
        with self.assertRaisesRegex(ValueError, "Lock a new test"):
            self.forecast()
        self.assertEqual(self.status()["forecasts"]["rows"], [])
        self.lock()
        self.assertEqual([t["tries"] for t in self.status()["weekly"]["tests"]], [2, 1])
        self.forecast()
        with patch.object(analyst, "SPEC", ["changed"]):
            self.assertTrue(self.status()["weekly"]["changed"])
            with self.assertRaisesRegex(ValueError, "Lock a new test"):
                self.forecast("bonds")

    def test_returning_to_an_old_version_does_not_revive_its_test(self):
        for digest in ("b" * 64, self.digest):
            self.digest = digest
            self.lock()
        self.week()
        self.assertEqual([(t["tries"], t["open"]) for t in self.status()["weekly"]["tests"]], [(3, 1), (2, 0), (1, 0)])

    def test_a_forecast_of_a_real_fund_starts_from_the_fixed_usual_rate(self):
        self.study.usual_rates = se.LONG_RUN
        self.assertEqual(self.forecast("world")["rows"][0]["usual"], 57)

    def test_overlapping_weeks_and_funds_count_once(self):
        self.week()
        for day in (11, 19, 25):
            self.at(date(2027, 1, day))
            self.week()
        found = self.shown()
        self.assertEqual((found["done"], found["open"], found["edge"]), (0, 1, None))
        self.feed.after = self.study.after = 9_500
        self.at(date(2027, 2, 8))
        found = self.desk.dispatch("managedCheck", {})["weekly"]["tests"][0]
        self.assertEqual((found["done"], found["open"]), (1, 0))
        self.week()
        self.assertEqual(self.shown()["open"], 1)
        self.assertEqual(self.shown()["earliest"], "2031-12-24")  # No chance was missed.


class ScoreTests(TestCase):
    BY = {"model": "m", "digest": "d", "rules": "r", "prices": "p"}
    SETUP = {**SETUP, "maxLossPct": 60}

    def rows(self, periods, up=lambda i: True, chance=80, funds=("us", "world", "bonds"), change=lambda i: 3 + i % 3):
        found, day = [], date(2027, 1, 4)
        for i in range(periods):
            due = sm.after(day, 21)
            for fund in funds:
                usual, good = se.LONG_RUN[fund], up(i)
                found.append({"id": 10 + len(found), "fund": fund, "day": str(day), "due": str(due), "by": self.BY, "setup": self.SETUP,
                              "usual": usual, "probability": chance, "tilt": baseline.tilt(chance, usual),
                              "result": {"day": str(due), "up": good, "change": change(i) * (1 if good else -1)}})
            day = ai_test._chance(due)
        return found

    def progress(self, rows, **changes):
        lock = {**ai_test.terms(1, self.BY, 21), "id": 1, **changes}
        return ai_test.progress(lock, rows, sp.POLICY["falls"], date(2027, 1, 4))

    def test_the_result_is_read_once_at_the_end(self):
        us = {"funds": ("us", "world", "bonds"), "up": lambda i: i % 20 > 0}
        self.assertEqual(self.progress(self.rows(51, **us))["state"], "running")
        done = self.progress(self.rows(52, **us))
        self.assertEqual((done["done"], done["earliest"]), (52, None))
        self.assertGreater(done["edge"], 0)
        # Later forecasts cannot rescue or spoil it.
        self.assertEqual(self.progress(self.rows(60, up=lambda i: i % 20 > 0 if i < 52 else False)), done)
        self.assertEqual(self.progress(self.rows(52, up=lambda i: False))["state"], "failed")

    def test_both_measures_must_pass(self):
        good, bad = [1 + i % 2 for i in range(52)], [i % 2 - .5 for i in range(52)]
        self.assertTrue(ai_test.passed(good, good, 95, 1))
        self.assertFalse(ai_test.passed(good, bad, 95, 1))
        self.assertFalse(ai_test.passed(bad, good, 95, 1))

    def test_more_tries_are_stricter(self):
        values = [.3 + (-1) ** i for i in range(52)]
        self.assertGreater(ai_test.low(values, 95, 1), 0)
        self.assertLess(ai_test.low(values, 95, 2), 0)
        # Each try may be wrong half as often as the one before, so all tries together stay under 5%.
        self.assertAlmostEqual(ai_test.low(values, 95, 3), .3 - ai_test._t(1 - .05 / 8, 51) * stdev(values) / 52 ** .5, 9)
        self.assertLess(ai_test.low(values, 95, 5000), ai_test.low(values, 95, 30))
        # Standard tables: 2.0076 for 51 degrees of freedom and 2.0687 for 23.
        self.assertAlmostEqual(ai_test._t(.975, 51), 2.0076, 4)
        self.assertAlmostEqual(ai_test._t(.975, 23), 2.0687, 4)

    def test_a_day_with_a_fund_left_out_starts_no_period(self):
        self.assertEqual(self.progress(self.rows(3, funds=("us", "world")))["open"], 0)
        self.assertEqual(self.progress(self.rows(3, funds=("us", "world")))["done"], 0)
        self.assertEqual(self.progress(self.rows(3), id=99)["done"], 0)

    def test_the_locked_cost_is_kept(self):
        rows = self.rows(52, up=lambda i: i % 20 > 0)
        found = self.progress(rows)
        with patch.object(baseline, "COST", 5), patch.object(over_mix, "__defaults__", (5,)):
            self.assertEqual(self.progress(rows, costPct=.05), found)
        self.assertLess(self.progress(rows, costPct=5)["gain"], found["gain"])

    def test_a_day_with_two_setups_starts_no_period(self):
        rows = self.rows(1)
        self.assertEqual(self.progress(rows)["done"], 1)
        rows[2] = {**rows[2], "setup": {**self.SETUP, "goal": "grow"}}
        self.assertEqual(self.progress(rows)["done"], 0)
        self.assertIsNone(over_mix(rows, sp.POLICY["falls"]))

    def test_an_unscored_period_is_not_skipped(self):
        rows = self.rows(53, up=lambda i: i % 20 > 0)
        rows[0] = {**rows[0], "result": None}
        found = self.progress(rows)
        self.assertEqual((found["state"], found["done"], found["open"]), ("running", 51, 1))

    def test_the_simulation_supports_the_choice(self):
        short, chosen = (ai_test_power.rate(10, n, 150)[2] for n in (24, 52))
        self.assertLess(short, .15)
        self.assertLess(chosen, .3)
        self.assertGreater(ai_test_power.rate(20, 52, 150)[2], .6)
        # An AI that sounds just as sure but knows nothing does not pass.
        self.assertLess(ai_test_power.rate(10, 52, 100, skill=False)[2], .05)
        self.assertGreater(ai_test_power.one_year_bar(52, 150), .1)
