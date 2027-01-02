"""The page for everything automatic, and the remembered menu. Looking starts nothing and asks no site."""
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import automatic
import field55
import oracle


@unittest.skipUnless(sys.platform == "linux", "Part of the Linux desktop app")
class AutomaticTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for item in (patch("socket.socket.connect", side_effect=AssertionError("No site may be asked")), patch.object(field55, "scheduler", lambda *_: "off")):
            item.start()
            self.addCleanup(item.stop)
        self.server = oracle.OracleServer(Path(folder.name), kalshi_balance=True)
        self.addCleanup(self.server.server_close)

    def rows(self):
        found = self.server.automatic.dispatch("automatic", {})
        self.assertEqual(found["unknown"], [])
        return {r["key"]: r for r in found["rows"]}

    def test_every_part_is_listed_and_nothing_is_on_at_first(self):
        rows = self.rows()
        self.assertEqual(tuple(rows), automatic.Automatic.PARTS)
        self.assertEqual({k: r["state"] for k, r in rows.items()}, {"week": "setup", "reading": "off", "arena": "setup", "evening": "setup", "copies": "setup", "weather": "off", "updates": "off", "notes": "always"})
        # A part that still needs its setup or a lock has no switch here, and the weather checks never have one.
        self.assertEqual({k for k, r in rows.items() if r["switch"]}, {"reading"})
        for r in rows.values():
            self.assertTrue(r["what"] and r["contacts"])

    def test_the_reading_row_follows_its_switch(self):
        self.server.reading.dispatch("readingSwitch", {"on": True})
        r = self.rows()["reading"]
        self.assertEqual((r["state"], r["next"] > 0), ("on", True))
        self.assertIn("federalreserve.gov, eia.gov, techcrunch.com", r["contacts"])
        for key in ("fed-news", "fed-speeches", "fed-testimony", "fed-notes", "eia", "press", "sec"):
            self.server.reading.dispatch("readingHide", {"source": key, "hidden": True})
        self.assertIn("No site", self.rows()["reading"]["contacts"])

    def test_a_locked_arena_gets_its_switch(self):
        self.server.arena.model = lambda: "a" * 64
        self.server.arena.dispatch("arenaLock", {"understood": True})
        self.assertEqual((self.rows()["arena"]["switch"], self.rows()["arena"]["state"]), ("arena", "off"))
        self.server.arena.dispatch("arenaSwitch", {"on": True})
        self.assertEqual(self.rows()["arena"]["state"], "on")

    def test_a_broken_part_is_named_and_hides_no_other(self):
        with patch.object(self.server.copies, "status", side_effect=OSError("secret path")), redirect_stderr(StringIO()) as said:
            found = self.server.automatic.dispatch("automatic", {})
        self.assertEqual((found["unknown"], len(found["rows"])), (["the copies of your records"], 7))
        self.assertNotIn("secret", said.getvalue())

    def test_the_menu_choice_is_remembered(self):
        self.assertFalse(self.server.automatic.full())
        self.assertEqual(self.server.automatic.dispatch("menuFull", {"full": True}), {"full": True})
        self.assertTrue(automatic.Automatic(self.server).full())
        (Path(self.server.fleet_home) / automatic.MENU).write_text("{")
        self.assertFalse(self.server.automatic.full())
        for action, payload in (("menuFull", {"full": 1}), ("menuFull", {}), ("automatic", {"x": 1})):
            with self.subTest(payload), self.assertRaises(ValueError):
                self.server.automatic.dispatch(action, payload)


if __name__ == "__main__":
    unittest.main()
