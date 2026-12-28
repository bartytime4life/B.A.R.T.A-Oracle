"""Key setup. Uses only generated keys, invented IDs, a temporary home and a fake password store."""
import contextlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import threading
from http.client import HTTPConnection
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

import connections
import key_store as ks
import oracle

try:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519
except ImportError:
    ed25519 = None

LINUX = sys.platform == "linux"


def new_key():
    pem = ed25519.Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    return str(uuid.uuid4()).encode(), pem.strip()


class FakeStore:
    """Stands in for the desktop password store. Never touches a real one."""
    data, locked, missing, broken = None, False, False, False

    def __init__(self, service="kalshi"):
        pass

    def state(self):
        if FakeStore.missing:
            raise ks.Failure("store")
        return "absent" if FakeStore.data is None else "locked" if FakeStore.locked else "saved"

    def ready(self):
        if FakeStore.missing:
            raise ks.Failure("store")
        if FakeStore.locked:
            raise ks.Failure("locked")

    def read(self):
        self.ready()
        if FakeStore.data is None:
            raise ks.Failure("none")
        return FakeStore.data

    def write(self, data):
        self.ready()
        if FakeStore.broken:
            raise ks.Failure("store")
        FakeStore.data = data

    def delete(self):
        self.ready()
        FakeStore.data = None


@unittest.skipUnless(LINUX and ed25519, "Linux with the optional cryptography package")
class StorageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.folder = self.home / ks.FOLDER
        for change in (patch.object(ks.Path, "home", return_value=self.home),
                       patch.object(ks, "PasswordStore", FakeStore),
                       patch.object(ks, "require_desktop_user"),
                       patch.multiple(FakeStore, data=None, locked=False, missing=False, broken=False)):
            change.start()
            self.addCleanup(change.stop)

    def code(self):
        return ks.status()["code"]

    def loaded(self):
        return (ks._store_pair if ks.locate() == "store" else ks._folder_pair)()

    def test_add_replace_and_remove_in_each_place(self):
        for place in ks.PLACES:
            with self.subTest(place=place):
                self.assertEqual(self.code(), "none")
                for _ in range(2):
                    pair = new_key()
                    ks.save(pair[0] + b"\n", pair[1] + b"\n", place)
                    self.assertEqual(ks.status(), {"code": "saved", "where": place, "copies": [],
                                                   "movable": place == "folder"})
                    self.assertEqual(self.loaded(), pair)
                ks.remove()
                self.assertEqual(self.code(), "none")
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_folder_files_are_private(self):
        ks.save(*new_key(), "folder")
        self.assertEqual(self.folder.stat().st_mode & 0o777, 0o700)
        self.assertEqual({p.name for p in self.folder.iterdir()}, {ks.ID_FILE, ks.KEY_FILE})
        for path in self.folder.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_failed_save_keeps_the_old_key(self):
        old = new_key()
        ks.save(*old, "folder")
        real = os.replace
        for failing in (ks.ID_FILE, ks.KEY_FILE):
            def replace(source, target, **options):
                if target == failing and source.startswith(".new-"):
                    raise OSError("synthetic")
                return real(source, target, **options)
            with patch.object(ks.os, "replace", replace), self.assertRaisesRegex(ks.Failure, "files"):
                ks.save(*new_key(), "folder")
            self.assertEqual(self.loaded(), old)
            self.assertEqual(len(list(self.folder.iterdir())), 2)
        with patch.object(ks.os, "fsync", side_effect=OSError("synthetic")), self.assertRaises(ks.Failure):
            ks.save(*new_key(), "folder")
        self.assertEqual(self.loaded(), old)
        # The folder itself can fail to sync after both files were replaced.
        sync = os.fsync

        def late(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError("synthetic")
            sync(fd)
        with patch.object(ks.os, "fsync", late), self.assertRaisesRegex(ks.Failure, "files"):
            ks.save(*new_key(), "folder")
        self.assertEqual(self.loaded(), old)
        self.assertEqual(len(list(self.folder.iterdir())), 2)
        ks.remove()
        with patch.object(ks.os, "fsync", late), self.assertRaisesRegex(ks.Failure, "files"):
            ks.save(*new_key(), "folder")
        self.assertEqual(list(self.folder.iterdir()), [])
        ks.save(*old, "store")
        with patch.object(FakeStore, "broken", True), self.assertRaisesRegex(ks.Failure, "store"):
            ks.save(*new_key(), "store")
        self.assertEqual(self.loaded(), old)

    def test_invalid_keys_change_nothing(self):
        ident, pem = new_key()
        for bad, code in (((b"not-an-id", pem), "id"), ((ident, b"not a key"), "key"),
                          ((ident, pem[:60]), "key"), ((b"", pem), "id")):
            for place in ks.PLACES:
                with self.assertRaisesRegex(ks.Failure, code):
                    ks.save(*bad, place)
        with self.assertRaisesRegex(ks.Failure, "failed"):
            ks.save(ident, pem, "elsewhere")
        self.assertIsNone(FakeStore.data)
        self.assertFalse(self.folder.exists())

    def test_missing_or_locked_store_never_falls_back(self):
        for state, code in (("missing", "store"), ("locked", "locked")):
            with patch.object(FakeStore, state, True):
                with self.assertRaisesRegex(ks.Failure, code):
                    ks.save(*new_key(), "store")
                self.assertFalse(self.folder.exists())
        with patch.object(FakeStore, "missing", True):
            self.assertEqual(self.code(), "store")
            ks.save(*new_key(), "folder")
            self.assertEqual(self.code(), "saved")
        ks.remove()
        ks.save(*new_key(), "store")
        with patch.object(FakeStore, "locked", True):
            self.assertEqual(self.code(), "locked")
            with self.assertRaisesRegex(ks.Failure, "locked"):
                ks.remove()
        self.assertEqual(self.code(), "saved")

    def test_two_copies_wait_for_a_choice(self):
        first, second = new_key(), new_key()
        ks.save(*first, "folder")
        ks.save(*second, "store")
        self.assertEqual(ks.status(), {"code": "choose", "where": None,
                                       "copies": ["store", "folder"], "movable": False})
        for blocked in (ks.remove, ks.move):
            with self.assertRaisesRegex(ks.Failure, "choose"):
                blocked()
        with patch.object(FakeStore, "missing", True):
            self.assertEqual(self.code(), "choose")
        ks.choose("folder")
        self.assertEqual(self.loaded(), first)
        ks.choose("store")
        self.assertEqual(self.loaded(), second)
        with patch.object(FakeStore, "missing", True):
            self.assertEqual(self.code(), "store")
        # Removing the copy in use must not switch to the other one.
        ks.remove()
        self.assertEqual(ks.status()["copies"], ["folder"])
        self.assertEqual(self.code(), "choose")
        ks.choose("folder")
        self.assertEqual(self.loaded(), first)
        with self.assertRaisesRegex(ks.Failure, "choose"):
            ks.choose("store")

    def test_untracked_second_copy_also_waits(self):
        ks.save(*new_key(), "store")
        kept = FakeStore.data
        FakeStore.data = None
        ks.save(*new_key(), "folder")
        FakeStore.data = kept
        self.assertEqual(self.code(), "choose")

    def test_move_checks_the_copy_before_deleting_files(self):
        pair = new_key()
        ks.save(*pair, "folder")
        with patch.object(FakeStore, "broken", True), self.assertRaises(ks.Failure):
            ks.move()
        self.assertEqual(self.loaded(), pair)
        ks.move()
        self.assertEqual((ks.locate(), self.loaded()), ("store", pair))
        self.assertFalse((self.folder / ks.KEY_FILE).exists())

    def test_earlier_two_file_setup_needs_no_action(self):
        pair = new_key()
        self.folder.mkdir(0o700)
        for name, data in ((ks.OLD_ID_FILE, pair[0]), (ks.KEY_FILE, pair[1])):
            (self.folder / name).write_bytes(data + b"\n")
            (self.folder / name).chmod(0o600)
        before = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        for missing in (False, True):
            with patch.object(FakeStore, "missing", missing):
                self.assertEqual(self.code(), "saved")
                self.assertEqual(self.loaded(), pair)
        self.assertEqual({p.name: p.read_bytes() for p in self.folder.iterdir()}, before)

    def test_unsafe_files_are_reported(self):
        ks.save(*new_key(), "folder")
        key = self.folder / ks.KEY_FILE
        key.chmod(0o644)
        self.assertEqual(self.code(), "files")
        key.chmod(0o600)
        os.link(key, self.home / "copy")
        self.assertEqual(self.code(), "files")
        key.unlink()
        key.symlink_to(self.home / "copy")
        self.assertEqual(self.code(), "files")
        key.unlink()
        self.assertEqual(self.code(), "key")
        self.folder.chmod(0o755)
        self.assertEqual(self.code(), "folder")
        with self.assertRaisesRegex(ks.Failure, "folder"):
            ks.save(*new_key(), "folder")

    def test_picked_file_is_left_alone(self):
        import key_window
        ident, pem = new_key()
        source = self.home / "download.txt"
        source.write_bytes(pem + b"\r\n")
        ks.save(ident, key_window.read_download(str(source)), "store")
        self.assertEqual(self.loaded(), (ident, pem))
        self.assertEqual(source.read_bytes(), pem + b"\r\n")
        source.write_bytes(b"x" * (ks.KEY_LIMIT + 1))
        for path in (source, self.home, self.home / "absent"):
            with self.assertRaisesRegex(ks.Failure, "key"):
                key_window.read_download(str(path))
        for code in ks.ERRORS:
            self.assertTrue(key_window.message(ks.Failure(code)))
        self.assertNotIn("private", key_window.message(ValueError("private detail")).replace("private folder", ""))


class ServerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        # An unreachable bus address keeps the helpers away from any real password store.
        safe = patch.dict(os.environ, {"HOME": temp.name, "USERPROFILE": temp.name,
                                       "DBUS_SESSION_BUS_ADDRESS": "unix:path=/nonexistent/oracle-test"})
        safe.start()
        self.addCleanup(safe.stop)
        self.service = oracle.OracleServer(self.home / "ledger", kalshi_balance=True)
        self.addCleanup(self.service.server_close)
        thread = threading.Thread(target=self.service.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(self.service.shutdown)
        self.sent = []

    def post(self, action, payload=None, **changes):
        headers = {"Origin": self.service.origin, "X-Oracle-Session": self.service.token,
                   "Content-Type": "application/json", **changes}
        client = HTTPConnection("127.0.0.1", self.service.server_port, timeout=40)
        client.request("POST", "/api", json.dumps({"action": action, "payload": payload or {}}),
                       {k: v for k, v in headers.items() if v})
        response = client.getresponse()
        body = response.read()
        client.close()
        self.sent.append(body)
        return response.status, json.loads(body)

    ACTIONS = {"connections": {}, "connectionAdd": {"service": "kalshi"},
               "connectionRemove": {"service": "kalshi", "confirm": "remove"},
               "connectionMove": {"service": "kalshi", "confirm": "move"},
               "connectionChoose": {"service": "kalshi", "use": "store"}}

    def test_refuses_other_sessions_and_unexpected_fields(self):
        with patch("connections.subprocess.run") as run, patch("connections.subprocess.Popen") as start:
            for action, payload in self.ACTIONS.items():
                for bad in ({"Origin": ""}, {"Origin": "http://127.0.0.1:1"}, {"X-Oracle-Session": ""},
                            {"X-Oracle-Session": "0" * 64}):
                    self.assertEqual(self.post(action, payload, **bad)[0], 403)
                self.assertEqual(self.post(action, {**payload, "key": "x"})[0], 400)
                for field in payload:
                    self.assertEqual(self.post(action, {**payload, field: "other"})[0], 400)
                    self.assertEqual(self.post(action, {**payload, field: ["kalshi"]})[0], 400)
                    self.assertEqual(self.post(action, {k: v for k, v in payload.items() if k != field})[0], 400)
            run.assert_not_called()
            start.assert_not_called()
            self.service.connections = None
            for action, payload in self.ACTIONS.items():
                self.assertEqual(self.post(action, payload)[0], 403)

    def test_one_window_and_fixed_outcomes(self):
        saved = json.dumps({"code": "saved", "where": "store", "copies": [], "movable": False}).encode()
        for output, code, notice in ((b"saved\n", 0, "Key saved."), (b"cancelled\n", 0, "No change made."),
                                     (b"private text\n", 0, connections.WINDOW_FAILED),
                                     (b"", 1, connections.WINDOW_FAILED)):
            window = SimpleNamespace(returncode=None, stdout=io.BytesIO(output))
            window.poll = lambda w=window: w.returncode
            with patch("connections.subprocess.Popen", return_value=window) as start, \
                    patch("connections.subprocess.run",
                          return_value=subprocess.CompletedProcess([], 0, saved, b"")) as run:
                self.assertEqual(self.post("connectionAdd", self.ACTIONS["connectionAdd"]),
                                 (200, {"window": True, "notice": "", "services": []}))
                for action in ("connectionAdd", "connectionRemove"):
                    self.assertEqual(self.post(action, self.ACTIONS[action])[0], 503)
                self.assertTrue(self.post("connections")[1]["window"])
                start.assert_called_once()
                run.assert_not_called()
                window.returncode = code
                reply = self.post("connections")[1]
                self.assertEqual((reply["window"], reply["notice"]), (False, notice))
                self.assertEqual(reply["services"][0]["state"], "saved")

    def test_unexpected_helper_output_is_never_passed_on(self):
        for code, out, err in ((1, b"", b"private text"), (0, b"private text", b""), (0, b"[]", b""),
                               (0, b'{"code":"private text"}', b""),
                               (0, b'{"code":"saved","where":"private text","copies":[],"movable":false}', b"")):
            with patch("connections.subprocess.run", return_value=subprocess.CompletedProcess([], code, out, err)):
                status, reply = self.post("connections")
            self.assertEqual((status, reply["services"][0]["state"]), (200, "attention"))
            self.assertNotIn("private text", json.dumps(reply))
            self.assertFalse(self.service.balance_ready)

    def test_balance_stays_off_without_a_key(self):
        self.service.balance_ready = False
        with patch.object(self.service.balance, "read") as read:
            for action in ("kalshiBalance", "kalshiVerify"):
                self.assertEqual(self.post(action, {"optIn": True, "readOnlyConfirmed": True})[0], 403)
            read.assert_not_called()
        client = HTTPConnection("127.0.0.1", self.service.server_port, timeout=5)
        client.request("GET", "/")
        self.assertIn(b'data-kalshi-key="off"', client.getresponse().read())
        client.close()

    @unittest.skipUnless(LINUX, "Linux desktop only")
    def test_desktop_opens_without_a_key(self):
        import linux_desktop as desktop
        opened, servers, result = threading.Event(), [], []

        def new(*args, **kwargs):
            servers.append(oracle.OracleServer(*args, **kwargs))
            return servers[-1]
        address, real = b"\0oracle-test-" + uuid.uuid4().bytes, desktop.Activation
        args = SimpleNamespace(home=self.home / "second", port=0, no_browser=False)
        with patch.object(desktop.os, "umask"), patch("resource.setrlimit"), \
                patch.object(desktop, "Activation", lambda _: real(address)), \
                patch.object(desktop.os, "geteuid", return_value=os.geteuid() or 1), \
                patch.object(desktop, "preflight", return_value=ks.ERRORS["none"]), \
                patch.object(desktop, "open_dashboard", side_effect=lambda url: opened.set() or True), \
                contextlib.redirect_stdout(io.StringIO()):
            thread = threading.Thread(target=lambda: result.append(desktop.run(args, new)), daemon=True)
            thread.start()
            self.assertTrue(opened.wait(5))
            self.assertFalse(servers[0].balance_ready)
            servers[0].shutdown()
            thread.join(5)
        self.assertEqual(result, [0])

    @unittest.skipUnless(LINUX and os.geteuid() != 0 and ed25519, "normal Linux user with cryptography")
    def test_marker_key_never_leaves_its_place(self):
        ident, pem = new_key()
        started = []
        real_run = subprocess.run

        def run(args, **options):
            started.append((args, options["env"]))
            return real_run(args, **options)
        with patch("connections.subprocess.run", run), patch("sys.stderr", io.StringIO()) as log:
            self.assertEqual(self.post("connections")[1]["services"][0]["state"], "attention")
            with patch.object(ks, "PasswordStore", FakeStore), patch.object(FakeStore, "missing", True):
                ks.save(ident, pem, "folder")
            reply = self.post("connections")[1]["services"][0]
            self.assertEqual((reply["state"], reply["where"]), ("saved", "folder"))
            self.assertTrue(self.service.balance_ready)
            self.post("connectionChoose", {"service": "kalshi", "use": "folder"})
            for action in ("record", "backup", "status", "events"):
                self.post(action, {"kind": "note", "data": {"text": "Synthetic"}} if action == "record" else {})
            files = [p.read_bytes() for p in (self.home / "ledger").rglob("*") if p.is_file()]
            self.assertTrue(files)
            self.assertEqual(self.post("connectionRemove", self.ACTIONS["connectionRemove"])[0], 200)
        self.assertFalse((self.home / ks.FOLDER / ks.KEY_FILE).exists())
        self.assertFalse(self.service.balance_ready)
        seen = b"\n".join([*self.sent, *files, repr(started).encode(), log.getvalue().encode()])
        for secret in (ident, *pem.splitlines()[1:-1]):
            self.assertNotIn(secret, seen)


if __name__ == "__main__":
    unittest.main()
