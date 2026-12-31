"""The weekly work of the real price account. Prices, sources and the model are stand-ins."""
import ast
from datetime import date
import inspect
from pathlib import Path
import sqlite3
from unittest.mock import patch

import linux_desktop
import stock_job as sj
import stock_paper as sp
import stock_prices as sm
from test_stock_forecasts import reply
from test_stock_weekly import WeeklyCase

MONDAY, NEXT = date(2027, 1, 4), date(2027, 1, 11)


class JobCase(WeeklyCase):
    def setUp(self):
        super().setUp()
        self.told, self.warned = [], []
        self.job = self.new_job()
        self.desk.dispatch("managedJob", {"on": True})

    def new_job(self):
        return sj.Job(self.desk, self.told.append, self.warned.append)

    def reopen(self):
        self.desk.close()
        self.desk = self.open(public=self, ask=self.ask, study=self.study)
        self.job = self.new_job()

    def found(self):
        return self.status()["job"]

    def steps(self, run=0):
        return {name: (result, words) for name, result, words in self.found()["runs"][run]["steps"]}

    def approve_all(self):
        while waiting := self.status()["waiting"]:
            self.approve(waiting[0])


class WeekTests(JobCase):
    def test_one_week_from_prices_to_waiting_orders(self):
        self.answer = reply(probability=90)
        self.assertTrue(self.job.tick())
        s, run = self.status(), self.found()["runs"][0]
        self.assertEqual([x[:2] for x in run["steps"]], [[n, "done"] for n in sj.STEPS])
        self.assertEqual((run["state"], run["kind"], len(self.asks)), ("done", "week", 3))
        self.assertEqual((self.told, s["positions"]), ([len(s["waiting"])], []))
        plan = s["plans"][run["plan"]]
        for order in s["waiting"]:
            self.assertEqual(order["plan"]["saved"], plan["id"])
        self.assertEqual((plan["run"], set(plan["quotes"])), (run["id"], set(sp.FUNDS)))
        self.assertEqual(self.found()["next"], "2027-01-11")
        self.assertFalse(self.job.tick())  # Once a week

    def test_it_waits_for_ten_o_clock_and_for_the_switch(self):
        self.at(MONDAY, (9, 45))
        self.assertFalse(self.job.tick())
        self.at(MONDAY, (10, 0))
        self.desk.dispatch("managedJob", {"on": False})
        self.assertFalse(self.job.tick())
        self.assertEqual(self.found()["runs"], [])

    def test_it_keeps_clear_of_the_weather_study(self):
        for minute in range(60):
            busy = 8 <= minute <= 14 or 38 <= minute <= 44
            self.assertTrue(sj.quiet(minute * 60) or not busy)
        self.at(MONDAY, (10, 40))
        self.assertFalse(self.job.tick())
        self.at(MONDAY, (10, 45))
        self.assertTrue(self.job.tick())

    def test_a_restart_or_a_second_copy_does_nothing_twice(self):
        self.job.tick()
        before = self.status()["waiting"]
        self.reopen()
        self.assertFalse(self.job.tick())
        self.assertEqual((self.status()["waiting"], len(self.asks)), (before, 3))
        with self.assertRaisesRegex(ValueError, "already done"):
            self.desk.job_begin(str(MONDAY))

    def test_a_restart_halfway_picks_up_what_is_left(self):
        def crash(*seen):
            if len(self.asks) == 1:
                raise RuntimeError("power cut")
            return self.ask(*seen)
        self.desk._ask = crash
        with self.assertRaises(RuntimeError):
            self.job.tick()
        self.assertIsNone(self.desk.live)
        self.reopen()
        self.assertTrue(self.job.tick())
        self.assertEqual([r["state"] for r in self.found()["runs"]], ["done", "halfway"])
        self.assertEqual((len(self.asks), len(self.status()["forecasts"]["rows"])), (3, 3))

    def test_a_failed_source_is_tried_again_and_then_the_plain_mix_is_used(self):
        with patch.object(self, "load", side_effect=ValueError("US Treasury yields could not be loaded.")):
            self.desk._public = self
            self.assertTrue(self.job.tick())
            self.assertEqual((self.found()["runs"][0]["state"], self.status()["waiting"]), ("retry", []))
            self.assertFalse(self.job.tick())  # Not before half an hour
            for clock in ((10, 30), (11, 0)):
                self.at(MONDAY, clock)
                self.assertTrue(self.job.tick())
        self.assertEqual(self.found()["runs"][0]["state"], "done")
        self.assertEqual(self.steps()["evidence"], ("failed", "US Treasury yields could not be loaded."))
        self.assertTrue(self.status()["waiting"])
        self.assertFalse(self.status()["plans"][self.found()["runs"][0]["plan"]]["tilted"])
        self.assertEqual(self.found()["missed"], [])

    def test_a_half_finished_ai_week_uses_only_the_plain_mix(self):
        self.answer = reply(probability=90)
        def ask(*seen):
            if len(self.asks) == 1:
                raise ValueError("The local AI model did not finish.")
            return self.ask(*seen)
        self.desk._ask = ask
        for clock in ((10, 0), (10, 30), (11, 0)):
            self.at(MONDAY, clock)
            self.job.tick()
        run = self.found()["runs"][0]
        self.assertEqual((run["state"], len(self.status()["forecasts"]["rows"])), ("done", 1))
        self.assertFalse(self.status()["plans"][run["plan"]]["tilted"])

    def test_turning_the_job_off_ends_it_before_the_next_question(self):
        def ask(*seen):
            self.desk.dispatch("managedJob", {"on": False})
            return self.ask(*seen)
        self.desk._ask = ask
        self.job.tick()
        self.assertEqual((len(self.asks), self.found()["runs"][0]["state"]), (1, "stopped"))

    def test_a_daily_score_is_tried_again(self):
        self.answer = reply(probability=90)
        self.job.tick()
        with patch.object(self.study, "load", side_effect=ValueError("Down")), patch.object(self.study, "closes", return_value=[]):
            self.at(date(2027, 2, 4))
            self.job.tick()
            self.assertEqual(self.found()["runs"][0]["state"], "retry")
        self.at(date(2027, 2, 4), (10, 30))
        self.assertTrue(self.job.tick())
        self.assertEqual(self.steps()["scores"], ("done", "3"))

    def test_a_saved_plan_keeps_the_prices_it_was_made_with(self):
        plan = self.desk.dispatch("managedPlan", {})["plan"]
        self.feed.price["us"] = (9_991, 10_001)
        order = self.desk.dispatch("managedPlanOrders", {"plan": plan["id"]})["waiting"][0]
        self.assertEqual(self.status()["plans"][order["plan"]["saved"]]["quotes"]["us"]["ask"], 10_000)

    def test_a_source_that_recovers_is_used(self):
        self.answer = reply(probability=90)
        with patch.object(self.study, "load", side_effect=ValueError("Down")):
            self.job.tick()
        self.at(MONDAY, (10, 30))
        self.job.tick()
        self.assertTrue(self.status()["plans"][self.found()["runs"][0]["plan"]]["tilted"])

    def test_no_view_and_no_test_still_make_a_plan(self):
        self.answer = reply(probability=63)
        self.job.tick()
        self.assertTrue(self.status()["waiting"])
        self.switch(False)
        self.at(NEXT)
        self.job.tick()
        self.assertEqual(self.steps()["ai"], ("skipped", "The AI is off."))
        self.assertEqual(self.steps()["plan"][0], "done")

    def test_a_week_without_prices_is_missed_and_never_filled_in(self):
        with patch.object(self.feed, "look", side_effect=ValueError("Alpaca is down")):
            self.job.tick()
        self.assertEqual(self.steps()["prices"], ("failed", "Alpaca is down"))
        self.at(date(2027, 1, 5))
        self.assertTrue(self.job.tick())  # A daily check, not the week's work
        self.assertEqual((self.found()["runs"][0]["kind"], self.status()["waiting"], self.asks), ("day", [], []))
        self.at(date(2027, 1, 20))
        self.assertEqual(self.found()["missed"], [{"day": "2027-01-19", "why": "closed"}, {"day": "2027-01-11", "why": "closed"},
                                                  {"day": "2027-01-04", "why": "failed"}])

    def test_a_stopped_account_does_nothing_until_the_owner_resumes_it(self):
        self.desk.dispatch("managedStop", {"stopped": True})
        self.assertFalse(self.job.tick())
        self.at(NEXT)
        self.assertFalse(self.job.tick())
        self.assertEqual(self.found()["missed"], [{"day": "2027-01-04", "why": "stopped"}])
        self.desk.dispatch("managedStop", {"stopped": False})
        self.assertTrue(self.job.tick())

    def test_a_stop_in_the_middle_ends_the_work(self):
        def ask(*seen):
            self.desk.dispatch("managedStop", {"stopped": True})
            return self.ask(*seen)
        self.desk._ask = ask
        self.job.tick()
        self.assertEqual((self.found()["runs"][0]["state"], self.status()["waiting"], self.told), ("stopped", [], []))

    def test_the_market_holiday_moves_the_week_to_tuesday(self):
        self.at(date(2027, 1, 18))
        self.assertFalse(self.job.tick())
        self.at(date(2027, 1, 19))
        self.job.tick()
        self.assertEqual(self.found()["runs"][0]["kind"], "week")

    def test_waiting_orders_are_left_alone(self):
        order = self.order()
        self.job.tick()
        self.assertEqual([o["id"] for o in self.status()["waiting"]], [order["id"]])
        self.assertEqual(self.steps()["plan"][0], "skipped")
        self.assertEqual(self.told, [])

    def test_the_daily_check_scores_a_forecast_that_is_due(self):
        self.answer = reply(probability=90)
        self.job.tick()
        self.study.after = 9_500
        self.at(date(2027, 2, 4))
        self.job.tick()
        self.assertEqual(self.steps()["scores"], ("done", "3"))

    def test_a_new_setup_does_not_repeat_the_week(self):
        self.job.tick()
        self.start(restart=True)
        self.assertFalse(self.job.tick())


    def test_an_expired_order_is_not_shown_as_cancelled(self):
        self.job.tick()
        self.at(NEXT)
        self.desk.dispatch("managedStop", {"stopped": True})
        self.assertEqual({o["state"] for o in self.status()["history"]}, {"expired"})


    def test_old_forecasts_stay_in_the_record_and_behind_their_orders(self):
        self.answer = reply(probability=90)
        self.job.tick()
        first = self.status()["waiting"][0]["plan"]["forecast"]
        self.study.after = 8_000
        self.at(date(2027, 2, 4))
        self.job.tick()
        book = self.desk._read()
        old = dict(book.forecasts.rows)
        for n in range(70):  # Many later forecasts, none scored yet
            book.forecasts.rows[1000 + n] = {**old[first], "id": 1000 + n, "result": None}
        self.assertEqual((len(book.forecasts.status()["rows"]), book.forecasts.status()["record"]), (60, {"right": 0, "wrong": 3}))
        self.assertEqual(book.status(self.now)["forecasts"]["rows"][-1]["id"], min(old))


class HelpTests(JobCase):
    def down(self):
        return patch.object(self.feed, "look", side_effect=ValueError("Alpaca is down"))

    def test_a_normal_week_asks_for_no_help(self):
        self.job.tick()
        for day, clock in ((MONDAY, (16, 0)), (date(2027, 1, 5), (10, 0)), (date(2027, 1, 5), (18, 0))):
            self.at(day, clock)
            self.job.tick()
        self.assertEqual(self.warned, [])

    def test_one_failure_that_fixes_itself_is_not_mentioned(self):
        with self.down():
            self.job.tick()
        self.at(MONDAY, (10, 30))
        self.job.tick()
        self.assertEqual((self.warned, self.found()["runs"][0]["state"]), ([], "done"))

    def test_the_second_failure_is_told_once_while_there_is_time(self):
        with self.down():
            for clock, warned in (((10, 0), []), ((10, 30), ["failed"]), ((11, 0), ["failed"]), ((15, 45), ["failed"])):
                self.at(MONDAY, clock)
                self.assertTrue(self.job.tick())
                self.assertEqual(self.warned, warned)
        for clock in ((16, 0), (17, 0)):
            self.at(MONDAY, clock)
            self.job.tick()
        self.assertEqual(self.warned, ["failed", "missed"])

    def test_the_first_failure_is_told_when_no_try_is_left(self):
        self.at(MONDAY, (15, 45))
        with self.down():
            self.job.tick()
        self.assertEqual(self.warned, ["failed"])

    def test_an_ai_that_keeps_failing_is_told_before_the_plain_mix_is_used(self):
        with patch.object(self.desk, "_ask", side_effect=ValueError("The local AI model did not answer.")):
            for clock, warned, told in (((10, 0), [], 0), ((10, 30), ["failed"], 0), ((11, 0), ["failed"], 1)):
                self.at(MONDAY, clock)
                self.job.tick()
                self.assertEqual((self.warned, len(self.told)), (warned, told))

    def test_a_missed_week_is_told_once_after_a_late_start(self):
        self.at(date(2027, 1, 6))
        self.job.tick()
        self.job.tick()
        self.assertEqual(self.warned, ["missed"])
        self.at(date(2027, 1, 12))
        self.job.tick()
        self.assertEqual(self.warned, ["missed", "missed"])  # The week of January 11 was missed as well.

    def test_the_owner_stopping_the_account_is_no_reason_for_a_note(self):
        self.desk.dispatch("managedStop", {"stopped": True})
        self.at(MONDAY, (16, 0))
        self.job.tick()
        self.desk.dispatch("managedStop", {"stopped": False})
        self.desk.dispatch("managedJob", {"on": False})
        self.at(NEXT, (16, 0))
        self.job.tick()
        self.assertEqual(self.warned, [])

    def test_an_unexpected_error_waits_half_an_hour_and_is_told(self):
        with patch.object(self.desk, "job_check", side_effect=KeyError("bid")):
            with self.assertRaises(KeyError):
                self.job.tick()
            self.now += 60
            self.assertFalse(self.job.tick())
            self.at(MONDAY, (10, 30))
            with self.assertRaises(KeyError):
                self.job.tick()
        self.assertEqual((self.warned, len(self.found()["runs"])), (["failed"], 2))
        self.at(MONDAY, (11, 0))
        self.assertTrue(self.job.tick())
        self.assertEqual(self.found()["runs"][0]["state"], "done")

    def test_the_pause_starts_when_a_slow_try_fails(self):
        def slow():
            self.now += 40 * 60
            raise KeyError("bid")
        with patch.object(self.desk, "job_check", side_effect=slow):
            with self.assertRaises(KeyError):
                self.job.tick()
            self.now += 20 * 60  # 11:00, outside the quiet minutes
            self.assertFalse(self.job.tick())
        self.assertEqual(len(self.found()["runs"]), 1)

    def test_opening_oracle_again_does_not_repeat_a_note(self):
        with self.down():
            for clock in ((10, 0), (10, 30), None, (11, 0), (11, 30)):
                if clock is None:
                    self.job = sj.Job(self.desk, self.told.append, self.warned.append)
                    continue
                self.at(MONDAY, clock)
                self.job.tick()
        self.assertEqual(self.warned, ["failed"])
        self.at(MONDAY, (17, 0))
        for damaged in (False, False, True):
            if damaged:  # An unreadable file repeats a note rather than hiding one.
                self.desk.path.with_name("managed-notes.json").write_text("[", encoding="utf-8")
            self.job = sj.Job(self.desk, self.told.append, self.warned.append)
            self.job.tick()
        self.assertEqual(self.warned, ["failed", "missed", "missed"])


class PowerTests(JobCase):
    def test_it_can_only_write_its_own_kinds_of_record(self):
        self.assertFalse(sj.KINDS & {"fill", "reject", "miss", "setup", "stop", "ai", "job", "lock"})
        order = self.order()
        for kind, data in (("fill", {"order": order["id"], "approved": True, "shares": 1, "price": 10_000, "fees": 0}),
                           ("setup", self.status()["setup"]), ("lock", {}), ("ai", {"on": True}), ("job", {"on": True}),
                           ("stop", {"stopped": False}), ("reject", {"order": order["id"]})):
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "may not do this"):
                self.desk._write(lambda *_: [(kind, data)], job=True)
        self.assertEqual(self.status()["waiting"], [order])

    def test_every_write_of_the_job_is_limited(self):
        """The job reaches the ledger only through these methods, and each one writes with job=True."""
        used = {n.attr for n in ast.walk(ast.parse(Path(sj.__file__).read_text(encoding="utf-8")))
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "desk"}
        self.assertEqual(used, {"job_begin", "job_end", "job_check", "job_evidence", "job_forecast", "job_plan",
                                "job_copy", "to_ask", "_read", "now"})
        with patch.object(self.desk, "_write", wraps=self.desk._write) as write:
            self.job.tick()
        self.assertGreater(write.call_count, 5)
        for call in write.call_args_list:
            bound = inspect.signature(sp.StockPaper._write).bind(None, *call.args, **call.kwargs)
            self.assertIs(bound.arguments.get("job"), True)

    def test_months_of_work_never_buy_anything(self):
        day = MONDAY
        for _ in range(12):
            self.at(day)
            self.job.tick()
            day = sm.after(day, 1)
        self.assertEqual((self.status()["positions"], self.status()["cash"]), ([], 1_000_000))
        with sqlite3.connect(self.home / sp.FILES[True]) as db:
            kinds = {k for k, in db.execute("SELECT DISTINCT kind FROM events")}
        db.close()
        self.assertEqual(kinds - sj.KINDS, {"init", "setup", "ai", "lock", "job"})

    def test_only_the_owner_turns_it_on_and_only_with_real_prices(self):
        plain = sp.StockPaper(self.home / "plain")
        self.addCleanup(plain.close)
        plain.dispatch("managedSetup", {"setup": self.status()["setup"], "restart": False})
        with self.assertRaisesRegex(ValueError, "real price account"):
            plain.dispatch("managedJob", {"on": True})
        self.assertIsNone(plain.dispatch("managedStatus", {})["job"])
        self.assertFalse(sj.Job(plain).tick())

    def test_the_desktop_note_has_no_amounts(self):
        self.assertNotIn("$", inspect.getsource(linux_desktop.notify) + str(linux_desktop.NEEDS_HELP))
        with patch.dict("sys.modules", {"gi.repository": None}), patch("builtins.print"):
            linux_desktop.notify(2)  # A missing desktop is not an error.
            linux_desktop.notify_help("failed")
            linux_desktop.notify_help("missed")


class FreshCardTests(JobCase):
    def test_a_moved_price_gives_a_fresh_card(self):
        self.job.tick()
        old = self.status()["waiting"][0]
        count = len(self.status()["waiting"])
        bid, ask = self.feed.price[old["fund"]]
        self.feed.price[old["fund"]] = (bid * 103 // 100, ask * 103 // 100)
        s = self.approve(old)
        self.assertEqual((s["positions"], len(s["waiting"])), ([], count))
        new = next(o for o in s["waiting"] if o["plan"].get("after") == old["id"])
        self.assertGreater(new["limit"], old["limit"])
        self.assertLess(new["shares"], old["shares"])  # A quarter of the account is still the most.
        self.assertEqual(new["expires"], old["expires"])
        self.approve(new)
        self.assertEqual(len(self.status()["positions"]), 1)

    def test_an_order_the_owner_wrote_keeps_its_limit(self):
        order = self.order()
        self.feed.price["us"] = (10_990, 11_000)
        self.assertEqual(self.approve(order)["waiting"], [])

    def test_the_card_says_what_cut_the_order(self):
        self.job.tick()
        s = self.status()
        for o in s["plans"][s["job"]["runs"][0]["plan"]]["orders"]:
            self.assertEqual(o["shares"], min(o["caps"].values()))


class CopyTests(JobCase):
    def names(self):
        return sorted(p.name for p in (self.home / "backups").glob("*"))

    def test_a_copy_is_made_when_something_changed_and_restores(self):
        self.assertIsNone(self.found()["copied"])
        self.assertTrue(self.job.copy())
        self.assertEqual(self.found()["copied"], self.now)
        self.assertFalse(self.job.copy())
        self.at(MONDAY, (10, 45))
        self.job.tick()
        self.assertFalse(self.job.copy())  # Too soon after the last one
        self.at(MONDAY, (16, 30))
        self.assertTrue(self.job.copy())
        self.at(date(2027, 1, 5), (9, 0))
        self.assertFalse(self.job.copy())  # Nothing new
        self.assertEqual(len(self.names()), 2)
        self.at(MONDAY, (16, 31))
        before = self.status()
        self.desk.close()
        (self.home / "backups" / self.names()[-1]).replace(self.desk.path)
        self.reopen()
        self.assertEqual({**self.status(), "job": 0}, {**before, "job": 0})
        self.assertEqual(self.found()["runs"], before["job"]["runs"])

    def test_a_change_in_the_same_second_as_a_copy_is_copied_later(self):
        self.at(MONDAY, (10, 45))
        self.assertTrue(self.job.copy())
        self.desk.dispatch("managedStop", {"stopped": True})
        self.at(MONDAY, (17, 45))
        self.assertTrue(self.job.copy())
        self.at(date(2027, 1, 5), (9, 0))
        self.assertFalse(self.job.copy())  # One more copy settles it.

    def test_only_old_automatic_copies_are_dropped(self):
        own = self.desk.dispatch("managedBackup", {})["name"]
        with patch.object(sp, "COPIES", 2):
            day, made = MONDAY, []
            for _ in range(4):
                self.at(day)
                self.job.tick()
                self.assertTrue(self.job.copy())
                made += [n for n in self.names() if n not in made and n != own]
                day = sm.after(day, 1)
        self.assertEqual(self.names(), sorted([own, *made[-2:]]))

    def test_a_failed_copy_leaves_the_old_ones(self):
        self.job.copy()
        kept = self.names()
        self.at(NEXT)
        self.job.tick()
        check = sp._replay

        def damaged(db, rules):
            if "backups" in db.execute("PRAGMA database_list").fetchone()[2]:
                raise ValueError("The copy did not pass its checks.")
            return check(db, rules)
        with patch.object(sp, "COPIES", 1), patch.object(sp, "_replay", side_effect=damaged):
            with self.assertRaisesRegex(ValueError, "did not pass"):
                self.job.copy()
        self.assertEqual((self.names(), self.job.copy()), (kept, False))  # It waits before another try.

    def test_no_copy_while_the_weekly_work_is_off(self):
        self.desk.dispatch("managedJob", {"on": False})
        self.assertFalse(self.job.copy())
        self.assertEqual(self.names(), [])
