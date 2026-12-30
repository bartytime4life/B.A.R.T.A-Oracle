"""Desktop lifecycle tests with synthetic credentials, isolated sockets and a temporary ledger."""
from pathlib import Path
import os
import queue
import select
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import uuid

import install_desktop as installer
import linux_desktop as desktop
import check_public


class GuardTests(unittest.TestCase):
    def test_reject_private_paths_and_unlabelled_data(self):
        for path in ("kalshi.key-id.txt", "key-id.txt", "x/example.key~", "app.desktop",
                     ".oracle-local/info", ".barta-oracle-kalshi/other"):
            with self.assertRaises(ValueError):
                check_public.scan(path, b"synthetic")
        with self.assertRaises(ValueError):
            check_public.scan("unlabelled.txt", b"Q" * 64 + b"\r\n")
        check_public.scan("checksum.txt", b"1" * 64)


@unittest.skipUnless(sys.platform == "linux", "Linux only")
class DesktopTests(unittest.TestCase):
    def test_desktop_entry_uses_sh_and_preserves_existing_files(self):
        with tempfile.TemporaryDirectory(prefix="oracle spaces ") as temp, \
                patch("install_desktop.subprocess.run") as run:
            folder = Path(temp)
            home = folder / "private ledger"
            run.return_value.returncode = 0
            self.assertTrue(installer.install(folder, home))
            target = folder / installer.FILENAME
            text = target.read_text()
            self.assertIn('Exec=/bin/sh "', text)
            self.assertIn('Start-Kalshi.sh" --home "' + str(home) + '"', text)
            self.assertNotIn("kalshi.key", text)
            self.assertNotIn("http", text)
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o700)
            self.assertTrue(installer.install(folder, home))
            target.write_text("unrelated")
            with self.assertRaises(ValueError):
                installer.install(folder, home)
            self.assertEqual(target.read_text(), "unrelated")

    def test_start_at_login_is_quiet_and_can_be_undone(self):
        with tempfile.TemporaryDirectory() as t, patch.dict(os.environ, {"XDG_CONFIG_HOME": t}), \
                patch("install_desktop.subprocess.run"):
            installer.at_login(Path(t))
            made = Path(t) / "autostart" / installer.FILENAME
            self.assertRegex(made.read_text(), r"(?m)^Exec=.* --no-browser$")
            installer.at_login(Path(t))  # Twice is harmless.
            installer.at_login(Path(t), False)
            self.assertFalse(made.exists())
            made.write_text("[Desktop Entry]\n")
            for on in (True, False):
                with self.assertRaises(ValueError):
                    installer.at_login(Path(t), on)
            self.assertTrue(made.exists())

    def test_unsupported_path_and_escaped_arguments(self):
        with self.assertRaises(ValueError):
            installer.quote("line\nbreak")
        self.assertIn("%%", installer.quote("100%"))
        self.assertIn("\\\\$", installer.quote("$HOME"))

    @unittest.skipUnless(shutil.which("desktop-file-validate"), "optional validation utility")
    def test_validate_desktop_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / installer.FILENAME
            target.write_text(installer.entry(Path(tmp) / "paper ledger"))
            subprocess.run(["desktop-file-validate", str(target)], check=True)

    def test_preflight_reports_only_known_messages(self):
        with patch("linux_desktop.subprocess.run") as runner:
            for message in [desktop.ERRORS["id"], "unexpected private error"]:
                runner.return_value = subprocess.CompletedProcess([], 1, b"", message.encode())
                self.assertEqual(desktop.preflight(), message if message in desktop.ERRORS.values()
                                 else desktop.ERRORS["failed"])
                self.assertEqual(runner.call_args.args[0][1:3], ["-I", "-B"])
                self.assertNotIn("--verify", runner.call_args.args[0])
            runner.return_value = subprocess.CompletedProcess([], 0, b"", b"")
            self.assertEqual(desktop.preflight(), "")

    @unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "normal desktop user")
    def test_controls_cannot_start_or_read(self):
        import oracle
        with tempfile.TemporaryDirectory() as tmp, patch.object(desktop, "_address",
                return_value=b"\0oracle-control-" + uuid.uuid4().bytes), \
                patch.object(desktop, "run") as run, patch.object(desktop, "preflight") as check, \
                patch("builtins.print") as message:
            for command in ("--status", "--stop"):
                with patch.object(sys, "argv", ["oracle.py", "--kalshi-balance", "--home", tmp, command]):
                    self.assertEqual(oracle.main(), 0)
                    message.assert_called_with("Oracle desktop is not running.")
            run.assert_not_called()
            check.assert_not_called()
            self.assertFalse(list(Path(tmp).iterdir()))

    def test_other_ledger_does_not_reopen_previous_session(self):
        address = b"\0oracle-test-" + uuid.uuid4().bytes
        first, second = desktop.Activation(address), desktop.Activation(address)
        with first.listener, second.listener, patch("linux_desktop.open_dashboard") as launch:
            self.assertTrue(first.claim("alpha"))
            result = queue.Queue()
            def claim():
                try:
                    second.claim("beta")
                except OSError:
                    result.put("rejected")
            worker = threading.Thread(target=claim, daemon=True)
            worker.start()
            self.assertTrue(select.select([first.listener], [], [], 3)[0])
            first.poll("synthetic")
            worker.join(3)
            self.assertEqual(result.get_nowait(), "rejected")
            launch.assert_not_called()

    def test_reopen_then_restart(self):
        address = b"\0oracle-test-" + uuid.uuid4().bytes
        first = desktop.Activation(address)
        with first.listener, patch("linux_desktop.open_dashboard", return_value=True) as launch:
            self.assertTrue(first.claim())
            other = desktop.Activation(address)
            with other.listener:
                result = queue.Queue()
                t = threading.Thread(target=lambda: result.put(other.claim()), daemon=True)
                t.start()
                self.assertTrue(select.select([first.listener], [], [], 3)[0])
                first.poll("synthetic")
                t.join(3)
                self.assertFalse(result.get_nowait())
                launch.assert_called_once_with("synthetic")
        restart = desktop.Activation(address)
        with restart.listener:
            self.assertTrue(restart.claim())

    @unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "normal desktop user")
    def test_full_local_cycle_uses_one_server_and_one_ledger(self):
        # Limit core dumps and umask only in the child. No browser or live reader.
        code = ("import sys; sys.path.insert(0, 'tests'); "
                "from test_linux_desktop import exercise_cycle, Path; exercise_cycle(Path(sys.argv[1]))")
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run([sys.executable, "-E", "-s", "-B", "-c", code, tmp],
                                  cwd=desktop.ROOT, capture_output=True, timeout=25)
            self.assertEqual(proc.returncode, 0)
            self.assertNotIn(b"http", proc.stdout + proc.stderr)
            self.assertEqual(len(list(Path(tmp).glob("*.sqlite3"))), 1)


def exercise_cycle(home):
    import oracle
    from types import SimpleNamespace
    from http.client import HTTPConnection

    actual_activation = desktop.Activation
    address = b'\0oracle-test-' + uuid.uuid4().bytes
    args = SimpleNamespace(home=home, port=0, no_browser=False)
    servers = []
    opened = threading.Event()
    def new(*args, **kwargs):
        server = oracle.OracleServer(*args, **kwargs)
        servers.append(server)
        return server

    with patch.object(desktop, 'Activation', side_effect=lambda _:actual_activation(address)), \
         patch.object(desktop, 'preflight', return_value='') as check, \
         patch.object(desktop, 'open_dashboard', side_effect=lambda url:opened.set() or True) as launch:
        for count in (1, 2, 3):
            opened.clear()
            result = []
            thread = threading.Thread(target=lambda:result.append(desktop.run(args, new)), daemon=True)
            thread.start()
            assert opened.wait(5)
            assert desktop.run(args, new) == 0
            assert len(servers) == check.call_count == count
            assert launch.call_count == 2 * count
            server = servers[-1]
            assert server.server_address[0] == '127.0.0.1'
            if count == 2:
                with patch.object(desktop, "_address", return_value=address):
                    assert desktop.control(home, "status") == 0
                    assert desktop.control(home/"other", "stop") == 1
                    assert thread.is_alive()
                    assert desktop.control(home, "stop") == 0
                    thread.join(4)
                    assert result == [0]
                    assert desktop.control(home, "status") == 0
                    assert desktop.control(home, "stop") == 0
                    assert launch.call_count == 2 * count
                    assert check.call_count == count
                continue
            client = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            client.request('POST','/api', b'{"action":"shutdownOracle","payload":{"confirm":"shutdown"}}',
                {'Origin':server.origin, 'Content-Type':'application/json','X-Oracle-Session':server.token})
            response = client.getresponse()
            assert response.status == 200
            response.read()
            client.close()
            thread.join(4)
            assert result == [0]
        assert len({s.token for s in servers}) == 3
