"""Black-box accounting and persistence tests. All data here is invented."""
from __future__ import annotations

import hashlib
import json
import math
import random
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from core import Core

CSV = ("\ufeffDate,Open,High,Low,Close,Volume\r\n"
       "2021-01-04,10.12,11,10.00,10.13,500\r\n"
       "2021-01-05,10.13,11,9.99,10.04,0\r\n")
DATA = dict(name="LAB fixture", source="Internal simulation", license="Created here",
            asOf="2021-01-05", raw=CSV)
ORDER = dict(side="buy", qty=3, thesis="Accounting rehearsal", exit="End of test")


class LedgerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "test.sqlite3"
        self.book = Core(self.path, 91.31)
        self.addCleanup(self.book.close)

    def call(self, action, **kwargs):
        return self.book.dispatch(action, kwargs)

    def preview(self, **kwargs):
        return self.call("preview", **{**ORDER, **kwargs})

    def confirm(self, quote):
        return self.call("confirm", token=quote["token"], approved=True)

    def order(self, side, qty):
        return self.confirm(self.preview(side=side, qty=qty))

    def test_price_restricted_and_pinned(self):
        for mark in (0, -1, True, 0.001, math.inf, math.nan, "NaN", None):
            with self.subTest(mark=mark), self.assertRaises(ValueError):
                Core(":memory:", mark)
        with self.assertRaisesRegex(ValueError, "snapshot"):
            Core(self.path, 91.32)
        self.assertEqual(self.call("status")["price"], 91.31)

    def test_empty_database_is_not_silently_reset(self):
        empty = self.path.parent / "damaged.sqlite3"
        empty.touch()
        with self.assertRaisesRegex(ValueError, "verification"):
            Core(empty, 91.31)
        self.assertEqual(empty.stat().st_size, 0)

    def test_known_cent_values_and_basis(self):
        q = self.preview()
        self.assertEqual(q["amount"], 273.93)
        self.assertEqual(q["cost"], 0.28)
        self.assertEqual(q["total"], 274.21)
        self.assertEqual(q["cashAfter"], 9725.79)
        self.assertEqual(self.call("status")["cash"], 10000)
        s = self.confirm(q)
        self.assertEqual(s["cash"], q["cashAfter"])
        self.assertEqual(s["exposure"], q["after"])
        self.assertEqual(s["basis"], 274.21)
        self.assertEqual(s["unrealized"], -0.28)
        self.assertEqual(s["realized"], 0)
        self.assertEqual(s["equity"], 9999.72)
        partial = self.order("sell", 1)
        self.assertEqual(partial["realized"], -0.19)
        self.assertEqual(partial["basis"], 182.81)
        self.assertEqual(partial["unrealized"], -0.19)
        closed = self.order("sell", 2)
        self.assertEqual(closed["basis"], 0)
        self.assertEqual(closed["realized"], -0.57)
        self.assertEqual(closed["cash"], 9999.43)
        self.assertEqual(closed["equity"], closed["cash"])

    def test_cash_reconciles_over_random_round_trips(self):
        rng = random.Random(724)
        cents, shares, costs = 1_000_000, 0, 0
        for _ in range(45):
            buy = shares == 0 or (shares < 9 and rng.randrange(2) == 1)
            n = rng.randint(1, 2 if buy else min(shares, 3))
            fee = math.ceil(n * 9131 / 1000)
            cents -= (1 if buy else -1) * n * 9131 + fee
            costs += fee
            shares += n if buy else -n
            s = self.order("buy" if buy else "sell", n)
            self.assertEqual((s["cash"], s["shares"], s["costs"]), (cents / 100, shares, costs / 100))
            self.assertEqual(s["equity"], (1_000_000 - costs) / 100)
            self.assertAlmostEqual(s["realized"] + s["unrealized"], -s["costs"])

    def test_guardrails_and_denials(self):
        for p in [dict(qty=x) for x in (False, 1.0, "1", 0, -8, 1001)] + [
                dict(side="sell"), dict(side="short"), dict(exit=" "), dict(thesis=""),
                dict(symbol="OTHER"), dict(price=2), dict(allowMargin=True), dict(mode="live")]:
            with self.subTest(p=p), self.assertRaises(ValueError):
                self.preview(**p)
        self.assertTrue(all(e["kind"] == "deny" for e in self.call("events")["events"][:-1]))
        self.assertEqual(self.call("status")["equity"], 10000)
        with self.assertRaisesRegex(ValueError, "Insufficient cash"):
            self.preview(qty=110)
        with self.assertRaisesRegex(ValueError, "20%"):
            self.preview(qty=22)
        self.order("buy", 21)
        with self.assertRaisesRegex(ValueError, "20%"):
            self.preview(qty=1)

    def test_position_cap_uses_post_cost_equity(self):
        book = Core(":memory:", 100)
        self.addCleanup(book.close)
        with self.assertRaisesRegex(ValueError, "20%"):
            book.dispatch("preview", {**ORDER, "qty": 20})

    def test_turnover_reserves_liquidation_and_resets_at_utc_day(self):
        start = 1_700_000_000
        with patch("core.time.time", return_value=start):
            for _ in range(2):
                self.order("buy", 21)
                self.order("sell", 21)
            self.order("buy", 12)
            with self.assertRaisesRegex(ValueError, "turnover"):
                self.preview(qty=1)
            self.order("sell", 12)
        with patch("core.time.time", return_value=start + 86400):
            self.order("buy", 21)
        self.assertTrue(self.call("verify")["verified"])

    def test_approval_is_exact_and_single_use(self):
        q = self.preview()
        self.assertNotIn(q["token"], json.dumps(self.call("events")))
        for invalid in [dict(approved=1), dict(approved=False), dict(token="wrong"),
                        dict(qty=4), dict(price=1.00), dict(token={"invalid": 9})]:
            with self.assertRaises(ValueError):
                self.call("confirm", **{"token": q["token"], "approved": True, **invalid})
        self.assertEqual(self.call("status")["shares"], 0)
        self.confirm(q)
        with self.assertRaises(ValueError):
            self.confirm(q)
        self.assertEqual(self.call("status")["shares"], 3)

    def test_old_quotes_and_clock_regression(self):
        prev = self.preview()
        q = self.preview()
        with self.assertRaises(ValueError):
            self.confirm(prev)
        for offset in (-61, 0, 300):
            with patch("core.time.time", return_value=q["expires"] + offset):
                with self.assertRaisesRegex(ValueError, "expired"):
                    self.confirm(q)
        self.assertEqual(self.call("status")["shares"], 0)

    def test_preview_does_not_survive_restart(self):
        q = self.preview()
        other = Core(self.path, 91.31)
        self.addCleanup(other.close)
        with self.assertRaises(ValueError):
            other.dispatch("confirm", {"token": q["token"], "approved": True})

    def test_single_concurrent_fill(self):
        q = self.preview()

        def attempt(_):
            try:
                self.confirm(q)
                return 1
            except ValueError:
                return 0

        with ThreadPoolExecutor(max_workers=6) as pool:
            self.assertEqual(sum(pool.map(attempt, range(12))), 1)
        self.assertEqual(self.call("status")["shares"], ORDER["qty"])
        self.assertTrue(self.call("verify")["verified"])

    def test_stop_persists_and_invalidates_sale_preview(self):
        self.order("buy", 3)
        q = self.preview(side="sell")
        self.call("stop", stopped=True)
        other = Core(self.path, 91.31)
        self.addCleanup(other.close)
        self.assertTrue(other.dispatch("status")["stopped"])
        for side in ("buy", "sell"):
            with self.assertRaisesRegex(ValueError, "stop"):
                self.preview(side=side)
        with self.assertRaises(ValueError):
            self.confirm(q)
        with self.assertRaises(ValueError):
            self.call("stop", stopped="false")
        other.dispatch("stop", {"stopped": False})
        with self.assertRaises(ValueError):
            self.confirm(q)
        self.assertEqual(self.order("sell", 3)["shares"], 0)

    def test_journal_cannot_mutate_book(self):
        for forbidden in ("broker", "fill", "stop", "init", "confirm", "import"):
            with self.assertRaises(ValueError):
                self.call("record", kind=forbidden, data={"approved": True})
        with self.assertRaises(ValueError):
            self.call("live", order="buy")
        for data in ({}, [], {"v": float("nan")}, {"long": "x" * 66000}):
            with self.assertRaises(ValueError):
                self.call("record", kind="note", data=data)
        for kind in ("experiment", "decision", "prediction", "note"):
            self.call("record", kind=kind, data={"action": "buy", "qty": 5, "approved": True})
        self.assertEqual(self.call("status")["shares"], 0)

    def test_trial_counts_follow_bytes_even_when_metadata_changes(self):
        meta = self.call("import", **DATA)
        renamed = self.call("import", **{**DATA, "name": "other alias"})
        for row in (dict(config={"strategy": "trend"}), dict(config={"strategy": "hold"}, failed="short"),
                    dict(type="reveal"), dict(type="stress")):
            self.call("record", kind="experiment", data={**row, "dataset": meta["id"]})
        self.call("record", kind="note", data={"dataset": meta["id"], "type": "reveal"})
        self.assertEqual(self.call("trials", dataset=renamed["id"]),
                         dict(runs=2, failures=1, reveals=1, stresses=1))
        self.assertEqual(self.call("trials", dataset="LAB-42")["runs"], 0)
        with self.assertRaises(ValueError):
            self.call("trials", dataset="not here")

    def test_import_preserves_text_and_versions(self):
        meta = self.call("import", **DATA)
        expected = hashlib.sha256(CSV.encode()).hexdigest()
        self.assertEqual(meta["rawSha256"], expected)
        self.assertEqual(self.call("import", **DATA), meta)
        self.assertEqual(self.call("status")["events"], 2)
        for key, value in (("source", "Other"), ("license", "New terms"),
                           ("asOf", "2021-01-06"), ("raw", CSV.replace("10.04", "10.05"))):
            other = self.call("import", **{**DATA, key: value})
            self.assertNotEqual(other["id"], meta["id"])
        self.assertEqual(len(self.call("status")["datasets"]), 5)
        loaded = self.call("dataset", id=meta["id"])
        self.assertEqual(loaded["raw"], CSV)
        self.assertEqual(loaded["meta"], meta)
        self.assertEqual(loaded["bars"][1], dict(date="2021-01-05", open=10.13, high=11,
                                                 low=9.99, close=10.04, volume=0))
        with self.assertRaises(ValueError):
            self.call("dataset", id="unknown")
        self.assertTrue(self.call("verify")["verified"])

    def test_invalid_imports_are_atomic(self):
        first = self.call("status")["head"]
        for change in [dict(license=""), dict(source=" "), dict(asOf="2021-01-04"),
                       dict(asOf="9999-01-01"), dict(name="x" * 81), dict(raw=""),
                       dict(raw=CSV[:CSV.index("2021-01-05")]), dict(raw="x" * (4 * 1024 * 1024 + 1))]:
            with self.assertRaises(ValueError):
                self.call("import", **{**DATA, **change})
        for old, bad in [("Open", "price"), ("2021-01-05", "2021-01-04"),
                         ("2021-01-05", "2021-01-03"), ("2021-01-05", "2021-02-29"),
                         ("2021-01-04", "20210104"), ("9.99", "0.00"), ("10.04", "nan"),
                         ("9.99", "10.12"), ("10.04", "12"), ("11", "10000001"),
                         ("500", "1.1"), ("500", "-1"), ("500", "9007199254740992"),
                         ("500", "=1+1"), ("10.04", "1e1"), ("500", '"500')]:
            with self.subTest(field=bad), self.assertRaises(ValueError):
                self.call("import", **dict(DATA, raw=CSV.replace(old, bad)))
        with self.assertRaisesRegex(ValueError, "2 decimal"):
            self.call("import", **dict(DATA, raw=CSV.replace("10.12", "10.123")))
        self.assertEqual(self.call("status")["head"], first)
        self.assertEqual(self.call("status")["datasets"], [])

    def test_digest_independently_recomputed(self):
        self.call("record", kind="note", data={"β": "LAB", "a": 1.2})
        events = self.call("events")["events"]
        head = "0" * 64
        for e in events[::-1]:
            self.assertEqual(e["prev"], head)
            body = json.dumps(e["data"], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            raw = json.dumps([e["seq"], e["time"], e["kind"], body, head],
                             ensure_ascii=False, separators=(",", ":"))
            head = hashlib.sha256(raw.encode()).hexdigest()
            self.assertEqual(e["hash"], head)
        self.assertEqual(self.call("verify")["head"], head)

    def test_append_only_constraints_and_integrity_refusal(self):
        self.call("import", **DATA)
        for sql in ("UPDATE events SET body='{}'", "UPDATE datasets SET raw='bad'",
                    "DELETE FROM events", "DELETE FROM datasets"):
            with self.assertRaises(sqlite3.IntegrityError):
                self.book.db.execute(sql)
        self.assertTrue(self.call("verify")["verified"])
        self.book.db.execute("INSERT INTO datasets VALUES('orphan','unregistered')")
        self.assertFalse(self.call("verify")["verified"])
        for action in ("status", "preview", "confirm", "backup"):
            with self.assertRaisesRegex(ValueError, "verification"):
                self.call(action)
        with self.assertRaises(ValueError):
            Core(self.path, 91.31)

    def test_backup_restore_and_no_overwrite(self):
        self.call("import", **DATA)
        self.order("buy", 2)
        self.call("stop", stopped=True)
        snapshot = self.call("status")
        b = self.call("backup")
        backup = self.path.parent / "backups" / b["name"]
        self.assertEqual(b["sha256"], hashlib.sha256(backup.read_bytes()).hexdigest())
        self.call("record", kind="note", data={"v": "later"})
        target = self.path.parent / "restore.sqlite3"
        self.assertEqual(Core.inspect(backup)["head"], b["head"])
        for expected in (dict(sha256="0" * 64), dict(head="1" * 64)):
            with self.assertRaisesRegex(ValueError, "mismatch"):
                Core.restore(backup, target, **expected)
            self.assertFalse(target.exists())
        loaded = Core.restore(backup, target, sha256=b["sha256"], head=b["head"])
        self.assertEqual(loaded["head"], snapshot["head"])
        with self.assertRaises(ValueError):
            Core.restore(backup, self.path)
        other = Core(target, 91.31)
        self.addCleanup(other.close)
        self.assertEqual(other.dispatch("status"), snapshot)
        self.assertEqual(self.call("status")["events"], snapshot["events"] + 1)
        broken = self.path.parent / "broken.sqlite3"
        broken.write_bytes(b"corrupt backup")
        dest = self.path.parent / "invalid.sqlite3"
        with self.assertRaises(ValueError):
            Core.restore(broken, dest)
        self.assertFalse(dest.exists())


if __name__ == "__main__":
    unittest.main()
