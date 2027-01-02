"""The rules of the allocation study on this month's prices. Invented prices, no outside request."""
from datetime import date, timedelta
import unittest
from unittest.mock import Mock

import allocation
import oracle
import stock_feed
import stock_prices as market
import strategies as st
from unittest.mock import patch

TODAY = date(2027, 1, 20)
NOW = market.stamp(TODAY, (12, 0))


def prices(monthly, start=100.0, last=date(2027, 1, 19)):
    """Daily closes that change only on the last session of each month, from October 2025 on."""
    rows, price, day = [], start, date(2025, 10, 1)
    changes = iter(monthly)
    while day <= last:
        if market.session(day):
            if market.after(day, 1).month != day.month:
                price *= 1 + next(changes, 0)
            rows.append([str(day), price])
        day += timedelta(days=1)
    return rows


CALM = [0.01, 0.012] * 8
BILLS = [0.003] * 16


class RuleTests(unittest.TestCase):
    def test_a_steady_rise_is_all_stocks_for_every_rule(self):
        found = st.today(prices(CALM), prices(BILLS), NOW)
        self.assertEqual((found["month"], found["through"]), (202701, 202611))
        self.assertEqual(found["rules"], dict.fromkeys(st.RULES, 1))
        self.assertEqual((len(found["levels"]), found["levels"][-1][0]), (11, 202611))
        self.assertGreater(found["levels"][-1][1], found["average"])

    def test_a_fall_moves_trend_and_momentum_to_cash(self):
        found = st.today(prices([0.01] * 10 + [-0.15, -0.1, -0.08, -0.05]), prices(BILLS), NOW)
        self.assertEqual((found["rules"]["Trend"], found["rules"]["Momentum"]), (0, 0))
        self.assertEqual(found["rules"]["Blend"], round(found["rules"]["Volatility"] / 2, 4))
        self.assertAlmostEqual(found["rules"]["Volatility"], 0.1 / found["swing"], 2)
        self.assertLess(found["year"], found["cash"])

    def test_the_last_month_is_skipped_like_in_the_study(self):
        base = st.today(prices(CALM), prices(BILLS), NOW)
        crash = CALM[:14] + [-0.5]  # December 2026
        self.assertEqual(st.today(prices(crash), prices(BILLS), NOW), base)

    def test_it_matches_the_study_month_by_month(self):
        changes = [0.03, -0.05, 0.04, 0.02, -0.07, 0.01, 0.06, -0.02, -0.03, 0.05, -0.04, 0.02, 0.01, -0.06, 0.03]
        found = st.today(prices(changes), prices(BILLS), NOW)
        months = list(allocation.months(202511, 202701))
        series = {m: (e, 0.003) for m, e in zip(months, [*changes[1:], 0])}
        study = dict(zip(allocation.RULES, allocation.signals(series)[202701]))
        self.assertEqual(found["rules"], {r: round(study[r], 4) for r in st.RULES})

    def test_too_few_months_are_refused(self):
        with self.assertRaisesRegex(ValueError, "too few"):
            st.today(prices(CALM)[60:], prices(BILLS), NOW)
        with self.assertRaisesRegex(ValueError, "too few"):
            st.today(prices(CALM), [], NOW)

    def test_it_asks_only_when_pressed_and_keeps_the_answer(self):
        ask = Mock(return_value={st.STOCKS: prices(CALM), st.BILLS: prices(BILLS)})
        desk = st.Strategies(ask)
        desk.now = lambda: NOW
        for wrong in ({}, {"optIn": False}, {"optIn": True, "symbol": "X"}):
            with self.assertRaises(ValueError):
                desk.dispatch("strategyToday", wrong)
        ask.assert_not_called()
        self.assertEqual(desk.dispatch("strategyToday", {"optIn": True}), desk.dispatch("strategyToday", {"optIn": True}))
        ask.assert_called_once_with(["SPY", "BIL"])
        with self.assertRaisesRegex(ValueError, "desktop app"):
            st.Strategies().dispatch("strategyToday", {"optIn": True})

    def test_the_helper_is_asked_for_more_months(self):
        with patch("stock_feed.ask", return_value={}) as ask:
            stock_feed.history(["SPY", "BIL"], dict, longer=True)
        self.assertEqual(ask.call_args.args, ("alpaca", "longer", "SPY", "BIL"))

    def test_nothing_that_forecasts_or_trades_reads_it(self):
        root = oracle.Path(oracle.__file__).parent
        self.assertEqual([p.name for p in root.glob("*.py") if "from strategies" in p.read_text("utf-8") or "import strategies" in p.read_text("utf-8")], ["oracle.py"])


if __name__ == "__main__":
    unittest.main()
