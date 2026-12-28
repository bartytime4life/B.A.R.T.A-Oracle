"""Only disposable paper ledgers are opened here."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from core import Core
from storage import ledger_home
from oracle import OracleServer, LAB_PRICE


@unittest.skipUnless(sys.platform == "linux", "Linux workspace storage")
class StorageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.workspace = self.base / ".oracle-local"
        self.standard = self.base / ".barta-oracle"
        for scope in [patch.dict(os.environ, HOME=tmp.name, ORACLE_HOME=""),
                      patch("storage.WORKSPACE", self.workspace)]:
            scope.start()
            self.addCleanup(scope.stop)

    def test_one_home_both_start_orders_and_conflicts(self):
        self.assertEqual(ledger_home(), self.standard)
        with OracleServer(self.workspace) as first:
            first.core.dispatch("record", {"kind": "note", "data": {"test": 1}})
            self.assertEqual(ledger_home(), self.workspace)
            with self.assertRaisesRegex(ValueError, "in use"):
                OracleServer(ledger_home(), kalshi_balance=True)
        with OracleServer(ledger_home(), kalshi_balance=True) as second:
            self.assertEqual(second.core.dispatch("verify")["events"], 2)
            with self.assertRaisesRegex(ValueError, "in use"):
                OracleServer(self.workspace)
            receipt = second.core.dispatch("backup")
        original = self.workspace / "oracle.sqlite3"
        backup = self.workspace / "backups" / receipt["name"]
        restored = self.standard / "oracle.sqlite3"
        Core.restore(backup, restored, sha256=receipt["sha256"])
        self.assertEqual(Core.inspect(restored)["head"], receipt["head"])
        before = [f.read_bytes() for f in (original, restored)]
        with self.assertRaisesRegex(ValueError, "Two paper ledgers"):
            ledger_home()
        with patch.dict(os.environ, ORACLE_HOME=str(self.standard)):
            self.assertEqual(ledger_home(), self.standard)
            self.assertEqual(ledger_home(self.workspace), self.workspace)
        self.assertEqual(before, [f.read_bytes() for f in (original, restored)])

    def test_workspace_with_shared_permissions_is_not_auto_selected(self):
        Core(self.workspace / "oracle.sqlite3", LAB_PRICE).close()
        self.workspace.chmod(0o755)
        with self.assertRaisesRegex(ValueError, "ownership"):
            ledger_home()
