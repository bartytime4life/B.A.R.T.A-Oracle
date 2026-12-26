"""Boundary and independent accounting checks on fictional LAB snapshots."""
import unittest
from unittest.mock import patch

from adapters import LocalPaper, Mode, SnapshotSource, reconcile
from core import Core

BUY = {"side": "buy", "qty": 3, "thesis": "test", "exit": "test"}


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.core = Core(":memory:", 131.35)
        self.addCleanup(self.core.close)
        self.paper = LocalPaper(self.core, 131.35)

    def test_only_paper_can_be_constructed(self):
        source: SnapshotSource = self.paper
        self.assertIs(source.mode, Mode.PAPER)
        self.assertEqual(source.snapshot()["cash"], 10000)
        for mode in (*[m for m in Mode if m is not Mode.PAPER], "live", "paper", None):
            with self.assertRaises(ValueError):
                LocalPaper(self.core, 131.35, mode)
        for action in ("live", "record", "automation", "reconcile", "fill"):
            with self.assertRaises(ValueError):
                self.paper.dispatch(action, {})

    def test_valid_buy_partial_sale_and_full_exit(self):
        for side, qty in (("buy", 3), ("sell", 1), ("sell", 2)):
            q = self.paper.dispatch("preview", dict(BUY, side=side, qty=qty))
            result = self.paper.dispatch("confirm", {"token": q["token"], "approved": True})
            self.assertEqual(result, self.paper.snapshot())
            self.assertEqual(result["cash"], q["cashAfter"])
        self.assertEqual(result["shares"], 0)
        self.assertEqual(result["equity"], 9999.19)

    def test_snapshots_reject_each_inconsistency(self):
        snapshot = self.paper.snapshot()
        for field, bad in (("cash", 9999), ("shares", True), ("equity", float("nan")),
                           ("basis", .01), ("price", 120), ("costs", .0001), ("realized", 1),
                           ("unrealized", -1), ("verified", False), ("stopped", 0),
                           ("exposure", 0.01)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                reconcile({**snapshot, field: bad}, 131.35)
        # A perfectly balanced, but overweight, hypothetical 25% position.
        with self.assertRaises(ValueError):
            reconcile(dict(snapshot, cash=7500, basis=2500, shares=25,
                           price=100, exposure=0.25), 100)

    def test_inconsistent_preflight_prevents_fill_and_locks(self):
        token = self.paper.dispatch("preview", BUY)["token"]
        original = self.core.dispatch
        def bad(action, payload):
            state = original(action, payload)
            return dict(state, cash=9999) if action == "status" else state
        with patch.object(self.core, "dispatch", side_effect=bad):
            with self.assertRaisesRegex(ValueError, "locked"):
                self.paper.dispatch("confirm", {"token": token, "approved": True})
        self.assertTrue(self.paper.snapshot()["stopped"])
        self.assertEqual(self.paper.snapshot()["shares"], 0)
        with self.assertRaises(ValueError):
            self.paper.dispatch("stop", {"stopped": False})

    def test_inconsistent_confirmation_locks_without_retry(self):
        token = self.paper.dispatch("preview", BUY)["token"]
        original = self.core.dispatch
        def bad(action, payload):
            state = original(action, payload)
            return dict(state, exposure=0) if action == "confirm" else state
        with patch.object(self.core, "dispatch", side_effect=bad):
            with self.assertRaisesRegex(ValueError, "committed"):
                self.paper.dispatch("confirm", {"token": token, "approved": True})
        self.assertTrue(self.paper.snapshot()["stopped"])
        self.assertEqual(self.paper.snapshot()["shares"], 3)
        events = self.core.dispatch("events")["events"]
        self.assertEqual(sum(e["kind"] == "fill" for e in events), 1)


if __name__ == "__main__":
    unittest.main()
