"""The fixed asking day of the real price account. The prices and the model are stand-ins."""
from datetime import date

import stock_paper as sp
import stock_prices as sm
from test_stock_forecasts import ForecastCase, Priced


class Real(Priced):
    """A second price service, so the account keeps a separate file and a weekly schedule."""
    id, real = "test-real-1", True


class WeeklyCase(ForecastCase):
    def setUp(self):
        super().setUp()
        self.desk.close()
        self.study, self.feed = self.feed, Real()
        self.desk = self.open(public=self, ask=self.ask, study=self.study)
        self.start(maxLossPct=60)
        self.switch(True)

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
        self.assertEqual((len(self.asks), self.status()["weekly"]), (3, {"next": "2027-01-11", "missed": []}))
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

    def test_nothing_is_missed_before_the_ai_was_first_turned_on(self):
        desk = sp.StockPaper(self.home / "new", prices=self.feed)
        self.addCleanup(desk.close)
        desk.dispatch("managedSetup", {"setup": self.status()["setup"], "restart": False})
        self.now += 30 * 86400
        self.assertEqual(desk.dispatch("managedStatus", {})["weekly"]["missed"], [])
        self.now = sm.stamp(date(2027, 2, 3), (12, 0))
        desk.dispatch("managedAISwitch", {"on": True})
        self.assertEqual(desk.dispatch("managedStatus", {})["weekly"], {"next": "2027-02-08", "missed": []})

    def test_the_invented_account_has_no_fixed_day(self):
        desk = sp.StockPaper(self.home / "plain", prices=Priced(), public=self, ask=self.ask)
        self.addCleanup(desk.close)
        desk.dispatch("managedSetup", {"setup": self.status()["setup"], "restart": False})
        self.now += 86400
        found = desk.dispatch("managedAISwitch", {"on": True})
        self.assertEqual((found["weekly"], found["toAsk"]), (None, ["us", "world", "bonds"]))
