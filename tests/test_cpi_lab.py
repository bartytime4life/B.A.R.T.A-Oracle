"""Public first prints and isolated, synthetic practice records only."""
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cpi_lab as lab
from core import Core
from forward_lab import scores
import macro


class FirstPrintTests(unittest.TestCase):
    def setUp(self):
        self.archive = macro.release()["cpi"]
        self.calendar = json.loads(lab.checked("evidence/cpi53-calendar.json", lab.CALENDAR))

    def test_independent_scores_and_chronology(self):
        data = lab.release()
        self.assertFalse(data["tradeEligible"])
        self.assertEqual(data["verdict"], "ABSTAIN")
        self.assertEqual(len(data["missing"]), 5)
        self.assertEqual([g["count"] for g in data["groups"]], [95, 48, 47])
        actual = [r[3][6] for r in self.archive]
        loss, logs = [], []
        for i, row in enumerate(data["rows"], start=len(actual)-95):
            self.assertLess(row["last"], row["cutoff"])
            self.assertLess(row["cutoff"], row["release"])
            self.assertEqual(row["count"], i)
            p = (1 + sum(x >= 3 for x in actual[i-12:i])) / 14
            self.assertEqual(row["year"], p)
            y = actual[i] >= 3
            self.assertEqual(row["yes"], int(y))
            loss.append((p-y)**2)
            logs.append(-math.log(p if y else 1-p))
        group = data["groups"][0]
        self.assertEqual(group["hits"], 33)
        self.assertAlmostEqual(group["brier"]["year"]["loss"], sum(loss)/95)
        self.assertAlmostEqual(group["log"]["year"]["loss"], sum(logs)/95)
        self.assertAlmostEqual(group["brier"]["expanding"]["loss"], 0.2304762220635)
        self.assertEqual(sum(b["count"] for b in group["bins"]), 95)
        for score in ("brier", "log"):
            for baseline in ("six", "expanding", "flat"):
                delta, lo, hi = group[score][baseline]["delta"]
                self.assertAlmostEqual(delta, group[score]["year"]["loss"]-group[score][baseline]["loss"])
                self.assertLess(lo, 0)
                self.assertGreater(hi, 0)

    def test_damaged_study_is_withheld(self):
        from discovery import load_studies, STUDIES
        with patch.object(lab, "RECENT", "0"*64):
            data, unavailable = load_studies()
        self.assertEqual(unavailable, {"cpi":"ValueError"})
        self.assertEqual(set(data), set(STUDIES) - {"cpi"})

    def test_tampering_missingness_and_late_reports(self):
        with self.assertRaises(ValueError):
            lab.checked("evidence/cpi53-releases.json", "0"*64)
        for data in (self.archive[:-1], self.archive + [self.archive[-1]]):
            with self.assertRaises(ValueError):
                lab.replay(data, self.calendar)
        recent = lab.practice()["prints"]
        with self.assertRaises(ValueError):
            lab.probabilities(recent, "2026-12", recent[-1][1])
        with self.assertRaises(ValueError):
            lab.probabilities(recent[:-1], "2026-12", "2027-01-01")
        recent[-1][3] = None
        with self.assertRaises(ValueError):
            lab.probabilities(recent, "2026-12", "2027-01-01")

    def test_revisions_and_future_changes_cannot_leak(self):
        original = lab.replay(self.archive, self.calendar)
        for row in self.archive:
            row[3][:6] = [999]*6
            row[3][7] = -999
            row[4] = [999]*8
        self.assertEqual(lab.replay(self.archive, self.calendar), original)
        self.archive[-1][3][6] = 100
        altered = lab.replay(self.archive, self.calendar)
        self.assertEqual(altered[:-1], original[:-1])
        for model in lab.MODELS:
            self.assertEqual(original[-1][model], altered[-1][model])
        self.assertNotEqual(original[-1]["yes"], altered[-1]["yes"])

    def test_bartlett_interval_by_double_sum(self):
        series = [1, 0, 1, -2, 0, -1, 2] * 3
        mean, lo, hi = lab.paired(series)
        n = len(series)
        v = sum((x-mean)*(y-mean)*max(0, 1-abs(i-j)/13)
                for i, x in enumerate(series) for j, y in enumerate(series))
        self.assertAlmostEqual(hi-lo, 3.92 * math.sqrt(v) / n)
        self.assertEqual(lab.paired([1]*30), [1, 1, 1])

    def test_practice_is_an_isolated_window(self):
        data = lab.practice()
        self.assertEqual(data["hits"], 8)
        self.assertEqual(data["year"], 9/14)
        self.assertIsNone(data["expanding"])
        self.assertEqual(data["entry"]["prob"], 6429)
        self.assertEqual(data["entry"]["cutoff"], 1799760600)

    def test_matched_log_loss_and_clipped_boundaries(self):
        data = scores([dict(prob=0, outcome="yes"), dict(prob=10000, outcome="no"),
                       dict(prob=7000, outcome="yes", benchmarked=1, ask=5500, bid=4500, fee=100, slip=0),
                       dict(prob=0, outcome="void"), dict(prob=10000)])
        self.assertAlmostEqual(data["logLoss"], -(2*math.log(1e-6)+math.log(.7))/3)
        self.assertAlmostEqual(data["pairedLog"], -math.log(.7))
        self.assertAlmostEqual(data["midpointLog"], -math.log(.5))
        self.assertIsNone(scores([])["logLoss"])

    def test_server_checks_time_case_receipt_and_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp, patch("core.time") as clock:
            db = Core(Path(tmp)/"synthetic.sqlite3", 130.0)
            try:
                payload = dict(receipt=lab.RECENT, confirmed=True)
                clock.time.return_value = 1799700000
                with self.assertRaises(ValueError):
                    db.dispatch("forwardEntry", dict(step="lock", input=lab.practice()["entry"]))
                for edit in (dict(confirmed=False), dict(confirmed=1), dict(receipt="old"), dict(prob=9000)):
                    with self.assertRaises(ValueError):
                        db.dispatch("cpiLock", {**payload, **edit})
                for timestamp in (1798200000, 1799760541, 1799760600):
                    clock.time.return_value = timestamp
                    with self.assertRaises(ValueError):
                        db.dispatch("cpiLock", payload)
                clock.time.return_value = 1799700000
                self.assertFalse(db.dispatch("cpiStatus")["registered"])
                db.dispatch("cpiLock", payload)
                self.assertTrue(db.dispatch("cpiStatus")["registered"])
                with self.assertRaises(ValueError):
                    db.dispatch("cpiLock", payload)
                self.assertEqual(db.dispatch("forwardReport")["rows"][0]["cohort"], "practice")
                outcome = dict(step="resolve", input=dict(case=lab.CPI_CASE, outcome="no", evidence="Fixture"))
                clock.time.return_value = 1799760600
                with self.assertRaises(ValueError):
                    db.dispatch("forwardEntry", outcome)
                clock.time.return_value += 86400
                db.dispatch("forwardEntry", outcome)
                self.assertTrue(db.dispatch("verify")["verified"])
            finally:
                db.close()
