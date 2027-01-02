"""Second copies of all records, and the way back. The other drive is a stand-in with its own device number."""
from contextlib import closing
from datetime import date, timedelta
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from arena import Arena
import field55
import kalshi
import record_copies as rc
import stock_prices as sm
import stock_second as ss
from core import Core
from kalshi_paper import PaperOrders
from reading import Store
from record_files import LEDGERS, inspect
from storage import exclusive_ledger
from test_forward55 import AT, fake
from test_kalshi import market
from test_kalshi_paper import FEE, NOW
from test_stock_job import JobCase, MONDAY
from test_stock_weekly import Real

MAIN, PRACTICE, REAL, PAPER, WEATHER, ARENA, READING = LEDGERS


@unittest.skipUnless(sys.platform == "linux", "Part of the Linux desktop app")
class CopyCase(JobCase):
    def setUp(self):
        super().setUp()
        self.drive = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.drive, True)
        self.other, stat = {self.drive}, Path.stat

        def device(path, **more):
            found = stat(path, **more)
            return os.stat_result([*found[:2], found[2] + 1, *found[3:10]]) if path in self.other else found
        change = patch.object(Path, "stat", device)
        change.start()
        self.addCleanup(change.stop)
        clock = patch.object(rc.Copies, "now", lambda _: self.now)  # The desk's clock is a stand-in too.
        clock.start()
        self.addCleanup(clock.stop)
        source = patch("record_files.stock_feed.Alpaca", Real)  # The stand-in prices have their own name in the record.
        source.start()
        self.addCleanup(source.stop)
        self.make()
        self.copies = self.new_copies()
        self.settle()

    def new_copies(self):
        return rc.Copies(SimpleNamespace(fleet_home=self.home, market=self.desk))

    def make(self):
        """The other records, each with made-up entries."""
        self.core = Core(self.home / MAIN, 91.31)
        self.addCleanup(self.core.close)
        self.note("The first idea")
        paper = PaperOrders(self.home, kalshi.KalshiReader())  # The practice account is there since the base class.
        self.addCleanup(paper.close)

        def reply(url):
            return (FEE if "/series/" in url else {"orderbook_fp": {"yes_dollars": [["0.3000", "100.00"]], "no_dollars": [["0.5000", "100.00"]]}}
                    if "/orderbook" in url else {"market": market("DEMO-A-T1", rules_primary="Synthetic rules")})
        with patch("kalshi._get", side_effect=reply), patch("kalshi_paper._now", return_value=NOW):
            paper.dispatch("paperTicket", dict(ticker="DEMO-A-T1", side="yes", count=10, limit=5500, reason="Test", strategy="My own idea",
                                               chance=None, forecast=None, optIn=True))
        field55.collect(self.home, fake, lambda: AT)
        practice = Arena(self.home, model=lambda: "a" * 64)
        self.addCleanup(practice.close)
        with patch("arena._now", return_value=NOW):
            practice.dispatch("arenaLock", {"understood": True})
        articles = Store(self.home)
        self.addCleanup(articles.close)
        articles.keep("own", None, None, "An invented article", "", "Your own copy", None, [["p", ["Invented words"]]], {"companies": [], "topics": []})

    def note(self, text):
        """One pretend trade in the main ledger, with the owner's own words."""
        quote = self.core.dispatch("preview", {"side": "buy", "qty": 1, "thesis": text, "exit": "End of test"})
        self.core.dispatch("confirm", {"token": quote["token"], "approved": True})

    def settle(self, *keys):
        """File times follow the stand-in clock. The last entry came a second ago."""
        for key in keys or LEDGERS:
            os.utime(self.home / key, (self.now - 1, self.now - 1))

    def choose(self, folder=None):
        return self.copies.dispatch("recordCopyFolder", {"folder": str(self.drive if folder is None else folder)})

    def at(self, day, clock=(10, 0)):
        self.now = sm.stamp(day, clock)

    def wake(self, day, clock=(12, 0)):
        self.at(day, clock)
        return self.copies.tick()

    def heads(self, home=None):
        return {key: inspect((home or self.home) / key, key)["head"] for key in LEDGERS}

    def there(self, key):
        return [p.name for _, p in rc.copies(self.drive, key)]

    def close(self):
        self.desk.close()
        self.core.close()


class CopyTests(CopyCase):
    def test_one_choice_covers_every_record(self):
        self.assertEqual(self.copies.status()["state"], "none")
        self.assertFalse(self.copies.tick())
        self.assertFalse((self.home / "backups").exists())  # Nothing is copied before the owner chose a folder.
        found = self.choose()
        self.assertEqual((found["state"], found["folder"], len(found["records"])), ("ok", str(self.drive), 7))
        for key in LEDGERS:
            (name,) = self.there(key)
            self.assertEqual(inspect(self.drive / name, key)["head"], self.heads()[key])

    def test_a_folder_chosen_earlier_for_one_record_now_serves_all(self):
        self.desk.dispatch("managedCopyFolder", {"folder": str(self.drive)})
        self.assertEqual([len(self.there(key)) for key in LEDGERS], [0, 0, 1, 0, 0, 0, 0])
        self.assertTrue(self.wake(MONDAY))
        self.assertEqual([len(self.there(key)) for key in LEDGERS], [1] * 7)
        self.assertEqual(self.copies.status()["state"], "ok")

    def test_only_what_changed_is_copied_and_only_a_few_are_kept(self):
        (self.drive / "mine.txt").write_text("keep")
        (self.drive / "Oracle-auto-20200101T000000Z-zzzzzzzz.sqlite3").write_text("not Oracle's")
        self.choose()
        for day in range(5, 12):
            self.at(date(2027, 1, day), (12, 0))
            self.note(f"Idea {day}")
            self.settle(MAIN)
            self.assertTrue(self.copies.tick())
        self.assertEqual((len(self.there(MAIN)), len(self.there(PAPER))), (rc.KEEP, 1))
        self.assertEqual(len(rc.copies(self.home / "backups", MAIN)), rc.HERE)
        self.assertEqual((self.drive / "mine.txt").read_text(), "keep")
        self.assertTrue((self.drive / "Oracle-auto-20200101T000000Z-zzzzzzzz.sqlite3").exists())
        self.assertEqual(inspect(self.drive / self.there(MAIN)[-1], MAIN)["head"], self.heads()[MAIN])

    def test_it_keeps_clear_of_the_weather_checks_and_never_locks_them_out(self):
        self.choose()
        for minute in (8, 10, 14, 38, 40, 44):
            self.assertFalse(self.wake(date(2027, 1, 5), (12, minute)))
        real, during = rc.inspect, []

        def check(path, key):
            if key == WEATHER and str(path).endswith(".part"):  # A weather check that starts in the middle of a copy
                during.append(field55.collect(self.home, fake, lambda: AT + timedelta(minutes=30)))
            return real(path, key)
        self.at(date(2027, 1, 5), (12, 0))
        self.settle(WEATHER)
        with patch.object(rc, "inspect", check):
            self.assertTrue(self.copies.tick())
        self.assertEqual(len(during), 1)
        self.assertEqual(self.copies.status()["problem"], "")

    def test_a_missing_drive_is_named_and_the_last_copy_is_caught_up(self):
        self.choose()
        away = self.drive.with_name(self.drive.name + "-away")
        self.drive.rename(away)
        self.at(date(2027, 1, 5), (12, 0))
        self.note("While the drive was away")
        self.settle(MAIN)
        self.copies.tick()
        found = self.copies.status()
        self.assertEqual((found["state"], found["problem"], found["behind"]["name"]), ("problem", ss.AWAY, "main ledger"))
        self.drive.mkdir()
        self.wake(date(2027, 1, 5), (13, 0))
        self.assertEqual((self.copies.status()["problem"], list(self.drive.iterdir())), (ss.EMPTY, []))
        self.drive.rmdir()
        away.rename(self.drive)
        self.wake(date(2027, 1, 5), (14, 0))
        self.assertEqual(self.copies.status()["state"], "ok")
        self.assertEqual(inspect(self.drive / self.there(MAIN)[-1], MAIN)["head"], self.heads()[MAIN])

    def test_the_most_outdated_copy_is_named_and_old_after_a_day(self):
        self.choose()
        self.at(date(2027, 1, 6), (12, 0))
        self.settle(WEATHER)
        self.assertEqual(self.copies.status()["behind"]["name"], "weather journal")
        self.assertEqual(self.copies.status()["state"], "old")
        self.assertEqual(self.new_copies().status()["state"], "ok")  # Just started, so it has not had a turn yet.

    def test_one_damaged_record_does_not_hold_up_the_others(self):
        self.choose()
        self.at(date(2027, 1, 5), (12, 0))
        self.note("Good")
        with closing(sqlite3.connect(self.home / PAPER)) as db:
            db.execute("CREATE TABLE extra(x)")
            db.execute("PRAGMA user_version=9")
            db.commit()
        self.settle()
        before = self.there(PAPER)
        self.copies.tick()
        found = self.copies.status()
        self.assertEqual(self.there(PAPER), before)
        self.assertEqual(len(self.there(MAIN)), 2)
        self.assertIn("This is about the Kalshi paper orders.", found["problem"])
        self.assertEqual(list((self.home / "backups").glob("*.part")), [])

    def test_little_free_space_is_left_to_the_weather_checks(self):
        self.choose()
        self.at(date(2027, 1, 5), (12, 0))
        self.settle(WEATHER)
        with patch.object(rc.shutil, "disk_usage", return_value=SimpleNamespace(free=rc.SPARE - 1)):
            self.copies.tick()
        self.assertEqual(self.copies.status()["problem"], rc.TIGHT)

    def test_a_new_empty_record_never_replaces_the_copies_of_a_lost_one(self):
        self.choose()
        self.core.close()
        kept = self.there(MAIN)
        (self.home / MAIN).unlink()
        for path in (*(self.home / "backups").glob("Oracle-auto-*"), self.home / "second-copy-oracle.json"):
            path.unlink()
        self.core = Core(self.home / MAIN, 91.31)
        self.settle(MAIN)
        with self.assertRaisesRegex(ValueError, "copies of other records"):
            self.choose()
        self.wake(date(2027, 1, 5))
        self.assertEqual(self.there(MAIN), kept)
        self.assertIn("copies of other records", self.copies.status()["problem"])

    def test_a_replaced_record_never_pushes_out_copies_while_the_folder_is_still_set(self):
        """The setting survived. The real price account has its own thread, so it is tried too."""
        self.choose()
        for key, send in ((MAIN, self.copies.tick), (REAL, self.desk.job_second)):
            with self.subTest(key=key):
                kept = self.there(key)
                # The newest copy in the folder ends with an entry that the live record does not have.
                with patch.object(rc, "inspect", return_value={"head": "f" * 64}):
                    for day in range(5, 11):
                        self.at(date(2027, 1, day), (12, 0))
                        self.settle(key)
                        self.copies._wait = 0
                        send()
                self.assertEqual(self.there(key), kept)
                self.assertEqual(self.copies.second(key).status()["problem"], rc.OTHERS)

    def test_a_lost_record_that_starts_again_keeps_its_old_copies(self):
        self.choose()
        kept = self.there(MAIN)
        self.core.close()
        (self.home / MAIN).unlink()
        self.core = Core(self.home / MAIN, 91.31)
        for day in range(5, 11):
            self.at(date(2027, 1, day), (12, 0))
            self.note(f"New {day}")
            self.settle(MAIN)
            self.assertTrue(self.copies.tick())
        self.assertEqual(self.there(MAIN), kept)
        found = self.copies.status()
        self.assertEqual(found["state"], "problem")
        self.assertIn("about the main ledger", found["problem"])

    def test_a_damaged_newest_copy_does_not_hide_a_good_one(self):
        self.choose()
        (self.drive / "Oracle-auto-20270104T235959Z-00000000.sqlite3").write_bytes(b"damaged")
        with patch.object(rc, "holds", return_value=False), self.assertRaisesRegex(ValueError, "copies of other records"):
            self.copies.second(MAIN).same(self.drive)

    def test_a_failed_change_of_folder_changes_no_record(self):
        self.choose()
        before = {key: self.copies.second(key).status() for key in LEDGERS}
        new = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, new, True)
        self.other.add(new)
        with patch.object(self.copies.second(PAPER), "_put", side_effect=OSError(28, "full")), self.assertRaisesRegex(ValueError, "no space left"):
            self.choose(new)
        self.assertEqual({key: self.copies.second(key).status() for key in LEDGERS}, before)
        self.choose(new)
        self.assertEqual({self.copies.second(key).status()["folder"] for key in LEDGERS}, {str(new)})

    def test_ending_the_copies_wins_over_a_copy_on_its_way(self):
        self.choose()
        for name, begin in (("new record", self.copies.tick), ("new choice", lambda: self.assertRaisesRegex(ValueError, "turned off", self.choose))):
            with self.subTest(name):
                self.choose()
                self.copies.second(PAPER).forget()
                self.at(date(2027, 1, 5), (12, 0))
                self.copies._wait, put, seen = 0, ss.Second._put, []

                def slow(second, folder, found):
                    if second is self.copies.second(PAPER) and not seen:
                        seen.append(True)
                        self.choose("")  # The owner ends it while this record is being sent.
                    return put(second, folder, found)
                with patch.object(ss.Second, "_put", slow):
                    begin()
                self.assertTrue(seen)
                self.assertEqual([self.copies.second(key).status() for key in LEDGERS], [None] * 7)

    def test_the_owner_can_end_it_and_a_bad_folder_is_not_saved(self):
        for folder, words in (("drive/oracle", "full path"), (self.drive / "none", "could not be reached"), (self.home, "same disk")):
            with self.subTest(folder=folder), self.assertRaisesRegex(ValueError, words):
                self.choose(folder)
        self.assertIsNone(self.copies.status()["folder"])
        self.choose()
        self.assertEqual(self.choose("")["state"], "none")
        self.assertEqual(len(self.there(MAIN)), 1)
        self.assertFalse(self.wake(date(2027, 1, 5)))
        for payload in ({}, {"folder": 5}, {"folder": "a\0b"}, {"folder": "/a", "more": 1}):
            with self.assertRaisesRegex(ValueError, "Enter a folder"):
                self.copies.dispatch("recordCopyFolder", payload)

    def test_looking_never_touches_the_drive_and_a_hanging_one_is_reported(self):
        self.choose()
        with patch.object(rc, "copies", side_effect=AssertionError("looked")):
            self.assertEqual(self.copies.status()["state"], "ok")
        go, inside = threading.Event(), threading.Event()
        self.at(date(2027, 1, 5), (12, 0))
        self.note("Later")
        self.settle(MAIN)

        def hang(*_):
            inside.set()
            go.wait(10)
        with patch.object(self.copies.seconds[MAIN], "send", side_effect=hang):
            work = threading.Thread(target=self.copies.tick)
            work.start()
            self.assertTrue(inside.wait(10))
            self.now += rc.HANGS + 1
            self.assertEqual(self.copies.status()["problem"], ss.AWAY)
            go.set()
            work.join(10)


class RestoreTests(CopyCase):
    def lose(self):
        """The whole records folder is gone, as after a failed disk."""
        self.choose()
        heads = self.heads()
        self.close()
        shutil.rmtree(self.home)
        self.addCleanup(self.home.mkdir, exist_ok=True)
        return heads

    def test_all_five_come_back_from_the_other_drive(self):
        heads = self.lose()
        self.assertNotIn("0" * 64, heads.values())  # Each one holds something.
        done = rc.restore(self.drive, self.home)
        self.assertEqual({k: d["head"] for k, d in done["records"].items()}, heads)
        self.assertEqual((self.heads(), done["aside"]), (heads, None))
        for path in (self.home, *self.home.rglob("*")):
            self.assertEqual(path.stat().st_mode & 0o077, 0, path)
        # Each one opens again and goes on where it ended.
        self.core = Core(self.home / MAIN, 91.31)
        self.note("After the restore")
        self.desk = self.open(public=self, ask=self.ask, study=self.study)
        self.assertEqual(self.status()["setup"]["dollars"], 10_000)
        field55.collect(self.home, fake, lambda: AT + timedelta(minutes=30))
        self.assertNotEqual(self.heads()[WEATHER], heads[WEATHER])
        # The same folder can be chosen again, because these are the same records.
        self.copies = self.new_copies()
        self.settle()
        self.assertEqual(self.choose()["state"], "ok")

    def test_a_damaged_copy_is_passed_over_and_what_is_there_moves_aside(self):
        self.choose()
        old = self.heads()[MAIN]
        self.at(date(2027, 1, 5), (12, 0))
        self.note("Newer")
        self.settle(MAIN)
        self.copies.tick()
        (self.drive / self.there(MAIN)[-1]).write_bytes(b"not a record")
        (self.home / "mine.txt").write_text("keep")
        self.close()
        done = rc.restore(self.drive, self.home)
        self.addCleanup(shutil.rmtree, done["aside"], True)
        self.assertEqual((done["records"][MAIN]["head"], self.heads()[MAIN]), (old, old))
        self.assertEqual((done["aside"] / "mine.txt").read_text(), "keep")
        self.assertIn(str(done["aside"]), rc.said(done, self.home))

    def test_it_refuses_while_oracle_is_open_and_changes_nothing(self):
        self.choose()
        before = self.heads()
        import versions
        hold = versions.holding
        with exclusive_ledger(self.home), patch.object(versions, "holding", lambda home, wait: hold(home, 0)), \
                self.assertRaises(ValueError):
            rc.restore(self.drive, self.home)
        self.assertEqual(self.heads(), before)
        self.assertEqual(list(self.home.parent.glob(f".{self.home.name}-restoring-*")), [])

    def test_it_refuses_while_the_weather_checks_run_in_a_terminal(self):
        self.choose()
        self.close()
        before, worker = self.heads(), self.home / "forward55" / "watch"
        worker.mkdir(mode=0o700)
        with field55.guard(worker), self.assertRaisesRegex(ValueError, "terminal"):
            rc.restore(self.drive, self.home)
        self.assertEqual(self.heads(), before)
        done = rc.restore(self.drive, self.home)
        self.addCleanup(shutil.rmtree, done["aside"], True)
        self.assertEqual(self.heads(), before)

    def test_wrong_folders_are_refused(self):
        with self.assertRaisesRegex(ValueError, "no copies"):
            rc.restore(self.drive, self.home)
        self.choose()
        with self.assertRaisesRegex(ValueError, "only Oracle's records"):
            rc.restore(self.drive, Path.home())
        for path in self.drive.iterdir():
            path.write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "Nothing was changed"):
            rc.restore(self.drive, self.home)

    def test_the_windows_ask_and_answer(self):
        self.choose()
        shown = []

        def window(*options):
            shown.append(options)
            if "--question" in options:  # The owner closes Oracle here.
                self.close()
            return str(self.drive)
        with patch("sys.argv", ["record_copies.py", "restore", str(self.home)]), patch("builtins.print"), \
                patch("desktop_app.window", side_effect=window):
            self.assertEqual(rc.main(), 0)
        self.addCleanup(lambda: [shutil.rmtree(p) for p in self.home.parent.glob(self.home.name + "-before-*")])
        self.assertIn("--directory", shown[0])
        self.assertIn("Shut down Oracle", shown[1][-1])
        self.assertIn("Weather journal: back, as it was on", shown[2][-1])

    def test_the_page_opens_the_window_once(self):
        with patch.object(rc.subprocess, "Popen") as opened:
            opened.return_value.poll.return_value = None
            self.copies.dispatch("recordRestore", {})
            with self.assertRaisesRegex(ValueError, "already open"):
                self.copies.dispatch("recordRestore", {})
        self.assertEqual(opened.call_args[0][0][-2:], ["restore", str(self.home.resolve())])

    def test_the_helper_runs_by_itself(self):
        """The real command, in its own process, on a home that was lost."""
        heads = self.lose()
        done = subprocess.run([sys.executable, "-E", "-s", "-B", rc.__file__, "restore", str(self.home), str(self.drive)],
                              capture_output=True, text=True, check=False)
        # The made-up prices carry another name than Alpaca's, so the real program refuses that one file and says so.
        self.assertIn("Real price account: there was no usable copy", done.stdout)
        self.assertEqual((done.returncode, inspect(self.home / MAIN, MAIN)["head"]), (0, heads[MAIN]))
