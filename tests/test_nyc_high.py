"""The fixed New York high rule, on made-up prices."""
from pathlib import Path
import re
import unittest

import kalshi_weather as weather
import nyc_high

STRIKES = [["less", None, 40], ["between", 40, 41], ["between", 42, 43], ["between", 44, 45],
           ["between", 46, 47], ["greater", 47, None]]


def event(prices, strikes=STRIKES):
    """`prices` are Yes bid and ask per contract."""
    return [{"ticker": f"KXHIGHNY-30JAN01-{i}", "strike": s, "bid": b, "ask": a}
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


if __name__ == "__main__":
    unittest.main()
