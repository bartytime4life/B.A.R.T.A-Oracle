"""The fixed New York high rule, on made-up prices."""
from pathlib import Path
from datetime import datetime, timezone
import re
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import evening
import kalshi
import kalshi_weather as weather
import nyc_high
from kalshi_links import Forecasts
from test_kalshi import listing, market
import test_kalshi_paper as paper

RULES = "Synthetic high recorded at New York City (CLINYC) according to The Weather Company."
STRIKES = [["less", None, 40], ["between", 40, 41], ["between", 42, 43], ["between", 44, 45],
           ["between", 46, 47], ["greater", 47, None]]


def event(prices, strikes=STRIKES):
    """`prices` are Yes bid and ask per contract."""
    return [{"ticker": f"KXHIGHNY-30JAN01-{i}", "strike": s, "bid": b, "ask": a, "primary": RULES}
            for i, (s, (b, a)) in enumerate(zip(strikes, prices))]


def fair(high, spread=100):
    result = []
    for strike in STRIKES:
        mid = round(weather.chance(high, *weather.span(strike)) * 10_000)
        result.append((max(1, mid - spread), min(9999, mid + spread)))
    return result


class RuleTests(unittest.TestCase):
    def test_fair_prices_give_no_order(self):
        for high in (38, 43, 47):
            self.assertIsNone(nyc_high.decide(high, event(fair(high)), 100)["order"])

    def test_edge_is_the_worst_history_after_fees(self):
        prices = fair(43)
        prices[2] = (900, 1000)
        order = nyc_high.decide(43, event(prices), 100)["order"]
        worst = min(weather.chance(43, 42, 43, h) for h in ("all", "2014", "2015"))
        self.assertEqual((order["ticker"][-1], order["side"], order["limit"], order["count"]), ("2", "yes", 1000, 50))
        # Fee on 50 contracts at 10 cents: 0.07 x 50 x 0.1 x 0.9 = $0.315, or 0.63 cents each.
        self.assertAlmostEqual(order["edge"], worst * 10_000 - 1000 - 63)

    def test_minimum_edge_is_exact(self):
        worst = min(weather.chance(43, 42, 43, h) for h in ("all", "2014", "2015")) * 10_000
        found = []
        for price in range(500, 3000):
            only = [(None, None)] * 6
            only[2] = (None, price)
            order = nyc_high.decide(43, event(only), 0)["order"]
            found.append(order is not None)
            self.assertEqual(found[-1], worst - price >= 500, price)
        self.assertIn(True, found)
        self.assertIn(False, found)

    def test_no_side_uses_the_highest_yes_chance(self):
        only = [(None, None)] * 6
        only[0] = (6000, None)
        order = nyc_high.decide(43, event(only), 100)["order"]
        self.assertEqual((order["side"], order["limit"]), ("no", 4000))
        self.assertEqual(order["chance"], 1 - max(weather.chance(43, None, 39, h) for h in nyc_high.HISTORIES))

    def test_prices_outside_the_band_are_ignored(self):
        only = [(None, None)] * 6
        only[2] = (None, 499)
        self.assertIsNone(nyc_high.decide(43, event(only), 100)["order"])

    def test_new_york_clock_around_both_changes(self):
        def at(*utc):
            return nyc_high.when(int(datetime(*utc, tzinfo=timezone.utc).timestamp()))
        self.assertEqual([at(2027, *t)["state"] for t in
                          ((3, 13, 18, 59), (3, 13, 19), (3, 14, 17, 59), (3, 14, 18),
                           (11, 6, 17, 59), (11, 6, 18), (11, 7, 18, 59), (11, 7, 19))],
                         ["early", "open"] * 4)
        self.assertEqual([at(2027, 7, 1, h)["day"] for h in (3, 4)], ["2027-07-01", "2027-07-02"])
        self.assertEqual([at(2027, 1, 1, h)["day"] for h in (4, 5)], ["2027-01-01", "2027-01-02"])

    def test_changed_settlement_rules_skip_the_day(self):
        contracts = event([(900, 1000)] * 6)
        contracts[3]["primary"] = contracts[3]["primary"].replace("The Weather Company", "Another source")
        self.assertIn("changed", nyc_high.decide(43, contracts, 100)["why"])

    def test_list_order_does_not_change_the_choice(self):
        contracts = event([(900, 1000)] * 6)
        self.assertEqual(nyc_high.decide(43, contracts, 100), nyc_high.decide(43, contracts[::-1], 100))

    def test_unclear_ranges_skip_the_day(self):
        cheap = [(900, 1000)] * 6
        for strikes in (STRIKES[:-1], STRIKES[1:], STRIKES[:2] + STRIKES[3:], STRIKES[:2] + [["between", 41, 43]]
                        + STRIKES[3:], STRIKES[:2] + [["custom", 42, 43]] + STRIKES[3:], []):
            with self.subTest(strikes=strikes):
                self.assertIsNone(nyc_high.decide(43, event(cheap, strikes), 100)["order"])

    def test_text_to_lock_fits(self):
        text = (Path(nyc_high.__file__).parent / "docs/NYC-HIGH-PROTOCOL.md").read_text(encoding="utf-8")
        rules = re.search(r"```text\n(.*?)\n```", text, re.S)[1]
        self.assertTrue(rules.startswith(nyc_high.VERSION) and len(rules) <= 2000)


class DailyStepTests(unittest.TestCase):
    """The paper clock starts on 2030-01-01 at 00:00 UTC, which is 7 PM on December 31 in New York."""
    for _name in ("open", "approve"):
        locals()[_name] = getattr(paper.PaperOrderTests, _name)
    CASE = {"case": "CP55-2030-01-01-afternoon", "day": "2030-01-01", "lead": "afternoon", "high": 43,
            "registered": "2029-12-31T20:10:00.000000Z", "receipt": "a" * 64}

    def setUp(self):
        self.asks = dict.fromkeys(range(6), "0.9700")
        self.asks[2] = "0.1000"
        paper.PaperOrderTests.setUp(self)
        self.no, self.yes = [["0.9000", "500.00"]], []
        self.cases = {self.CASE["case"]: self.CASE}
        held = patch.object(weather, "locked_cases", side_effect=lambda _home: self.cases)
        held.start()
        self.addCleanup(held.stop)
        self.desk._forecasts = Forecasts(self.home, lambda: [])

    def rows_now(self):
        result = []
        for i, (kind, floor, cap) in enumerate(STRIKES):
            ask = self.asks[i]
            result.append(market(f"KXHIGHNY-30JAN01-{i}", rules_primary=RULES, strike_type=kind, floor_strike=floor,
                                 cap_strike=cap, yes_bid_dollars="0.0000", yes_ask_dollars=ask,
                                 no_bid_dollars=f"{1 - float(ask):.4f}", no_ask_dollars="1.0000",
                                 yes_bid_size_fp="0.00", yes_ask_size_fp="500.00"))
        return result

    def reply(self, url):
        self.calls.append(url)
        if "/series/" in url:
            return {"series": {"ticker": "KXHIGHNY", "fee_type": "quadratic", "fee_multiplier": 1}}
        if "/orderbook" in url:
            return {"orderbook_fp": {"yes_dollars": self.yes, "no_dollars": self.no}}
        if "?" in url:
            return listing(*self.rows_now())
        return {"market": next(r for r in self.rows_now() if r["ticker"] == url.rsplit("/", 1)[1])}

    def apply(self):
        return self.desk.dispatch("paperRule", {"optIn": True})

    def test_it_writes_one_order_and_never_a_second(self):
        done = self.apply()
        order = done["waiting"][0]
        self.assertEqual((order["market"]["ticker"], order["side"], order["count"], order["limit"], order["strategy"]),
                         ("KXHIGHNY-30JAN01-2", "yes", 50, 1000, "NYC high NYH1"))
        self.assertEqual((order["forecast"]["case"], done["rule"]["state"], done["positions"]),
                         (self.CASE["case"], "done", []))
        calls = len(self.calls)
        with self.assertRaisesRegex(ValueError, "already recorded"):
            self.apply()
        self.assertEqual(self.approve(order["id"])["filledNow"], 50)
        with self.assertRaisesRegex(ValueError, "already recorded"):
            self.apply()
        self.assertGreater(calls, 0)

    def test_a_day_without_an_edge_is_recorded_once(self):
        self.asks[2] = "0.9700"
        done = self.apply()
        self.assertEqual((done["waiting"], len(done["skips"]), done["rule"]["state"]), ([], 1, "done"))
        self.assertIn("edge", done["skips"][0]["why"])
        self.asks[2] = "0.1000"
        with self.assertRaisesRegex(ValueError, "already recorded"):
            self.apply()
        self.now += 86400
        status = self.desk.dispatch("paperStatus", {})
        self.assertEqual((status["rule"]["state"], status["rule"]["skipped"]), ("open", 1))

    def test_missing_forecast(self):
        self.cases = {}
        self.assertIn("missing", self.apply()["skips"][0]["why"])
        self.assertEqual(self.calls, [])

    def test_hours(self):
        self.now -= 6 * 3600  # 1 PM
        with self.assertRaisesRegex(ValueError, "between 2 and 6 PM"):
            self.apply()
        self.now += 2 * 3600  # 3 PM, before the forecast locks
        self.cases = {}
        with self.assertRaisesRegex(ValueError, "not locked yet"):
            self.apply()
        self.assertEqual(self.desk.dispatch("paperStatus", {})["skips"], [])
        self.now += 5 * 3600  # 8 PM
        self.assertIn("8 PM", self.apply()["skips"][0]["why"])
        self.assertEqual(self.calls, [])

    def during_quote(self, action):
        """Do something while Kalshi's answer for the order is on its way."""
        quote = self.desk._reader.quote

        def slow(ticker):
            self.desk._reader.quote = quote
            action()
            return quote(ticker)
        self.desk._reader.quote = slow

    def test_a_second_window_cannot_write_a_second_order(self):
        self.during_quote(self.apply)
        with self.assertRaisesRegex(ValueError, "already recorded"):
            self.apply()
        status = self.desk.dispatch("paperStatus", {})
        self.assertEqual((len(status["waiting"]), status["skips"]), (1, []))

    def late_prices(self, wait):
        self.now += 3599  # 7:59:59 PM
        day = self.desk.dispatch("paperStatus", {})["rule"]["event"]
        self.during_quote(lambda: setattr(self, "now", self.now + wait))
        done = self.apply()
        self.assertEqual((done["waiting"], done["skips"][0]["event"]), ([], day))
        self.assertIn("after 8 PM", done["skips"][0]["why"])

    def test_prices_after_the_cutoff_skip_the_day(self):
        self.late_prices(2)

    def test_prices_after_midnight_skip_the_day_they_were_for(self):
        self.late_prices(5 * 3600)

    def test_a_stopped_account_skips_and_locking_allows_a_counted_look(self):
        self.desk.dispatch("paperStop", {"stopped": True})
        self.assertIn("stopped", self.apply()["skips"][0]["why"])
        self.desk.dispatch("paperStop", {"stopped": False})
        locked = self.desk.dispatch("paperRules", {"strategy": nyc_high.STRATEGY, "rules": "Synthetic"})
        self.assertEqual(locked["rule"]["state"], "open")
        self.assertEqual(len(self.apply()["waiting"]), 1)


class EveningTests(unittest.TestCase):
    """The switch uses the same step as the button, once an evening."""
    for _name in ("open", "rows_now", "reply", "CASE"):
        locals()[_name] = getattr(DailyStepTests, _name)

    def setUp(self):
        DailyStepTests.setUp(self)
        self.switch = self.new()

    def new(self):
        return evening.Evening(SimpleNamespace(orders=self.desk, fleet_home=self.home))

    def ready(self):
        self.desk.dispatch("paperRules", {"strategy": nyc_high.STRATEGY, "rules": "The fixed rule"})
        self.switch.dispatch("eveningSwitch", {"on": True})
        self.now += 15 * 60  # 7:15 PM, clear of the weather checks. The page would show the button too by now.

    def test_it_is_off_at_first_and_needs_locked_rules(self):
        self.assertEqual(self.switch.dispatch("evening", {}), {"on": False, "locked": False})
        with self.assertRaisesRegex(ValueError, "Lock the rules first"):
            self.switch.dispatch("eveningSwitch", {"on": True})
        self.desk.dispatch("paperRules", {"strategy": nyc_high.STRATEGY, "rules": "The fixed rule"})
        self.assertFalse(self.switch.tick())
        self.assertEqual(self.calls, [])
        for payload in ({}, {"on": 1}, {"on": True, "x": 1}):
            with self.assertRaises(ValueError):
                self.switch.dispatch("eveningSwitch", payload)

    def test_one_order_an_evening_that_waits_for_the_owner(self):
        self.ready()
        self.assertTrue(self.switch.tick())
        status = self.desk.dispatch("paperStatus", {})
        self.assertEqual((len(status["waiting"]), status["positions"]), (1, []))
        asked = len(self.calls)
        self.now += 600
        self.assertFalse(self.switch.tick())
        self.assertFalse(self.new().tick())  # Also after a restart
        self.assertEqual(len(self.calls), asked)

    def test_the_order_is_the_one_the_button_writes(self):
        self.ready()
        self.switch.tick()
        auto = self.desk.dispatch("paperStatus", {})["waiting"][0]
        other = self.home / "button"
        desk = paper.kp.PaperOrders(other, kalshi.KalshiReader(), Forecasts(other, lambda: []))
        self.addCleanup(desk.close)
        desk.dispatch("paperRules", {"strategy": nyc_high.STRATEGY, "rules": "The fixed rule"})
        button = desk.dispatch("paperRule", {"optIn": True})["waiting"][0]
        for name in ("side", "count", "limit", "strategy", "reason", "forecast", "maxCost", "expires"):
            self.assertEqual(auto[name], button[name], name)

    def test_a_failed_attempt_is_not_repeated(self):
        self.ready()
        with patch.object(self.desk._reader, "series", side_effect=kalshi.Unavailable("Could not reach Kalshi.")) as asked:
            with self.assertRaises(kalshi.Unavailable):
                self.switch.tick()
            self.now += 600
            self.assertFalse(self.switch.tick())
        self.assertEqual(asked.call_count, 1)
        rule = self.desk.dispatch("paperStatus", {})["rule"]
        self.assertEqual((rule["state"], self.switch.pending(rule["event"])), ("open", False))  # The first page shows the button.

    def test_it_waits_for_the_forecast_and_the_weather_checks(self):
        self.now -= 4 * 3600
        self.ready()  # 3:15 PM
        self.cases = {}
        self.assertFalse(self.switch.tick())
        self.cases = {self.CASE["case"]: self.CASE}
        self.now += 22 * 60  # 3:37 PM, just before a weather check
        self.assertFalse(self.switch.tick())
        self.assertEqual(self.calls, [])
        self.now += 10 * 60
        self.assertTrue(self.switch.tick())

    def test_a_missing_forecast_is_recorded_after_six(self):
        self.ready()
        self.cases = {}
        self.assertTrue(self.switch.tick())
        self.assertEqual(self.desk.dispatch("paperStatus", {})["rule"]["why"], "The afternoon forecast is missing.")
        self.assertEqual(self.calls, [])

    def test_a_damaged_setting_is_off(self):
        self.ready()
        for text in ("[", "{}", '{"on": 1, "tried": ""}'):
            self.switch.path.write_text(text, encoding="utf-8")
            self.assertFalse(self.switch.tick())


if __name__ == "__main__":
    unittest.main()
