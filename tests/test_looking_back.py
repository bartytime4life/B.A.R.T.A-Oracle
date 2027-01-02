"""The time machine and the Sunday letter. A later fact must never reach an earlier evening."""
from datetime import date, timedelta
import json
import sqlite3
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import patch

import arena
import looking_back as lb
from reading import Reading
import stock_prices as sm
from test_arena import MODEL, World
from test_stock_forecasts import reply
from test_stock_job import JobCase, MONDAY, NEXT


class BackCase(JobCase):
    def setUp(self):
        super().setUp()
        self.world = World()
        quick = patch("arena.SAFE", "OFF")  # Waiting for the disk after each of many entries takes minutes on Windows.
        quick.start()
        self.addCleanup(quick.stop)
        clock = patch("arena._now", lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.arena = arena.Arena(self.home, self.world, lambda q, way: json.dumps({"reason": "x", "chance": 40 if way == "no" else 60}), lambda: MODEL)
        self.addCleanup(self.arena.close)
        self.reading = Reading(self.home, None)
        self.addCleanup(self.reading.close)
        self.back = lb.LookingBack(SimpleNamespace(market=self.desk, managed=None, arena=self.arena, reading=self.reading))

    def look(self, day):
        return self.back.dispatch("lookBack", {"day": str(day)})

    def month(self):
        """Six weeks of work, every order approved, with the arena on."""
        self.answer = reply(probability=90)
        self.arena.dispatch("arenaLock", {"understood": True})
        self.arena.dispatch("arenaSwitch", {"on": True})
        seen, day = {}, MONDAY
        while day < MONDAY + timedelta(days=44):
            if sm.session(day):
                self.at(day)
                self.job.tick()
                if sm.is_open(self.now):
                    self.approve_all()
            self.at(day, (18, 0))
            self.arena.tick()
            seen[day] = self.look(day)
            day += timedelta(days=1)
        return seen


class TimeMachineTests(BackCase):
    def test_a_past_evening_never_changes_afterwards(self):
        seen = self.month()
        for day, then in list(seen.items())[:-1]:
            now = self.look(day)
            # A question that was open then can show the AI's answer later, once it has closed. Nothing else may differ.
            for shown in (then, now):
                shown["arena"].pop("open")
            self.assertEqual(now, then, day)
        first = self.look(MONDAY)
        self.assertTrue(first["forecasts"] and all(f["result"] is None and f["day"] == str(MONDAY) for f in first["forecasts"]))
        self.assertTrue(all(e[0] <= str(MONDAY) for f in first["forecasts"] for e in f["evidence"]))
        last = self.look(MONDAY + timedelta(days=43))
        self.assertTrue(any(f["result"] for f in self.desk.dispatch("managedStatus", {})["forecasts"]["rows"]))
        self.assertGreater(last["arena"]["settled"], first["arena"]["settled"])

    def test_nothing_later_is_even_read(self):
        """A broken entry after that evening changes nothing, because the replay stopped before it."""
        self.job.tick()
        self.at(MONDAY, (18, 0))  # Orders expire in the afternoon.
        then = self.look(MONDAY)
        self.at(NEXT)
        self.job.tick()
        self.desk.close()
        with closing(sqlite3.connect(self.desk.path)) as db:
            db.execute("DROP TRIGGER lock_events_UPDATE")
            db.execute("UPDATE events SET body='{}' WHERE time >= ?", (sm.stamp(NEXT, (0, 0)),))
            db.commit()
        self.assertEqual(self.look(MONDAY), then)
        with self.assertRaises(ValueError):
            self.look(NEXT)

    def test_today_is_shown_as_it_is_now(self):
        self.job.tick()
        self.assertTrue(self.desk.dispatch("managedStatus", {})["waiting"])
        self.assertEqual({o["state"] for o in self.look(MONDAY)["orders"]}, {"waiting"})
        self.at(NEXT)
        self.assertEqual({o["state"] for o in self.look(MONDAY)["orders"]}, {"expired"})

    def test_only_days_with_a_record(self):
        for day in ("2027-01-03", "2027-01-05", "x", "", None, 5):
            with self.assertRaises(ValueError):
                self.back.dispatch("lookBack", {"day": day})


class LetterTests(BackCase):
    def test_the_weeks(self):
        self.assertEqual(self.back.weeks(), [])
        self.at(date(2027, 1, 9))
        self.assertEqual(self.back.weeks(), [])
        self.at(date(2027, 1, 10))
        self.assertEqual(self.back.weeks(), [date(2027, 1, 10)])
        self.at(date(2027, 1, 25))
        self.assertEqual(self.back.weeks(), [date(2027, 1, d) for d in (24, 17, 10)])
        for day in ("2027-01-11", "2027-01-31", "x"):
            with self.assertRaises(ValueError):
                self.back.dispatch("letter", {"day": day})

    def test_the_first_letter(self):
        self.answer = reply(probability=90)
        self.job.tick()
        self.approve_all()
        self.at(date(2027, 1, 10))
        d = self.back.dispatch("letter", {"day": "2027-01-10"})
        self.assertEqual((d["from"], d["to"], d["quiet"], d["work"]), ("2027-01-03", "2027-01-09", False, "done"))
        self.assertEqual((len(d["expected"]), d["happened"], d["wrong"], d["arena"]), (3, [], None, []))
        self.assertEqual(d["next"], [["work", "2027-01-11"]])
        self.assertEqual(d["account"]["account"]["week"], d["account"]["account"]["start"])

    def test_results_losses_and_the_worst_call(self):
        self.month()
        self.at(MONDAY + timedelta(days=48))
        letters = [self.back.dispatch("letter", {"day": str(w)}) for w in self.back.weeks()]
        done = [f for d in letters for f in d["happened"]]
        rows = [f for f in self.desk.dispatch("managedStatus", {})["forecasts"]["rows"] if f["result"]]
        self.assertEqual(len(done), len(rows))  # Every result is in exactly one letter.
        for d in letters:
            missed = [f for f in d["happened"] if not f["up"]]
            self.assertEqual(d["wrong"] is not None, bool(missed))
        self.assertTrue(any(d["arena"] for d in letters))
        weeks = [d["account"]["account"] for d in reversed(letters)]
        self.assertEqual(sum(w["week"] for w in weeks), weeks[-1]["start"])

    def test_a_week_with_two_counts_shows_both(self):
        self.job.tick()
        self.arena.dispatch("arenaLock", {"understood": True})
        self.arena.dispatch("arenaSwitch", {"on": True})
        for i in range(7):
            if i == 3:
                self.arena.model = lambda: "b" * 64
                self.arena.dispatch("arenaLock", {"understood": True})
            self.at(MONDAY + timedelta(days=i), (18, 0))
            self.arena.tick()
        d = self.back.dispatch("letter", {"day": "2027-01-10"})
        self.assertEqual([(a["n"] > 0, a["current"]) for a in d["arena"]], [(True, False), (True, True)])

    def test_a_quiet_and_a_missed_week(self):
        self.at(date(2027, 1, 10))
        d = self.back.dispatch("letter", {"day": "2027-01-10"})
        self.assertEqual((d["quiet"], d["work"]), (True, "missed"))

    def test_reading_changes_nothing(self):
        self.job.tick()
        self.at(date(2027, 1, 10))
        before = self.desk.path.read_bytes()
        self.look(MONDAY)
        self.back.dispatch("letter", {"day": "2027-01-10"})
        self.assertEqual(self.desk.path.read_bytes(), before)


del JobCase
