"""The managed account on a temporary ledger. No test makes an external request."""
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

import holdings
import stock_paper as sp
import stock_prices as sm

NOW = 1799074800  # 2027-01-04 15:00 UTC, 10:00 AM on a Monday in New York
SETUP = {"dollars": 10_000, "goal": "balance", "years": 10, "maxLossPct": 40, "reservePct": 5,
         "funds": ["us", "world", "bonds"]}


class Fixed:
    """Prices a test can set. Every fund has 500 shares on each side."""
    id, real, names, source = "invented-1", False, sm.Invented.names, "Test prices"
    look, load = sm.Invented.look, sm.Invented.load

    def __init__(self):
        self.price = {"us": (9_990, 10_000), "world": (4_995, 5_000), "bonds": (7_995, 8_000)}
        self.size, self.halted, self.age, self.rows, self.gone = 500, False, 0, [], set()

    def quotes(self, now):
        return {f: {"bid": b, "ask": a, "bidSize": self.size, "askSize": self.size, "time": now - self.age,
                    "halted": self.halted} for f, (b, a) in self.price.items() if f not in self.gone}

    def actions(self, fund, after, through):
        return [r for f, r in self.rows if f == fund and str(after) < r["day"] <= str(through)]


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home, self.now = Path(temp.name), NOW
        clock = patch("stock_paper._now", side_effect=lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.feed = Fixed()
        self.desk = self.open()

    def open(self, **parts):
        desk = sp.StockPaper(self.home, **{"prices": self.feed, **parts})
        self.addCleanup(desk.close)
        return desk

    def start(self, restart=False, **changes):
        return self.desk.dispatch("managedSetup", {"setup": {**SETUP, **changes}, "restart": restart})

    def status(self):
        return self.desk.dispatch("managedStatus", {})

    def order(self, fund="us", side="buy", shares=10, limit=None):
        limit = limit or (10_000_000 if side == "none" else self.feed.price[fund][side == "buy"])
        return self.desk.dispatch("managedOrder", {"fund": fund, "side": side, "shares": shares, "limit": limit,
                                                   "reason": "Test the arithmetic"})["waiting"][0]

    def approve(self, order):
        return self.desk.dispatch("managedApprove", {"id": order["id"], "approved": True})

    def trade(self, *args, **kwargs):
        return self.approve(self.order(*args, **kwargs))

    def later(self, days):
        self.now += days * 86400
        return self.desk.dispatch("managedCheck", {})


class SetupTests(Case):
    def test_a_new_account_waits_for_setup(self):
        self.assertIsNone(self.status()["setup"])
        with self.assertRaisesRegex(ValueError, "Set up the account first"):
            self.desk.dispatch("managedStop", {"stopped": True})
        s = self.start(funds=["bonds", "us"])
        self.assertEqual((s["cash"], s["equity"], s["setup"]["funds"]), (1_000_000, 1_000_000, ["us", "bonds"]))

    def test_every_field_is_checked(self):
        for bad in (dict(dollars=999), dict(dollars=1_000_001), dict(dollars=5000.5), dict(dollars=True),
                    dict(years=0), dict(maxLossPct=61), dict(reservePct=0), dict(goal="rich"), dict(goal=[]),
                    dict(funds=[]), dict(funds=["us", "us"]), dict(funds=["TSLA"]), dict(funds="us"),
                    dict(extra=1)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.start(**bad)
        self.assertIsNone(self.status()["setup"])

    def test_limits_change_only_by_starting_over_and_the_old_result_stays(self):
        self.start()
        with self.assertRaisesRegex(ValueError, "already set up"):
            self.start(maxLossPct=60)
        self.assertEqual(self.status()["setup"]["maxLossPct"], 40)
        self.now += 86400
        s = self.start(restart=True, dollars=20_000)
        self.assertEqual((s["cash"], len(s["past"]), s["past"][0]["end"]), (2_000_000, 1, 1_000_000))

    def test_stop_and_resume_are_saved(self):
        self.start()
        self.desk.dispatch("managedStop", {"stopped": True})
        self.desk.close()
        self.desk = self.open()
        self.assertTrue(self.status()["stopped"])
        self.assertFalse(self.desk.dispatch("managedStop", {"stopped": False})["stopped"])

    def test_edits_are_found_and_a_backup_restores(self):
        self.start()
        name = self.desk.dispatch("managedBackup", {})["name"]
        self.desk.close()
        db = sqlite3.connect(self.desk.path)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "append-only"):
            db.execute("DELETE FROM events")
        db.execute("DROP TRIGGER lock_events_UPDATE")
        db.execute("UPDATE events SET body=replace(body,'10000','90000') WHERE kind='setup'")
        db.commit()
        db.close()
        self.desk = self.open()
        with self.assertRaisesRegex(ValueError, "did not pass its checks"):
            self.status()
        self.desk.path.unlink()
        (self.home / "backups" / name).rename(self.desk.path)
        self.assertEqual(self.status()["cash"], 1_000_000)

    def test_a_clock_moved_back_is_refused(self):
        self.start()
        self.now -= 60
        with self.assertRaisesRegex(ValueError, "clock moved backwards"):
            self.desk.dispatch("managedStop", {"stopped": True})


class OrderTests(Case):
    def setUp(self):
        super().setUp()
        self.start()

    def test_nothing_fills_before_approval_and_every_cent_is_counted(self):
        order = self.order()
        self.assertEqual((self.status()["cash"], self.status()["positions"]), (1_000_000, []))
        s = self.approve(order)
        self.assertEqual((s["cash"], s["equity"]), (900_000, 999_900))  # The spread costs $1.
        with self.assertRaisesRegex(ValueError, "no longer waiting"):
            self.approve(order)
        self.feed.price["us"] = (11_000, 11_010)
        s = self.trade(side="sell", shares=4)
        # $440 sold. The SEC fee rounds up to 1 cent and the FINRA fee rounds up to 1 cent.
        self.assertEqual((s["cash"], s["fees"], s["realized"]), (943_998, 2, 3_998))
        self.assertEqual(s["positions"], [{"fund": "us", "shares": 6, "cost": 60_000, "value": 66_000}])

    def test_fees_match_a_hand_calculation(self):
        # $1,000,000 sold in 100,000 shares: $20.60, plus $19.50 capped at $9.79.
        self.assertEqual(sp.sale_fees(100_000, 100_000_000, "2027-01-04"), 2_060 + 979)
        self.assertEqual(sp.sale_fees(1_000, 5_000_000, "2027-01-04"), 103 + 20)

    def test_a_sale_pays_the_rates_of_its_own_day(self):
        # FINRA's published table: $0.000232 a share, at most $11.61, from January 1, 2029.
        self.assertEqual(sp.sale_fees(100_000, 100_000_000, "2028-12-31"), 2_060 + 979)
        self.assertEqual(sp.sale_fees(100_000, 100_000_000, "2029-01-01"), 2_060 + 1_161)
        self.assertEqual(sp.sale_fees(1_000, 5_000_000, "2029-01-01"), 103 + 24)
        self.assertEqual(sp.sale_fees(1_000, 5_000_000, "2031-06-01"), 103 + 25)
        for rates in (holdings.SEC, holdings.FINRA):
            starts = [line[0] for line in rates]
            self.assertEqual(starts[0], "")  # The first line has no start, so no earlier sale is left without a rate.
            self.assertEqual(starts, sorted(set(starts)))

    def test_a_record_with_sales_before_and_after_a_rate_change_still_passes(self):
        self.trade()
        first = self.trade(side="sell", shares=4)  # Monday: $399.60 sold, 1 cent to each
        self.assertEqual(first["fees"], 2)
        # An invented SEC rate of 1% from Wednesday on.
        with patch("holdings.SEC", (*holdings.SEC, ("2027-01-06", 1_000_000))):
            self.later(2)
            second = self.trade(side="sell", shares=4)
            self.assertEqual(second["fees"], 2 + 400 + 1)
            self.desk.close()
            self.desk = self.open()  # Opening replays every sale and works its fee out again.
            self.assertEqual(self.status()["fees"], 403)

    def test_a_worse_price_fills_nothing_and_a_better_one_is_used(self):
        order = self.order()
        self.feed.price["us"] = (10_090, 10_100)
        s = self.approve(order)
        self.assertEqual((s["cash"], s["history"][0]["state"]), (1_000_000, "missed"))
        order = self.order()
        self.feed.price["us"] = (9_490, 9_500)
        self.assertEqual(self.approve(order)["cash"], 905_000)

    def test_only_what_is_on_offer_fills(self):
        self.feed.size = 3
        s = self.trade()
        self.assertEqual((s["history"][0]["filled"], s["positions"][0]["shares"]), (3, 3))
        order = self.order()
        self.feed.size = 0
        self.assertEqual(self.approve(order)["history"][0]["note"], sp.MISSES["size"])

    def test_old_halted_and_after_hours_prices_never_fill(self):
        order = self.order()
        self.feed.age = 61
        with self.assertRaisesRegex(ValueError, "too old"):
            self.approve(order)
        self.feed.age, self.feed.halted = 0, True
        with self.assertRaisesRegex(ValueError, "halted"):
            self.approve(order)
        self.feed.halted = False
        self.now += 7 * 3600
        with self.assertRaisesRegex(ValueError, "expired"):
            self.approve(order)
        order = self.order()
        with self.assertRaisesRegex(ValueError, "market is closed"):
            self.approve(order)
        self.assertEqual(self.status()["positions"], [])

    def test_order_limits(self):
        for words, kwargs in (("25% of the account", dict(shares=26)), ("more shares than you hold", dict(side="sell")),
                              ("Borrowing", dict(shares=101))):
            with self.subTest(words=words), self.assertRaisesRegex(sp.Blocked, words):
                self.order(**kwargs)
        self.assertEqual(len(self.status()["denied"]), 3)
        for bad in (dict(shares=0), dict(shares=1.5), dict(shares=True), dict(limit=-1), dict(fund="TSLA"), dict(side="short")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.order(**{"limit": 10_000, **bad})

    def test_the_acceptable_loss_and_the_reserve_cap_what_is_bought(self):
        for _ in range(2):
            self.trade(shares=24)
        # $4,800 in stocks could lose 55%, about $2,640. Another $2,400 passes the 40% limit.
        self.trade(shares=24)
        with self.assertRaisesRegex(sp.Blocked, "very bad market"):
            self.order(shares=5)
        self.start(restart=True, maxLossPct=60, reservePct=50, funds=["bonds"])
        self.trade("bonds", shares=31)
        self.trade("bonds", shares=31)
        with self.assertRaisesRegex(sp.Blocked, "50% cash reserve"):
            self.order("bonds", shares=1)
        with self.assertRaisesRegex(sp.Blocked, "does not allow"):
            self.order("us", shares=1)

    def test_a_loss_blocks_buying_but_never_selling(self):
        for _ in range(3):
            self.trade(shares=24)
        self.later(1)
        self.feed.price["us"] = (9_000, 9_010)  # 72 shares lose about $713, over 5%.
        self.assertIn("Daily loss limit", self.desk.dispatch("managedCheck", {})["limits"]["blocked"])
        with self.assertRaisesRegex(sp.Blocked, "Daily loss limit"):
            self.order("bonds", shares=1)
        self.trade(side="sell", shares=1)
        self.assertEqual(self.later(1)["limits"]["blocked"], "")
        self.feed.price["us"] = (8_500, 8_510)
        self.assertIn("Weekly loss limit", self.later(1)["limits"]["blocked"])
        self.assertEqual(self.later(7)["limits"]["blocked"], "")
        self.feed.price["us"] = (4_300, 4_310)
        self.later(1)
        self.assertIn("as much as you said", self.later(8)["limits"]["blocked"])

    def test_stop_cancels_waiting_orders_and_blocks_new_ones(self):
        order = self.order()
        self.desk.dispatch("managedStop", {"stopped": True})
        with self.assertRaisesRegex(ValueError, "no longer waiting"):
            self.approve(order)
        for side in ("buy", "sell"):
            with self.assertRaisesRegex(sp.Blocked, "stopped"):
                self.order(side=side)

    def test_dividends_go_to_whoever_held_before_the_day(self):
        self.trade()
        self.feed.rows = [("us", {"kind": "dividend", "day": "2027-01-05", "micros": 1_234_500})]
        self.assertEqual(self.status()["income"], 0)
        self.now += 86400
        s = self.trade()  # Bought on the day itself, so only the first ten shares are paid.
        self.assertEqual((s["income"], s["cash"]), (1_235, 1_000_000 - 200_000 + 1_235))
        self.assertEqual(self.later(1)["income"], 1_235)
        # A dividend that the service reports late still uses the shares held at the time.
        self.feed.rows.append(("us", {"kind": "dividend", "day": "2027-01-05", "micros": 1_000_000}))
        self.assertEqual(self.later(1)["income"], 1_235)  # Same day and kind, so it is never paid twice.
        self.feed.rows.append(("bonds", {"kind": "dividend", "day": "2027-01-06", "micros": 1_000_000}))
        self.assertEqual(self.later(1)["income"], 1_235)

    def test_a_recovery_does_not_lift_the_daily_limit(self):
        self.start(restart=True, maxLossPct=60, funds=["us", "bonds"])
        for _ in range(3):
            self.trade(shares=24)
        self.feed.price["us"] = (9_000, 9_010)
        self.assertIn("Daily loss limit", self.later(1)["limits"]["blocked"])
        self.feed.price["us"] = (9_990, 10_000)
        self.assertIn("Daily loss limit", self.later(0)["limits"]["blocked"])
        with self.assertRaisesRegex(sp.Blocked, "Daily loss limit"):
            self.order("bonds", shares=1)
        self.assertEqual(self.later(1)["limits"]["blocked"], "")

    def test_a_purchase_under_an_older_loss_rule_stays_readable(self):
        self.start(restart=True, maxLossPct=60, funds=["us", "bonds"])
        for _ in range(3):
            self.trade(shares=24)
        self.feed.price["us"] = (9_000, 9_010)
        self.later(1)
        self.feed.price["us"] = (9_990, 10_000)
        losses = sp._Book.losses
        with patch.object(sp._Book, "losses", lambda book: {**losses(book), "dayHit": False}):
            self.trade("bonds", shares=1)  # As the first version allowed.
        self.desk.close()
        self.desk = self.open()
        self.assertEqual(len(self.status()["positions"]), 2)
        self.assertTrue(self.desk.dispatch("managedBackup", {})["name"])
        with self.assertRaisesRegex(sp.Blocked, "Daily loss limit"):
            self.order("bonds", shares=1)

    def test_a_split_keeps_the_value_and_pays_part_shares(self):
        self.trade(shares=11)
        self.order(shares=1)
        self.feed.rows = [("us", {"kind": "split", "day": "2027-01-05", "new": 3, "old": 2})]
        self.feed.price["us"] = (6_660, 6_670)
        s = self.later(1)
        self.assertEqual((s["positions"][0]["shares"], s["positions"][0]["cost"], s["income"], s["realized"]),
                         (16, 106_667, 0, 3_330 - 3_333))
        self.assertIn("split its shares", s["history"][0]["note"])
        self.assertEqual(s["equity"], 1_000_000 - 110_000 + 3_330 + 16 * 6_660)

    def test_a_reverse_split_can_turn_every_share_into_cash(self):
        self.trade(shares=3)
        self.feed.rows = [("us", {"kind": "split", "day": "2027-01-05", "new": 1, "old": 10})]
        self.feed.price["us"] = (99_900, 100_000)
        s = self.later(1)
        self.assertEqual((s["positions"], s["cash"]), ([], 1_000_000 - 30_000 + 29_970))
        self.assertEqual((s["income"], s["realized"]), (0, -30))

    def test_a_closed_fund_pays_out_and_cannot_be_bought(self):
        self.trade("world")
        self.feed.rows = [("world", {"kind": "closed", "day": "2027-01-05", "micros": 12_345_678})]
        self.feed.gone = {"world"}
        s = self.later(1)
        self.assertEqual((s["positions"], s["cash"], s["realized"]), ([], 950_000 + 12_346, 12_346 - 50_000))
        with self.assertRaisesRegex(sp.Blocked, "has closed"):
            self.order("world", limit=5_000)

    def test_a_crossed_price_is_refused(self):
        self.feed.price["us"] = (10_010, 10_000)
        with self.assertRaisesRegex(ValueError, "do not make sense"):
            self.desk.dispatch("managedCheck", {})

    def test_orders_survive_a_restart_and_a_backup(self):
        self.trade()
        before = self.status()
        name = self.desk.dispatch("managedBackup", {})["name"]
        self.desk.close()
        self.desk.path.unlink()
        (self.home / "backups" / name).rename(self.desk.path)
        self.desk = self.open()
        self.assertEqual(self.status(), before)

    def test_real_prices_cannot_enter_this_ledger(self):
        self.feed.id = "other"
        with self.assertRaisesRegex(ValueError, "their own ledger"):
            self.open()
        self.feed.real = True
        real = self.open()
        self.assertNotEqual(real.path, self.desk.path)
        # Even a file moved by hand is refused.
        self.desk.close()
        self.desk.path.rename(real.path)
        with self.assertRaisesRegex(ValueError, "did not pass its checks"):
            real.dispatch("managedStatus", {})

    def test_a_slow_price_reply_does_not_hold_up_the_stop_button(self):
        def slow(first, now):
            worker = threading.Thread(target=self.desk.dispatch, args=("managedStop", {"stopped": True}))
            worker.start()
            worker.join(5)
            self.assertFalse(worker.is_alive())
            return sm.Invented.look(self.feed, first, now)
        order = self.order()
        with patch.object(self.feed, "look", slow), self.assertRaisesRegex(ValueError, "no longer waiting"):
            self.approve(order)
        self.assertTrue(self.status()["stopped"])


class PriceTests(unittest.TestCase):
    def test_hours_match_the_exchange_calendar(self):
        # From the NYSE notice for 2026 to 2028.
        closed = """2026-01-01 2026-01-19 2026-02-16 2026-04-03 2026-05-25 2026-06-19 2026-07-03 2026-09-07 2026-11-26
            2026-12-25 2027-01-01 2027-01-18 2027-02-15 2027-03-26 2027-05-31 2027-06-18 2027-07-05 2027-09-06
            2027-11-25 2027-12-24 2028-01-17 2028-02-21 2028-04-14 2028-05-29 2028-06-19 2028-07-04 2028-09-04
            2028-11-23 2028-12-25""".split()
        self.assertEqual(sorted(str(d) for y in (2026, 2027, 2028) for d in sm.holidays(y)), closed)
        day, early = sm.date(2026, 1, 1), []
        while day.year < 2029:
            if sm.session(day) and sm.closing(day) == sm.EARLY:
                early.append(str(day))
            day += sm.timedelta(days=1)
        self.assertEqual(early, ["2026-11-27", "2026-12-24", "2027-11-26", "2028-07-03", "2028-11-24"])

    def test_open_and_close_in_both_seasons(self):
        for day, start in ((sm.date(2027, 1, 4), 1799073000), (sm.date(2027, 7, 6), 1814880600)):
            self.assertEqual(sm.stamp(day, sm.OPEN), start)
            self.assertFalse(sm.is_open(start - 1))
            self.assertTrue(sm.is_open(start))
            self.assertFalse(sm.is_open(start + 6 * 3600 + 1800))
            self.assertEqual(sm.next_close(start), start + 23_400)

    def test_invented_prices_repeat_and_never_use_real_names(self):
        a, b = sm.Invented(), sm.Invented()
        b.closes("us", NOW - 90 * 86400)
        self.assertEqual(a.quotes(NOW), b.quotes(NOW))
        self.assertEqual(a.closes("us", NOW)[-1][0], "2026-12-31")  # Today's close is not shown early.
        self.assertTrue(all(name.startswith("DEMO-") for name in a.names.values()))
        paid = a.actions("bonds", sm.date(2026, 1, 1), sm.date(2026, 12, 31))
        self.assertEqual(len(paid), 4)

    def test_invented_prices_run_a_whole_year(self):
        with tempfile.TemporaryDirectory() as home, patch("stock_paper._now") as clock:
            clock.return_value = NOW
            desk = sp.StockPaper(home)
            self.addCleanup(desk.close)
            desk.dispatch("managedSetup", {"setup": SETUP, "restart": False})
            for fund in sp.FUNDS:
                s = desk.dispatch("managedOrder", {"fund": fund, "side": "buy", "shares": 10, "limit": 30_000 // 2,
                                                   "reason": "Hold for a year"})
                desk.dispatch("managedApprove", {"id": s["waiting"][0]["id"], "approved": True})
            for week in range(1, 53):
                clock.return_value = NOW + week * 7 * 86400
                s = desk.dispatch("managedCheck", {})
            self.assertGreater(s["income"], 0)
            self.assertEqual(len(s["positions"]), 3)
            desk.close()


if __name__ == "__main__":
    unittest.main()
