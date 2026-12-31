"""The second copy of the real price account. The other drive is a stand-in with its own device number."""
from datetime import date
import errno
import json
import os
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

import stock_paper as sp
import stock_second as ss
from test_stock_job import JobCase, MONDAY


class SecondTests(JobCase):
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

    def choose(self, folder=None):
        return self.desk.dispatch("managedCopyFolder", {"folder": str(self.drive if folder is None else folder)})["job"]["second"]

    def later(self, day):
        """Another day with something new, and an automatic copy of it."""
        self.at(day)
        self.job.tick()
        self.assertTrue(self.desk.job_copy())

    def names(self):
        return sorted(p.name for p in self.drive.iterdir())

    def test_the_first_copy_is_made_at_once_and_restores(self):
        self.assertIsNone(self.found()["second"])
        self.assertEqual(self.choose(), {"folder": str(self.drive), "at": self.now, "problem": ""})
        before = self.status()
        (sent,) = self.names()
        self.desk.close()
        shutil.copyfile(self.drive / sent, self.desk.path)
        self.reopen()
        self.assertEqual(self.status(), before)

    def test_new_copies_follow_and_other_files_stay(self):
        (self.drive / "mine.txt").write_text("keep")
        (self.drive / "Managed-real-20200101T000000Z-00000000.sqlite3").write_text("the owner's own")
        self.choose()
        with patch.object(self.desk.second, "_keep", 2):
            for day in (date(2027, 1, 5), date(2027, 1, 6), date(2027, 1, 7)):
                self.later(day)
                self.assertTrue(self.desk.job_second())
        self.assertEqual([n for n in self.names() if "auto" in n], [p.name for _, p in self.desk._copies()][-2:])
        self.assertEqual(len(self.names()), 4)
        self.assertEqual(self.found()["second"]["at"], self.found()["copied"])

    def test_a_missing_drive_is_reported_and_caught_up(self):
        first = self.choose()
        self.later(date(2027, 1, 5))
        away = self.drive.with_name(self.drive.name + "-away")
        self.drive.rename(away)
        self.assertFalse(self.desk.job_second())
        self.assertEqual(self.found()["second"], {**first, "problem": ss.AWAY})
        self.drive.mkdir()  # The empty folder a missing drive leaves behind is on Oracle's own disk.
        self.other.clear()
        self.assertFalse(self.desk.job_second())
        self.assertEqual((self.names(), self.found()["second"]["problem"]), ([], ss.SAME))
        self.drive.rmdir()
        away.rename(self.drive)
        self.other.add(self.drive)
        self.assertTrue(self.desk.job_second())
        self.assertEqual((len(self.names()), self.found()["second"]["problem"]), (2, ""))

    def test_a_folder_without_the_earlier_copies_is_not_the_chosen_drive(self):
        """Oracle's home can be on its own partition. Then a missing drive leaves a folder on a third file system."""
        self.choose()
        self.later(date(2027, 1, 5))
        away = self.drive.with_name(self.drive.name + "-away")
        self.addCleanup(shutil.rmtree, away, True)
        self.drive.rename(away)
        self.drive.mkdir()
        self.assertFalse(self.desk.job_second())
        self.assertEqual((self.names(), self.found()["second"]["problem"]), ([], ss.EMPTY))
        self.choose()  # The owner can still say that this is the place.
        self.assertEqual((len(self.names()), self.found()["second"]["problem"]), (1, ""))

    def test_a_folder_that_does_not_work_is_not_saved(self):
        for folder, words in (("drive/oracle", "full path"), (self.drive / "none", "could not be reached"),
                              (self.home, "same disk"), ("x" * 1001, "Enter a folder"), ("/a\0b", "Enter a folder")):
            with self.subTest(folder=folder), self.assertRaisesRegex(ValueError, words):
                self.choose(folder)
        self.assertIsNone(self.found()["second"])
        with self.assertRaisesRegex(ValueError, "Enter a folder"):
            self.desk.dispatch("managedCopyFolder", {"folder": 5})

    def test_a_failed_send_leaves_no_half_file(self):
        self.choose()
        kept = self.names()
        self.later(date(2027, 1, 5))
        with patch("stock_second.os.fsync", side_effect=OSError(errno.ENOSPC, "full")):
            self.assertFalse(self.desk.job_second())
        self.assertEqual((self.names(), self.found()["second"]["problem"]), (kept, ss.FULL))
        read = Path.read_bytes
        with patch.object(Path, "read_bytes", lambda p: b"bad" if p.suffix == ".part" else read(p)):
            self.assertFalse(self.desk.job_second())
        self.assertEqual(self.names(), kept)
        self.assertIn("did not match", self.found()["second"]["problem"])

    def test_the_owner_can_end_it_and_a_late_reply_does_not_bring_it_back(self):
        self.choose()
        kept = self.names()
        put = self.desk.second._put

        def slow(*args):
            self.choose("")
            return put(*args) + 1
        with patch.object(self.desk.second, "_put", side_effect=slow):
            self.desk.job_second()
        self.assertEqual((self.found()["second"], self.names()), (None, kept))
        self.assertFalse(self.desk.job_second())

    def test_the_job_sends_it_outside_its_own_thread(self):
        self.choose()
        self.at(MONDAY, (17, 0))
        self.desk.dispatch("managedStop", {"stopped": True})
        self.assertTrue(self.job.copy())
        self.job._sender.join(10)
        self.assertEqual(len(self.names()), 2)

    def test_a_damaged_setting_counts_as_none(self):
        path = self.home / ss.SETTING
        for text in ("[", "[]", json.dumps({"folder": 1, "at": None, "problem": ""})):
            path.write_text(text, encoding="utf-8")
            self.assertIsNone(self.found()["second"])

    def test_only_the_real_price_account_has_one(self):
        plain = sp.StockPaper(self.home / "plain")
        self.addCleanup(plain.close)
        with self.assertRaisesRegex(ValueError, "real price account"):
            plain.dispatch("managedCopyFolder", {"folder": str(self.drive)})
