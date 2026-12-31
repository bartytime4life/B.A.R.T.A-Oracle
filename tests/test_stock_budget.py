"""The local EODHD call budget. Temporary files and stand-in replies only."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import eodhd
import eodhd_budget as budget
from key_store import Failure


class BudgetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.addCleanup(patch.stopall)
        patch.object(budget.Path, "home", return_value=self.home).start()
        self.clock = patch.object(budget, "datetime").start()
        self.clock.now.return_value = datetime(2027, 1, 4, 20, tzinfo=timezone.utc)
        self.path = self.home / ".barta-oracle" / "eodhd-requests.sqlite3"

    def test_each_new_getter_shares_the_budget_and_blocks_before_network(self):
        with patch.object(eodhd, "read_json", return_value=[]) as get:
            for _ in range(20):
                eodhd.getter("invented")("/api/eod/DEMO.US")
            with self.assertRaisesRegex(Failure, "limit"):
                eodhd.getter("invented")("/api/eod/DEMO.US")
            self.assertEqual(get.call_count, 20)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT * FROM budget").fetchall(), [(1, "2027-01-04", 20)])
        if os.name == "posix":  # Windows exposes ACLs rather than POSIX file modes.
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_failed_requests_count_and_a_broken_counter_sends_nothing(self):
        with patch.object(eodhd, "read_json", side_effect=Failure("network")) as get:
            for _ in range(20):
                with self.assertRaisesRegex(Failure, "network"):
                    eodhd.getter("invented")("/api/div/DEMO.US")
            with self.assertRaisesRegex(Failure, "limit"):
                eodhd.getter("invented")("/api/div/DEMO.US")
            self.assertEqual(get.call_count, 20)
        self.path.write_bytes(b"broken")
        with patch.object(eodhd, "read_json") as get, self.assertRaisesRegex(Failure, "budget"):
            eodhd.getter("invented")("/api/eod/DEMO.US")
        get.assert_not_called()

    def test_utc_rollover_resets_but_turning_clock_back_does_not(self):
        for _ in range(20):
            budget.reserve()
        self.clock.now.return_value = datetime(2027, 1, 5, tzinfo=timezone.utc)
        budget.reserve()
        self.clock.now.return_value = datetime(2027, 1, 4, 23, tzinfo=timezone.utc)
        with self.assertRaisesRegex(Failure, "budget"):
            budget.reserve()

    def test_parallel_helpers_cannot_overspend(self):
        def spend(_):
            try:
                budget.reserve()
                return True
            except Failure:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(spend, range(40))), 20)

    def test_unwritable_or_redirected_counter_is_refused(self):
        with patch.object(budget.sqlite3, "connect", side_effect=sqlite3.OperationalError):
            with self.assertRaisesRegex(Failure, "budget"):
                budget.reserve()
        self.path.unlink()
        other = self.home / "untouched"
        other.write_text("unchanged")
        try:
            self.path.symlink_to(other)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with self.assertRaisesRegex(Failure, "budget"):
            budget.reserve()
        self.assertEqual(other.read_text(), "unchanged")
