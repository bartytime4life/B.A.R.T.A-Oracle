"""Prospective scoring with a disposable ledger and invented outcomes only."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from core import Core
from forward_lab import MARKER, band, scores


class ForwardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "oracle.sqlite3"
        self.clock = patch("core.time.time", return_value=1800000000)
        self.now = self.clock.start()
        self.addCleanup(self.clock.stop)
        self.db = Core(self.path, 131.35)
        self.addCleanup(self.db.close)
        self.call = dict(case="P01", prob=7000, cohort="holdout",
                         rule="Synthetic indicator exceeds ten", cutoff=1800000120)
        self.market = dict(case="P01", bid=4800, ask=5200, fee=175, slip=25)
        self.done = dict(case="P01", outcome="yes", evidence="Fixture A")

    def entry(self, step, value):
        return self.db.dispatch("forwardEntry", dict(step=step, input=value))

    def test_chronology_and_scoring_after_restore(self):
        self.entry("lock", self.call)
        self.entry("benchmark", self.market)
        self.entry("lock", {**self.call, "case":"P02", "prob":1000})
        self.entry("lock", {**self.call, "case":"P03", "cohort":"practice"})
        self.now.return_value += 120
        self.entry("resolve", self.done)
        self.entry("resolve", {**self.done, "case":"P02"})
        snapshot = self.db.dispatch("forwardReport")
        group = snapshot["cohorts"]["holdout"]
        self.assertEqual((group["resolved"], group["matched"]), (2,1))
        self.assertAlmostEqual(group["brier"], .45)
        self.assertAlmostEqual(group["paired"], .09)
        self.assertAlmostEqual(group["midpoint"], .25)
        self.assertEqual(group["netUnits"], 4600)
        self.assertIsNone(snapshot["cohorts"]["practice"]["brier"])
        self.assertEqual(self.db.dispatch("status")["cash"], 10000)
        backup = self.db.dispatch("backup")
        dest = self.path.with_name("restored.sqlite3")
        Core.restore(self.path.parent / "backups" / backup["name"], dest, sha256=backup["sha256"])
        other = Core(dest, 131.35)
        self.addCleanup(other.close)
        self.assertEqual(other.dispatch("forwardReport"), snapshot)

    def test_lock_integrity_and_leakage_guards(self):
        for item in [dict(prob=True),dict(prob=-1),dict(cutoff=1800000000),
                     dict(locked=0),dict(cohort="unknown"),dict(outcome="yes")]:
            with self.assertRaises(ValueError):
                self.entry("lock", {**self.call, **item})
        with self.assertRaises(ValueError):
            self.db.dispatch("record", dict(kind="prediction", data=dict(protocol=MARKER)))
        with self.assertRaises(ValueError):
            self.entry("benchmark", self.market)
        self.entry("lock", self.call)
        for step, data in [("lock", self.call), ("resolve", self.done),
                           ("benchmark", {**self.market, "bid":5300})]:
            with self.assertRaises(ValueError):
                self.entry(step, data)
        self.entry("benchmark", self.market)
        with self.assertRaises(ValueError):
            self.entry("benchmark", self.market)
        self.now.return_value += 120
        self.entry("resolve", {**self.done, "outcome":"void"})
        with self.assertRaises(ValueError):
            self.entry("resolve", self.done)
        h = self.db.dispatch("forwardReport")["cohorts"]["holdout"]
        self.assertEqual(h["void"], 1)
        self.assertIsNone(h["brier"])

    def test_early_cutoff_and_rewound_clock(self):
        self.entry("lock", self.call)
        for delta in (-1,120,300):
            self.now.return_value = 1800000000 + delta
            with self.assertRaises(ValueError):
                self.entry("benchmark", self.market)

    def test_global_clock_reversal_cannot_backdate_other_cases(self):
        self.entry("lock", self.call)
        self.now.return_value += 121
        self.entry("resolve", self.done)
        self.now.return_value -= 120
        with self.assertRaisesRegex(ValueError, "clock"):
            self.entry("lock", {**self.call, "case": "P02"})

    def test_calibration_edges(self):
        rows = [dict(prob=10000, outcome="no"),dict(prob=0, outcome="no")]
        result = scores(rows)
        self.assertEqual(result["brier"], .5)
        self.assertEqual([g["bin"] for g in result["calibration"]], [0,4])
        lo, hi = band(5,10)
        self.assertAlmostEqual(lo,.23659,4)
        self.assertAlmostEqual(hi,.76341,4)

    def test_versioned_history_rejection_and_legacy_replay(self):
        for identifier in (" ", "free text", True, "x"*37):
            with self.assertRaises(ValueError):
                self.entry("lock", dict(self.call, model=identifier))
        self.entry("lock", dict(self.call, model="ridge-v1"))
        self.entry("benchmark", self.market)
        self.entry("lock", dict(self.call, case="P02", model="ridge-v1"))
        self.entry("lock", dict(self.call, case="P03", prob=1000))
        self.entry("lock", dict(self.call, case="P04", cohort="practice"))
        with self.assertRaises(ValueError):
            self.entry("reject", dict(case="P02", reason="bad-result"))
        self.entry("reject", dict(case="P02", reason="bad-input"))
        with self.assertRaises(ValueError):
            self.entry("benchmark", dict(self.market, case="P02"))
        self.now.return_value += 120
        with self.assertRaises(ValueError):
            self.entry("reject", dict(case="P01", reason="duplicate"))
        self.entry("resolve", dict(self.done, case="P03"))
        self.now.return_value += 1
        self.entry("resolve", dict(self.done, outcome="no"))
        report = self.db.dispatch("forwardReport")
        group = report["cohorts"]["holdout"]
        self.assertEqual((group["rejected"], group["resolved"], group["pending"]), (1,2,0))
        self.assertEqual(group["versions"]["ridge-v1"]["rejected"], 1)
        self.assertEqual(group["versions"]["legacy-manual"]["resolved"], 1)
        self.assertEqual([v["case"] for v in group["history"]], ["P03","P01"])
        self.assertEqual(report["cohorts"]["practice"]["history"], [])
        latest = group["history"][-1]
        self.assertAlmostEqual(latest["bias"], -.1)
        self.assertAlmostEqual(latest["brier"], .65)
        self.assertAlmostEqual(latest["log"], group["logLoss"])
        self.assertEqual(latest["net"], -5400)
        backup = self.db.dispatch("backup")
        dest = self.path.with_name("rehydrated.sqlite3")
        Core.restore(self.path.parent / "backups" / backup["name"], dest, sha256=backup["sha256"])
        other = Core(dest, 131.35)
        self.addCleanup(other.close)
        self.assertEqual(other.dispatch("forwardReport"), report)
