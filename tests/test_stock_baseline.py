"""The plain mix and the index fund, on prices a test can set."""
import unittest

import baseline as b
import stock_paper as sp
from test_stock_paper import Case, NOW, SETUP

FALLS = sp.POLICY["falls"]


class MixTests(unittest.TestCase):
    def mix(self, **changes):
        return b.mix({**SETUP, **changes}, FALLS)

    def test_goal_years_reserve_and_funds_shape_the_mix(self):
        self.assertEqual(self.mix(maxLossPct=60), {"us": 42, "world": 18, "bonds": 34})
        self.assertEqual(self.mix(goal="protect"), {"us": 21, "world": 9, "bonds": 64})
        self.assertEqual(self.mix(years=1), {"us": 14, "world": 6, "bonds": 74})
        self.assertEqual(self.mix(funds=["bonds"]), {"bonds": 94})
        self.assertEqual(self.mix(funds=["us"], maxLossPct=60), {"us": 60})
        self.assertEqual(self.mix(funds=["world"], goal="protect", reservePct=90), {"world": 9})

    def test_every_setup_stays_inside_the_acceptable_loss_and_the_reserve(self):
        for goal in b.GOAL:
            for years in (1, 3, 40):
                for loss in (5, 17, 30, 60):
                    for reserve in (1, 50, 90):
                        for funds in (["us"], ["world"], ["bonds"], ["us", "bonds"], ["us", "world", "bonds"]):
                            found = self.mix(goal=goal, years=years, maxLossPct=loss, reservePct=reserve, funds=funds)
                            self.assertEqual(list(found), funds)
                            self.assertTrue(all(w >= 0 for w in found.values()))
                            self.assertLessEqual(sum(found.values()), 100 - reserve - b.SPARE)
                            self.assertLessEqual(sum(w * FALLS[f] for f, w in found.items()), loss * 100)


class CompareTests(Case):
    def setUp(self):
        super().setUp()
        self.start(maxLossPct=60)

    def test_a_trade_counts_its_cost_at_once(self):
        s = self.trade()
        self.assertEqual((s["compare"]["rows"]["account"]["end"], s["equity"]), (999_900, 999_900))

    def rows(self):
        return self.status()["compare"]["rows"]

    def test_both_start_from_the_same_prices_and_pay_the_spread(self):
        # Mix: 42 US, 36 world, 42 bonds. Index: 100 US shares.
        rows = self.rows()
        self.assertEqual(rows["account"]["end"], 1_000_000)
        self.assertEqual(rows["mix"]["end"], 1_000_000 - 42 * 10 - 36 * 5 - 42 * 5)
        self.assertEqual(rows["index"]["end"], 999_000)

    def test_the_index_fund_reinvests_dividends_and_never_churns(self):
        self.feed.rows = [("us", {"kind": "dividend", "day": "2027-01-05", "micros": 1_500_000})]
        for _ in range(3):
            s = self.later(1)
        # $150 paid buys one more share at $100 and leaves $50.
        self.assertEqual(s["compare"]["rows"]["index"]["end"], 101 * 9_990 + 5_000)

    def test_the_mix_waits_for_a_five_point_drift(self):
        self.feed.price["us"] = (11_000, 11_010)
        before = 1_000_000 - 42 * 10_000 - 36 * 5_000 - 42 * 8_000
        self.assertEqual(self.later(1)["compare"]["rows"]["mix"]["end"], before + 42 * 11_000 + 36 * 4_995 + 42 * 7_995)
        self.feed.price["us"] = (13_000, 13_010)  # 48.6% of the account, so it sells back to 42%.
        self.later(1)
        self.feed.price["us"] = (6_500, 6_510)
        kept = before + 42 * 6_500 + 36 * 4_995 + 42 * 7_995
        self.assertGreater(self.later(1)["compare"]["rows"]["mix"]["end"], kept)

    def test_nothing_trades_while_the_market_is_closed(self):
        self.now = NOW + 8 * 3600
        self.start(restart=True)
        self.assertEqual({r["end"] for r in self.rows().values()}, {1_000_000})
        self.now = NOW + 86400
        self.assertLess(self.later(0)["compare"]["rows"]["index"]["end"], 1_000_000)

    def test_a_late_split_drops_the_comparison_and_keeps_the_account(self):
        self.later(1)
        self.feed.price["us"] = (5_000, 5_010)
        self.feed.rows = [("us", {"kind": "dividend", "day": "2027-01-06", "micros": 5_000_000})]
        self.later(1)  # The index fund reinvests that day.
        self.feed.rows.append(("us", {"kind": "split", "day": "2027-01-05", "new": 2, "old": 1}))
        s = self.later(1)
        self.assertNotIn("index", s["compare"]["rows"])
        self.assertEqual(s["cash"], 1_000_000)

    def test_largest_drop(self):
        self.assertEqual(b.drop([110, 88, 120, 119], 100), 20)
        self.assertEqual(b.drop([], 100), 0)


if __name__ == "__main__":
    unittest.main()
