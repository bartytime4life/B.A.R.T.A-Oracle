"""Closed, synthetic application ledgers only."""
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from scripts import release_desk as rd


@unittest.skipUnless(sys.platform == "linux", "Linux directory locks")
class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.src, self.dst, self.out = root/"app", root/"snap", root/"copy"
        self.src.mkdir(mode=0o700)
        self.path = self.src/rd.LEDGERS[0]
        core = rd.Core(self.path, 131.35)
        try:
            q = core.dispatch("preview", dict(side="buy", qty=1, thesis="test", exit="test"))
            core.dispatch("confirm", dict(token=q["token"], approved=True))
            core.dispatch("stop", dict(stopped=True))
            self.status = core.dispatch("status")
        finally:
            core.close()

    def test_roundtrip(self):
        import test_kalshi_paper as tk
        import test_stock_paper as tp
        fixture = tk.PaperOrderTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        fixture.ticket()
        fixture.desk.close()
        (fixture.home/rd.LEDGERS[3]).rename(self.src/rd.LEDGERS[3])
        with patch("stock_paper._now", return_value=tp.NOW):
            book = rd.stock_paper.StockPaper(self.src, prices=tp.Fixed())
            try:
                book.dispatch("managedSetup", {"setup": tp.SETUP, "restart": False})
                self.assertTrue(book.dispatch("managedOrder", dict(fund="us", side="buy", shares=1,
                                limit=10000, reason="Synthetic allocation"))["waiting"])
            finally:
                book.close()
        import test_forward55 as tf
        import test_stock_weekly as tw
        rd.field55.collect(self.src, tf.fake, lambda: tf.AT, weather_only=True)
        weekly = tw.WeeklyCase()
        self.addCleanup(weekly.doCleanups)
        with patch.object(tw.Real, "id", rd.stock_feed.Alpaca.id), patch.object(
                tw.Real, "names", rd.stock_feed.Alpaca.names):
            weekly.setUp()
            weekly.desk.close()
            (weekly.home/rd.LEDGERS[2]).rename(self.src/rd.LEDGERS[2])
        expected = rd.inventory(self.src)
        self.assertEqual(len(expected), 5)
        digest = rd.transfer(self.src, self.dst)
        self.assertEqual(rd.verify(self.dst, digest), expected)
        rd.transfer(self.dst, self.out, digest)
        self.assertEqual(rd.inventory(self.out), expected)
        core = rd.Core(self.out/rd.LEDGERS[0], 131.35)
        try:
            self.assertEqual(core.dispatch("status"), self.status)
        finally:
            core.close()
        with self.assertRaises(ValueError):
            rd.transfer(self.dst, self.out, digest)

    def test_damage(self):
        digest = rd.transfer(self.src, self.dst)
        with self.assertRaises(ValueError):
            rd.transfer(self.dst, self.out, "0"*64)
        (self.dst/rd.LEDGERS[0]).write_bytes(b"broken")
        with self.assertRaises((ValueError, sqlite3.DatabaseError)):
            rd.transfer(self.dst, self.out, digest)
        self.assertFalse(self.out.exists())

    def test_space_and_interruption(self):
        with patch.object(rd.shutil, "disk_usage", return_value=Mock(free=0)), self.assertRaises(ValueError):
            rd.transfer(self.src, self.dst)
        self.assertFalse(self.dst.exists())
        with patch.object(rd.shutil, "copyfileobj", side_effect=OSError), self.assertRaises(OSError):
            rd.transfer(self.src, self.dst)
        self.assertTrue((self.dst/".incomplete").exists())
        with self.assertRaises(ValueError):
            rd.transfer(self.dst, self.out)

    def test_active_or_incompatible(self):
        with rd.exclusive_ledger(self.src), self.assertRaises(ValueError):
            rd.transfer(self.src, self.dst)
        with rd.closing(sqlite3.connect(self.path)) as db:
            db.execute("PRAGMA user_version=987")
        with self.assertRaises(ValueError):
            rd.transfer(self.src, self.dst)
