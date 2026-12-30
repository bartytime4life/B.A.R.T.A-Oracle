"""The managed account on a temporary ledger. No test makes an external request."""
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import stock_paper as sp

NOW = 1799074800  # 2027-01-04 15:00 UTC, 10:00 AM on a Monday in New York
SETUP = {"dollars": 10_000, "goal": "balance", "years": 10, "maxLossPct": 40, "reservePct": 5,
         "funds": ["us", "world", "bonds"]}


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home, self.now = Path(temp.name), NOW
        clock = patch("stock_paper._now", side_effect=lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.desk = self.open()

    def open(self, **parts):
        desk = sp.StockPaper(self.home, **parts)
        self.addCleanup(desk.close)
        return desk

    def start(self, restart=False, **changes):
        return self.desk.dispatch("managedSetup", {"setup": {**SETUP, **changes}, "restart": restart})

    def status(self):
        return self.desk.dispatch("managedStatus", {})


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


if __name__ == "__main__":
    unittest.main()
