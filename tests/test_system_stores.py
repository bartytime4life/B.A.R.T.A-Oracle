"""The Windows and Mac password stores and their key window. Every key here is invented.

On Windows and Mac the first tests use the real store, under a made-up name that is removed again.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

import alpaca
import connections
import key_store as ks
import system_stores as stores
import tk_key_window as window

ROOT = Path(ks.__file__).resolve().parent
REAL = ks.SYSTEM_STORE
ON_GITHUB = os.environ.get("GITHUB_ACTIONS") == "true"
IDENT, SECRET = "PKINVENTED0000000000", "invented-marker-" + "x" * 30


class Fake:
    """Stands in for a system store."""
    data, problem = None, ""

    def __init__(self, service="kalshi"):
        pass

    def ready(self):
        if Fake.problem:
            raise ks.Failure(Fake.problem)

    def unlock(self):
        Fake.problem = ""

    def read(self):
        return Fake.data

    def write(self, data):
        self.ready()
        Fake.data = data


@unittest.skipUnless(REAL, "Windows and Mac only")
class RealStoreTests(unittest.TestCase):
    def setUp(self):
        change = patch.object(stores, "PREFIX", "Oracle test " + uuid.uuid4().hex)
        change.start()
        self.addCleanup(change.stop)
        try:
            REAL().ready()
        except ks.Failure:
            if ON_GITHUB:
                raise
            self.skipTest("The password store is locked or missing")
        for service in ks.SERVICES:
            self.addCleanup(REAL(service).delete)

    def test_each_key_can_be_added_read_replaced_and_removed(self):
        for service in ks.SERVICES:
            store = REAL(service)
            with self.subTest(service=service):
                self.assertEqual(store.state(), "absent")
                with self.assertRaisesRegex(ks.Failure, "none"):
                    store.read()
                # An RSA key with its ID takes about 1,800 bytes, the most Oracle saves.
                for data in (service.encode() * 200, b"second"):
                    store.write(data)
                    self.assertEqual((store.state(), store.read()), ("saved", data))
                store.delete()
                store.delete()
                self.assertEqual(store.state(), "absent")

    @unittest.skipUnless(ON_GITHUB, "Uses the real name of a key, so never on a person's own computer")
    def test_a_helper_process_reads_what_the_window_saved(self):
        with patch.object(stores, "PREFIX", "B.A.R.T.A Oracle"):
            try:
                self.assertEqual(window.save("alpaca", {"id": IDENT, "key": SECRET}), "")
                done = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "alpaca.py"), "status"],
                                      capture_output=True, timeout=40, env=connections.helper_env())
                self.assertEqual((done.returncode, json.loads(done.stdout)), (0, {"code": "saved"}))
                self.assertNotIn(b"marker", done.stdout + done.stderr)
            finally:
                REAL("alpaca").delete()
            self.assertEqual(REAL("alpaca").state(), "absent")


class PlainTextTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        for change in (patch.object(ks, "SYSTEM_STORE", Fake), patch.object(ks, "PasswordStore", Fake),
                       patch("price_net.PasswordStore", Fake), patch.object(ks.Path, "home", return_value=self.home),
                       patch.object(ks, "require_desktop_user"), patch("price_net.require_desktop_user"),
                       patch.multiple(Fake, data=None, problem="")):
            change.start()
            self.addCleanup(change.stop)

    def test_a_locked_or_missing_store_saves_nothing_anywhere(self):
        for code in ("locked", "store"):
            with patch.object(Fake, "problem", code):
                said = window.save("alpaca", {"id": IDENT, "key": SECRET})
            self.assertEqual(said, alpaca.ERRORS[code])
            self.assertNotIn("marker", said)
        with patch.object(ks, "parse_id"), patch.object(ks, "parse_key"):
            with self.assertRaises(ks.Failure):
                ks.save(b"invented", b"invented", "folder")
        self.assertEqual((Fake.data, list(self.home.iterdir())), (None, []))

    def test_kalshi_needs_an_id_and_a_file(self):
        self.assertIn("key ID", window.save("kalshi", {"id": "marker"}))
        self.assertIn("file", window.save("kalshi", {"id": str(uuid.uuid4())}))
        bad = self.home / "bad.key"
        bad.write_bytes(b"marker")
        said = window.save("kalshi", {"id": str(uuid.uuid4())}, str(bad))
        self.assertNotIn("marker", said)
        self.assertIsNone(Fake.data)

    def test_no_message_offers_the_private_folder(self):
        for service in ks.SERVICES:
            for code in ("locked", "denied", "none", "key", "failed"):
                self.assertNotIn("folder", window.problem(service, code))
        for text in ks.STORE_HELP.values():
            self.assertNotIn("folder", text)

    def test_the_window_takes_a_key_and_reports_one_word(self):
        try:
            import tkinter
            root = tkinter.Tk()
        except Exception as problem:  # No Tk, or no display
            if ON_GITHUB and REAL:
                raise
            self.skipTest(f"No Tk display ({type(problem).__name__})")
        heard, out = [], io.StringIO()
        Fake.problem = "locked"
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            shown = window.Window(root, "alpaca", lambda: heard.append(True))
            self.assertTrue(shown.saver.instate(["disabled"]))
            self.assertEqual(shown.entries["key"]["show"], "•")
            shown.unlock.invoke()
            self.assertFalse(shown.saver.instate(["disabled"]))
            shown.entries["id"].insert(0, "AKLIVE")
            shown.entries["key"].insert(0, SECRET)
            shown.saver.invoke()
            self.assertEqual((heard, shown.notice["text"]), ([], alpaca.ERRORS["id"]))
            shown.entries["id"].delete(0, "end")
            shown.entries["id"].insert(0, IDENT)
            shown.saver.invoke()
        self.assertEqual((heard, json.loads(Fake.data)), ([True], {"id": IDENT, "key": SECRET}))
        self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
