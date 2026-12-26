import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import terminal as t


class TerminalTest(unittest.TestCase):
    def test_coverage(self):
        cases = t.catalog()
        self.assertEqual(sum(x["count"] for x in cases), 527)
        for case in cases:
            days = t.calendar(case)
            self.assertEqual((days[0], days[-1], len(days)),
                             (case["first"], case["last"], case["count"]))
            self.assertNotIn("2025-01-09", days)
            self.assertNotIn(case["suspension"], days)
            self.assertNotIn("rows", case)

    def setUp(self):
        self.rows = [dict(symbol="NKLAQ", symbol_id=22480, timestamp=d+"T05:00:00Z",
                          is_gap=False, gap_fill_method=0, open=10, close=10, high=12,
                          low=4, volume=25, trade_count=3)
                     for d in t.calendar(t.CASES["NKLA"])]
        self.rows[2]["close"] = 5

    def raw(self):
        return b"\n".join(json.dumps(r).encode() for r in self.rows)

    def test_reject(self):
        self.assertEqual(t.summarize("NKLA", self.raw())["drawdownPct"], -50)
        for bad in [dict(symbol="NKLA"), dict(symbol_id=1), dict(is_gap=True),
                    dict(timestamp=self.rows[0]["timestamp"]), dict(close=float("nan")),
                    dict(gap_fill_method=1), dict(volume=0), dict(high=8), dict(trade_count=True)]:
            with self.subTest(bad=bad), patch.dict(self.rows[1], bad), self.assertRaises(ValueError):
                t.summarize("NKLA", self.raw())
        self.rows.pop()
        with self.assertRaises(ValueError):
            t.summarize("NKLA", self.raw())

    def test_unapproved_revision_never_saved(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "new"
            with patch.object(t, "catalog", return_value=[t.catalog()[1]]), patch.object(
                    t, "fetch", return_value=self.raw()), self.assertRaisesRegex(ValueError, "changed"):
                t.audit(out, True)
            self.assertEqual(list(out.iterdir()), [])
            with self.assertRaises(FileExistsError):
                t.audit(out, True)
