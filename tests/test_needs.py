"""The list of what needs the owner. Every row is shown for its own reason and leaves when that is gone."""
from datetime import date, datetime, timedelta, timezone
import json
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import field55
import kalshi
import kalshi_paper as kp
import needs
import stock_feed
import stock_prices as sm
from stock_second import AWAY, EMPTY
from test_forward55 import fake
from test_kalshi import market
from test_kalshi_paper import FEE
from test_stock_job import JobCase, MONDAY

AT = datetime(2027, 1, 7, 7, 10, tzinfo=timezone.utc)  # The made-up report for January 6 is out.
SATURDAY = date(2027, 1, 9)
FINE = {"state": "ok", "problem": "", "behind": None}


@unittest.skipUnless(sys.platform == "linux", "Part of the Linux desktop app")
class NeedsCase(JobCase):
    def setUp(self):
        super().setUp()
        self.keys, self.ai, self.copied, self.new, self.timer = {}, {"problem": "", "changed": False}, dict(FINE), None, "active"
        self.evening, self.quiet = False, None
        self.notes = []
        self.orders = kp.PaperOrders(self.home, kalshi.KalshiReader(), SimpleNamespace(weather_case=lambda case: self.case))
        self.addCleanup(self.orders.close)
        self.case = None
        for item in (patch.object(field55, "scheduler", lambda *_: self.timer), patch("kalshi_paper._now", lambda: self.now),
                     patch.object(type(self.desk), "_managedAI", lambda *_: self.ai)):
            item.start()
            self.addCleanup(item.stop)
        self.needs = self.new_needs()

    def new_needs(self):
        key = lambda service: {"state": "saved", "message": "", **self.keys.get(service, {})}
        return needs.Needs(SimpleNamespace(
            fleet_home=self.home, market=self.desk, orders=self.orders, connections=SimpleNamespace(_stock_key=key),
            copies=SimpleNamespace(status=lambda: self.copied), evening=SimpleNamespace(pending=lambda _: self.evening), arena=SimpleNamespace(stalled=lambda _: self.quiet),
            app=SimpleNamespace(status=lambda: {"new": self.new})), self.notes.append)

    def at(self, day, clock=(10, 0)):
        self.now = sm.stamp(day, clock)

    def look(self):
        return self.needs.dispatch("needs", {"fresh": True})

    def rows(self):
        found = self.look()
        self.assertEqual(found["unknown"], [])
        return [r["kind"] for r in found["rows"]]

    def row(self, kind):
        return next(r for r in self.look()["rows"] if r["kind"] == kind)

    def collect(self, at):
        field55.collect(self.home, fake, lambda: at)
        self.now = int(at.timestamp())
        self.needs._save("seen", "week", "2027-01-04")  # These tests are not about the missed week.


class RowTests(NeedsCase):
    def test_nothing_needs_the_owner_and_the_next_thing_is_named(self):
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.look()["next"], {"at": sm.stamp(date(2027, 1, 5), (10, 0)), "what": "Daily price check"})
        self.at(SATURDAY)
        self.assertEqual(self.look()["next"], {"at": sm.stamp(date(2027, 1, 11), (10, 0)), "what": "Weekly work"})
        self.desk.dispatch("managedJob", {"on": False})
        self.assertIsNone(self.look()["next"])

    def test_the_weather_checks(self):
        self.timer = "off"
        self.assertEqual(self.rows(), [])  # The study never started on this computer.
        self.assertFalse((self.home / "forward55").exists())
        self.collect(AT)
        found = self.row("weather")
        self.assertEqual((found["button"], found["do"], found["at"]), ("Turn checks back on", "weatherOn", int(AT.timestamp())))
        self.assertEqual(found["cost"], "Tonight’s weather forecast can’t be scored after a gap of more than 65 minutes.")
        self.timer = "active"
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.look()["next"]["what"], "Weather check")
        self.now += 65 * 60
        self.assertEqual(self.rows(), [])
        self.now += 1
        self.assertEqual(self.row("weather")["do"], "weatherNow")
        self.collect(AT + timedelta(minutes=90))
        self.assertEqual(self.rows(), [])
        self.timer = "unavailable"  # The timer can't be asked, but a fresh good check shows that it works.
        self.assertEqual(self.rows(), [])
        self.now += 66 * 60
        self.assertEqual(self.row("weather")["do"], "weatherOn")

    def test_a_check_that_was_refused_is_not_a_good_one(self):
        self.collect(AT)

        def broken(url):
            raise TimeoutError
        later = AT + timedelta(minutes=70)
        field55.collect(self.home, broken, lambda: later)
        self.now = int(later.timestamp())
        self.assertEqual(self.row("weather")["at"], int(AT.timestamp()))

    def test_a_failed_week_until_it_is_opened_or_works(self):
        with patch.object(self, "load", side_effect=ValueError("US Treasury yields could not be loaded.")), patch("stock_job.TRIES", 9):
            for clock in ((10, 0), (10, 30)):
                self.at(MONDAY, clock)
                self.job.tick()
        self.assertEqual(self.warned, ["failed"])  # The list and the desktop note use the same fact.
        found = self.row("week")
        self.assertIn("January 4 did not finish", found["text"])
        again = self.needs.dispatch("needsSeen", {"day": found["day"]})
        self.assertEqual(again["rows"], [])
        self.needs._save("seen", "week", None)
        self.at(MONDAY, (11, 0))
        self.job.tick()
        self.assertEqual(self.rows(), [])

    def test_a_missed_week_until_it_is_opened(self):
        self.at(date(2027, 1, 5))
        found = self.row("week")
        self.assertIn("The week of January 4 was missed.", found["text"])
        self.assertIn("never filled in", found["cost"])
        self.needs.dispatch("needsSeen", {"day": "2027-01-04"})
        self.assertEqual((self.rows(), self.new_needs().look()["rows"]), ([], []))  # Also after a restart
        for day in ("2027-01-03", "2027-01-12", "x", 5):
            with self.assertRaises(ValueError):
                self.needs.dispatch("needsSeen", {"day": day})

    def test_a_stopped_account_is_not_a_missed_week(self):
        self.desk.dispatch("managedStop", {"stopped": True})
        self.at(date(2027, 1, 5))
        self.assertEqual(self.rows(), [])

    def week_done(self):
        self.job.tick()
        self.approve_all()

    def test_what_the_next_week_needs_only_shortly_before_it(self):
        self.week_done()
        self.keys["eodhd"] = {"state": "none"}
        self.at(date(2027, 1, 7))
        self.assertEqual(self.rows(), [])
        self.at(SATURDAY)
        found = self.row("soon")
        self.assertEqual((found["text"], found["do"], found["service"], found["step"]), ("The EODHD key is missing.", "key", "eodhd", "eodhd"))
        self.keys["eodhd"] = {"state": "attention", "message": "The password store is locked."}
        self.assertEqual(self.row("soon")["do"], "connections")
        self.keys.clear()
        self.assertEqual(self.rows(), [])
        self.ai = {"problem": "Start Ollama.", "changed": False}
        self.assertEqual((self.row("soon")["text"], self.row("soon")["step"]), ("Start Ollama.", "model"))
        self.ai = {"problem": "", "changed": True}
        self.assertEqual(self.row("soon")["step"], "setup")
        self.ai["changed"] = False
        self.assertEqual(self.rows(), [])

    def test_a_refused_key_until_one_is_accepted(self):
        self.addCleanup(setattr, stock_feed, "heard", stock_feed.heard)
        stock_feed.heard = self.needs.heard

        def helper(code, out=b"{}"):
            with patch("stock_feed.subprocess.run", return_value=SimpleNamespace(returncode=int(bool(code)), stderr=code.encode(), stdout=out)):
                try:
                    stock_feed.ask("alpaca", self.command, env={})
                except ValueError:
                    pass
        self.command = "look"
        helper("auth")
        self.assertEqual((self.row("keys")["button"], self.row("keys")["at"]), ("Connections", self.now))
        self.assertIn("Alpaca did not accept", self.row("keys")["text"])
        helper("failed")  # A problem on the way says nothing about the key.
        self.command = "status"
        helper("")  # Nor does a look at whether it is saved.
        self.assertEqual(self.rows(), ["keys"])
        self.command = "look"
        helper("")
        self.assertEqual(self.rows(), [])
        self.needs.heard("kalshi", needs.REFUSED["kalshi"])
        self.assertIn("Kalshi balance", self.new_needs().look()["rows"][0]["cost"])
        self.needs.heard("kalshi")
        self.assertEqual(self.rows(), [])

    def test_a_week_that_failed_for_a_refused_key_is_shown_once(self):
        self.feed.gone = set()
        with patch.object(self.feed, "look", side_effect=ValueError(needs.REFUSED["alpaca"])):
            for clock in ((10, 0), (10, 30)):
                self.at(MONDAY, clock)
                self.job.tick()
        self.needs.heard("alpaca", needs.REFUSED["alpaca"])
        self.assertEqual(self.rows(), ["keys"])

    def test_the_second_copies(self):
        self.copied = {"state": "none", "problem": "", "behind": None}
        self.assertEqual(self.row("nocopies")["button"], "Choose the folder")
        behind = {"name": "weather journal", "at": self.now - 90_000}
        self.copied = {"state": "problem", "problem": AWAY, "behind": behind}
        found = self.row("copies")
        self.assertEqual((found["text"], found["button"], found["at"]), (AWAY, "Try again", behind["at"]))
        self.assertIn("weather journal", found["cost"])
        self.copied["problem"] = EMPTY
        self.assertEqual(self.row("copies")["button"], "Choose the folder")
        self.copied = {"state": "old", "problem": "", "behind": behind}
        self.assertIn("more than a day old", self.row("copies")["text"])
        self.copied = dict(FINE)
        self.assertEqual(self.rows(), [])

    def test_an_arena_that_brings_nothing(self):
        for kind, words, cost in (("rules", "asked nothing", "Lock the new ones"), ("questions", "asked nothing", "never filled in"), ("answers", "answered nothing", "usual rate")):
            with self.subTest(kind):
                self.quiet = kind, self.now
                found = self.row("arena")
                self.assertEqual((found["do"], found["at"]), ("arena", self.now))
                self.assertIn(words, found["text"])
                self.assertIn(cost, found["cost"])
        self.needs.notes()
        self.assertEqual(self.notes, [])  # No money and no test of the account depends on it.
        self.quiet = None
        self.assertEqual(self.rows(), [])
        self.needs.server.arena = None
        self.assertEqual(self.rows(), [])

    def test_a_new_version(self):
        self.new = {"name": "1.127", "later": False}
        self.assertEqual(self.row("version")["text"], "Oracle 1.127 is ready.")
        self.new["later"] = True
        self.assertEqual(self.rows(), [])

    def test_tonights_order_only_between_the_lock_and_eight(self):
        self.week_done()
        self.orders.dispatch("paperStatus", {})
        self.at(MONDAY, (15, 0))
        self.case = {"high": 40}
        self.assertEqual(self.rows(), [])  # The rules are not locked yet.
        self.orders.dispatch("paperRules", {"strategy": "NYC high NYH1", "rules": "The fixed rule"})
        self.assertEqual(self.row("rule")["button"], "Prepare tonight’s order")
        self.evening = True  # The switch has its attempt first.
        self.assertEqual(self.rows(), [])
        self.at(MONDAY, (19, 0))
        self.assertEqual(self.rows(), ["rule"])
        self.evening = False
        self.at(MONDAY, (15, 0))
        self.case = None
        self.assertEqual(self.rows(), [])  # The forecast has not locked.
        self.at(MONDAY, (18, 0))
        self.assertEqual(self.rows(), ["rule"])  # It never will, so the evening is recorded as skipped.
        self.orders.dispatch("paperRule", {"optIn": True})
        self.assertEqual(self.rows(), [])
        self.at(date(2027, 1, 5), (20, 0))
        self.assertEqual(self.rows(), [])

    def test_kalshi_orders_that_wait_and_contracts_that_ended(self):
        closes = datetime.fromtimestamp(self.now + 7200, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        def reply(url):
            return (FEE if "/series/" in url else {"orderbook_fp": {"yes_dollars": [["0.3000", "100.00"]], "no_dollars": [["0.5000", "100.00"]]}}
                    if "/orderbook" in url else {"market": market("DEMO-A-T1", rules_primary="Synthetic rules", close_time=closes)})
        with patch("kalshi._get", side_effect=reply), patch("kalshi.time", create=True):
            order = self.orders.dispatch("paperTicket", dict(ticker="DEMO-A-T1", side="yes", count=10, limit=5500, reason="Test",
                                         strategy="My own idea", chance=None, forecast=None, optIn=True))["waiting"][0]
            self.assertEqual((self.row("order")["at"], self.row("order")["do"]), (order["expires"], "paperOrders"))
            self.orders.dispatch("paperApprove", {"id": order["id"], "approved": True, "optIn": True})
        self.assertEqual(self.rows(), [])
        self.now += 7200 + needs.ENDED + 1
        self.assertIn("ended", self.rows())


class ListTests(NeedsCase):
    def test_one_broken_or_slow_part_hides_no_other(self):
        self.copied = {"state": "none", "problem": "", "behind": None}
        self.collect(AT)
        self.needs.WAIT = .3
        go = threading.Event()
        self.addCleanup(go.set)
        with patch.object(field55, "database", side_effect=ValueError("damaged")), patch.object(self.needs, "_kalshi", lambda now: (go.wait(10), ([], None))[1]), \
                patch("sys.stderr"):
            found = self.look()
        self.assertEqual(found["unknown"], ["the weather checks", "the Kalshi paper orders"])  # Unknown is not the same as fine.
        self.assertEqual([r["kind"] for r in found["rows"]][-1], "nocopies")

    def test_the_most_urgent_comes_first(self):
        self.collect(AT)
        self.needs._save("seen", "week", None)
        self.timer, self.new = "off", {"name": "2", "later": False}
        self.copied = {"state": "problem", "problem": AWAY, "behind": None}
        self.needs.heard("eodhd", needs.REFUSED["eodhd"])
        self.assertEqual(self.rows(), ["weather", "week", "keys", "copies", "version"])

    def test_looking_changes_no_record_and_asks_nobody(self):
        self.collect(AT)
        self.orders.dispatch("paperStatus", {})
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.home.rglob("*") if p.is_file()}
        with patch("socket.create_connection", side_effect=AssertionError("network")), patch("subprocess.run", side_effect=AssertionError("helper")), \
                patch("kalshi._get", side_effect=AssertionError("Kalshi")), patch.object(self.feed, "look", side_effect=AssertionError("prices")):
            self.assertEqual(self.look()["unknown"], [])
        self.assertEqual({p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.home.rglob("*") if p.is_file()}, before)

    def test_an_answer_is_used_again_for_a_moment(self):
        self.look()
        self.copied = {"state": "none", "problem": "", "behind": None}
        self.assertEqual(self.needs.dispatch("needs", {})["rows"], [])
        self.assertEqual(self.rows(), ["nocopies"])

    def test_bad_requests(self):
        for action, payload in (("needs", {"fresh": False}), ("needs", {"a": 1}), ("needsSeen", {})):
            with self.assertRaises(ValueError):
                self.needs.dispatch(action, payload)


class NoteTests(NeedsCase):
    def test_one_note_a_day_for_each_problem_also_after_a_restart(self):
        self.collect(AT)
        self.timer = "off"
        self.copied = {"state": "problem", "problem": AWAY, "behind": None}
        self.needs.notes()
        self.needs.notes()
        self.needs = self.new_needs()
        self.needs.notes()
        self.assertEqual(self.notes, [needs.NOTES["weather"], needs.NOTES["copies"]])
        self.now += 86400
        self.needs = self.new_needs()
        self.needs.notes()
        self.assertEqual(len(self.notes), 4)

    def test_no_note_for_the_week_a_version_or_a_folder_never_chosen(self):
        self.at(date(2027, 1, 5))
        self.new, self.copied = {"name": "2", "later": False}, {"state": "none", "problem": "", "behind": None}
        self.assertEqual(self.rows(), ["week", "nocopies", "version"])  # The weekly work sends its own note.
        self.needs.notes()
        self.assertEqual(self.notes, [])

    def test_notes_hold_no_amounts_and_every_kind_has_a_place(self):
        for words in needs.NOTES.values():
            self.assertNotRegex(words, r"[\d$¢%]")
        self.assertLessEqual(set(needs.NOTES), set(needs.ORDER))
        self.assertEqual(json.loads(json.dumps(self.look())), self.look())
