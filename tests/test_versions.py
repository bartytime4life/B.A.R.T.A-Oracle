"""Installing Oracle and changing its version, with made-up records in temporary folders. No outside request."""
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging"))
import build  # noqa: E402
import desktop_app  # noqa: E402
import prepare  # noqa: E402
import versions  # noqa: E402
from versions import Problem, Versions  # noqa: E402

LINUX = sys.platform == "linux"


def tracked() -> dict:
    """The files an installed version has, from the working folder, so a change is tested before it is committed."""
    names = subprocess.check_output(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]).decode().split("\0")
    return {n: ((ROOT / n).read_bytes(), os.access(ROOT / n, os.X_OK)) for n in names
            if n and versions.included(n) and (ROOT / n).is_file()}


def packed(files, **changes) -> io.BytesIO:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, data in files.items():
            item = tarfile.TarInfo(name)
            item.size = len(data)
            for key, value in changes.items():
                setattr(item, key, value)
            tar.addfile(item, io.BytesIO(data))
    out.seek(0)
    return out


class PackageTests(unittest.TestCase):
    GOOD = {"oracle.py": b"1", "desktop_app.py": b"2", "web/index.html": b"3"}

    def read(self, files, **changes):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.tar.gz"
            path.write_bytes(packed(files, **changes).getvalue())
            return versions.read_package(path.read_bytes())

    def test_good_and_bad_downloads(self):
        self.assertEqual({n: d for n, (d, _) in self.read(self.GOOD).items()}, self.GOOD)
        for name in ("../evil.py", "/etc/evil", "a/../../evil", "./oracle2.py", "tests/x.py", "a\nb", "a//b"):
            with self.subTest(name), self.assertRaises(Problem):
                self.read({**self.GOOD, name: b"x"})
        for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.CHRTYPE, tarfile.DIRTYPE):
            with self.subTest(kind), self.assertRaises(Problem):
                self.read(self.GOOD, type=kind, linkname="/etc/passwd")
        with self.assertRaises(Problem):
            self.read({"oracle.py": b"1"})
        with patch.object(versions, "LARGEST", 2), self.assertRaises(Problem):
            self.read(self.GOOD)

    def test_a_damaged_download_is_refused(self):
        whole = packed(self.GOOD).getvalue()
        for data in (b"", b"not a package", whole[:len(whole) // 2], whole[:60] + b"\0\0\0" + whole[63:]):
            with tempfile.TemporaryDirectory() as tmp, self.assertRaises(Problem):
                (Path(tmp) / "x").write_bytes(data)
                versions.read_package((Path(tmp) / "x").read_bytes())

    def test_a_version_needs_every_check(self):
        runs = [{"id": i, "event": "push", "head_branch": "main", "name": name, "conclusion": "success"}
                for i, name in enumerate(sorted(prepare.CHECKS))]
        self.assertTrue(prepare.passed(runs))
        self.assertFalse(prepare.passed(runs[1:]))
        self.assertFalse(prepare.passed([{**runs[0], "event": "pull_request"}, *runs[1:]]))
        for conclusion in (None, "failure", "cancelled", "skipped"):
            self.assertFalse(prepare.passed([*runs, {**runs[0], "id": 9, "conclusion": conclusion}]))
        self.assertTrue(prepare.passed([{**runs[0], "id": -1, "conclusion": "failure"}, *runs]))
        names = {line.removeprefix("name: ") for path in (ROOT / ".github/workflows").glob("*.yml")
                 for line in path.read_text().splitlines() if line.startswith("name: ")}
        self.assertLessEqual(prepare.CHECKS, names)

    @unittest.skipUnless(LINUX and shutil.which("dpkg-deb"), "Needs dpkg-deb")
    def test_the_build_is_the_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            made = build.main(7, "HEAD", Path(tmp) / "out")
            again = Path(tmp) / "again.tar.gz"
            build.archive(versions.read_package(made[0].read_bytes()), again)
            self.assertEqual(made[0].read_bytes(), again.read_bytes())
            listed = subprocess.check_output(["dpkg-deb", "--contents", str(made[1])]).decode()
            self.assertIn("root/root", listed)
            for name in ("./usr/bin/barta-oracle", "./usr/share/applications/com.barta.Oracle.desktop", "app/oracle.py"):
                self.assertIn(name, listed)
            self.assertNotIn("/tests/", listed)
            # No script of the package runs as administrator.
            subprocess.run(["dpkg-deb", "--control", str(made[1]), str(Path(tmp) / "c")], check=True)
            self.assertEqual([p.name for p in (Path(tmp) / "c").iterdir()], ["control"])


@unittest.skipUnless(LINUX, "The installed app is for Linux")
class EntryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        env = patch.dict(os.environ, {"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / "c"), "XDG_DATA_HOME": str(self.home / "d")})
        env.start()
        self.addCleanup(env.stop)

    def test_old_entries_lead_to_their_records(self):
        import install_desktop
        place = self.home / 'My "B.A.R.T.A" 100% $x'
        records = place / ".oracle-local"
        records.mkdir(parents=True)
        (records / "oracle.sqlite3").touch()
        with patch.object(install_desktop, "ROOT", place / "oracle"), patch("subprocess.run", side_effect=OSError):
            install_desktop.at_login(records)
            (self.home / "Desktop").mkdir()
            with patch.object(install_desktop, "desktop", return_value=self.home / "Desktop"):
                install_desktop.install(self.home / "Desktop", records)
                entries = desktop_app.old_entries()
        self.assertEqual(len(entries), 2)
        self.assertEqual(desktop_app.candidates(Versions(), entries), [records.resolve()])

    @unittest.skipUnless(LINUX, "The installed app is for Linux")
    def test_records_are_found_again_after_a_first_opening_that_stopped_halfway(self):
        records = self.home / "elsewhere"
        records.mkdir()
        (records / "oracle.sqlite3").touch()
        with patch.dict(os.environ, {"ORACLE_HOME": str(records)}):
            self.assertEqual(desktop_app.candidates(Versions(), {}), [records.resolve()])
        entry = self.home / "d/applications/BARTA-Oracle.desktop"
        entry.parent.mkdir(parents=True)
        entry.write_text(f"[Desktop Entry]\n{desktop_app.MARKER}\nExec=/x/oracle.py --home {records}\n")
        bundle = self.home / "bundle"
        (bundle / "app").mkdir(parents=True)
        (bundle / "app/oracle.py").touch()
        (bundle / "version.json").write_text('{"version": 1, "commit": ""}')
        with patch.object(desktop_app, "ROOT", bundle / "app"), patch.object(desktop_app, "running", return_value=False), \
                patch.object(desktop_app, "inspect"), patch.object(desktop_app, "window", return_value=""), \
                patch.object(desktop_app.sys, "platform", "linux"), patch.object(os, "geteuid", return_value=1, create=True):
            with patch.object(Versions, "save", side_effect=OSError), self.assertRaises(OSError):
                desktop_app.first()
            self.assertFalse(entry.exists())
            self.assertEqual(desktop_app.first(), {"start": 1})
            self.assertEqual(Versions().state()["home"], str(records.resolve()))
            # The package can put lost program files back, but not older ones.
            shutil.rmtree(Versions().slot(1))
            self.assertEqual(desktop_app.repair(), {"start": 1})
            self.assertTrue((Versions().slot(1) / "oracle.py").exists())
            Versions().save(current=2)
            with self.assertRaisesRegex(Problem, "newest package"):
                desktop_app.repair()

    def leave(self, **leave):
        """Uninstall with a stand-in for Ubuntu's own programs. Returns what the last window said."""
        self.calls = []

        def run(command, **_):
            self.calls.append(command[0].rsplit("/")[-1])
            stuck = command[-1] == self.stuck
            if command[0].endswith("gio") and not stuck:
                shutil.rmtree(command[-1])
            return Mock(returncode=int(stuck) or self.codes.get(self.calls[-1], 0), stdout=b"install ok installed")
        Versions().save(leave=leave or None)
        with patch.object(desktop_app.subprocess, "run", run), patch.object(desktop_app, "window") as window, \
                patch.object(desktop_app, "holding"), patch.object(desktop_app, "timer_uses", lambda *a: a in self.uses), \
                patch.object(desktop_app, "drop_keys", return_value=["Kalshi"]) as self.keys:
            desktop_app.uninstall()
        return window.call_args[0][-1]

    def installed(self):
        self.codes, self.uses, self.stuck, self.records = {}, [], None, self.home / "records"
        self.records.mkdir(exist_ok=True)
        (self.records / "oracle.sqlite3").write_text("x")
        Versions().add(1, {"oracle.py": (b"", False)}, "")
        Versions().save(current=1, home=str(self.records))
        desktop_app.start_at_login(True)

    @unittest.skipUnless(LINUX, "The installed app is for Linux")
    def test_uninstall_keeps_the_records_and_the_keys(self):
        self.installed()
        said = self.leave(records="keep", keys=False)
        self.assertIn(str(self.records), said)
        self.assertTrue((self.records / "oracle.sqlite3").exists())
        self.assertFalse(desktop_app.login_entry().exists() or Versions().slots.exists() or Versions().state())
        self.keys.assert_not_called()
        self.assertNotIn("gio", self.calls)
        self.assertEqual(desktop_app.candidates(Versions(), {}), [self.records.resolve()])  # Found again later

    @unittest.skipUnless(LINUX, "The installed app is for Linux")
    def test_uninstall_everything(self):
        self.installed()
        said = self.leave(records="delete", keys=True)
        self.assertIn("Trash", said)
        self.assertIn("could not be removed: Kalshi", said)
        self.assertFalse(self.records.exists() or Versions().folder.exists())
        self.keys.assert_called_once_with()

    @unittest.skipUnless(LINUX, "The installed app is for Linux")
    def test_uninstall_says_where_each_folder_is(self):
        self.installed()
        self.stuck = str(Versions().folder)
        said = self.leave(records="delete", keys=False)
        self.assertIn("Your records are in the Trash", said)
        self.assertIn(f"still in\n{Versions().folder}", said)
        self.assertNotIn(str(self.records), said)

    @unittest.skipUnless(LINUX, "The installed app is for Linux")
    def test_a_weather_watch_in_a_terminal_keeps_the_records(self):
        import field55
        self.installed()
        watch = self.records / "forward55/watch"
        watch.mkdir(parents=True, mode=0o700)
        (self.records / "forward55").chmod(0o700)
        with field55.guard(watch), self.assertRaisesRegex(Problem, "weather study"):
            self.leave(records="delete", keys=False)
        self.assertTrue((self.records / "oracle.sqlite3").exists())

    def test_every_copy_of_a_key_is_removed(self):
        import connections
        places, refuse, chosen = ["store", "folder"], set(), []

        def dispatch(action, payload):
            if action == "connectionChoose":
                chosen.append(payload["use"])
            elif action == "connectionRemove":
                if payload["service"] in refuse:
                    raise connections.Refused("no")
                places.remove(chosen.pop() if chosen else places[0])
            states = [("kalshi", "Kalshi", places), ("alpaca", "Alpaca", ["store"] if refuse else [])]
            return {"services": [{"service": s, "name": n, "state": "attention" if p else "none", "where": None, "copies": list(p) if s == "kalshi" else []}
                                 for s, n, p in states]}
        with patch.object(connections, "Connections") as desk:
            desk.return_value.dispatch.side_effect = dispatch
            self.assertEqual(desktop_app.drop_keys(), [])
            self.assertEqual(places, [])
            refuse.add("alpaca")
            self.assertEqual(desktop_app.drop_keys(), ["Alpaca"])

    @unittest.skipUnless(LINUX, "The installed app is for Linux")
    def test_uninstall_stops_before_it_removes_anything(self):
        self.installed()
        whole = lambda: self.records.exists() and Versions().check(1) and desktop_app.login_entry().exists()
        for codes, uses, words in (({"pkexec": 126}, [], "password"), ({"pkexec": 100}, [], "could not remove"),
                                   ({}, [(Versions().slot(1),)], "weather study"), ({}, [(self.records, "--home")], "weather study")):
            self.codes, self.uses = codes, uses
            with self.subTest(words), self.assertRaisesRegex(Problem, words):
                self.leave(records="delete", keys=True)
            self.assertTrue(whole())
            self.keys.assert_not_called()
        weather = Versions().folder / "weather/1"
        weather.mkdir(parents=True)
        self.codes, self.uses = {}, [(weather,)]
        with self.assertRaisesRegex(Problem, "weather study"):
            self.leave(records="keep", keys=False)
        self.uses = []
        with self.assertRaisesRegex(Problem, "Settings page"):
            self.leave()  # Nobody pressed Uninstall.
        (self.records / ".git").mkdir()
        with self.assertRaisesRegex(Problem, "other files"):
            self.leave(records="delete", keys=False)
        self.assertTrue(whole())

    def test_other_programs_entries_are_left_alone(self):
        folder = self.home / "d/applications"
        folder.mkdir(parents=True)
        (folder / "oracle-database.desktop").write_text("[Desktop Entry]\nExec=/usr/bin/sqlplus\n")
        (folder / "editor.desktop").write_text("[Desktop Entry]\nExec=edit oracle.py\n")
        self.assertEqual(desktop_app.old_entries(), {})

    def test_login_switch(self):
        desktop_app.start_at_login(True)
        self.assertIn("TryExec=/usr/bin/barta-oracle", desktop_app.login_entry().read_text())
        desktop_app.start_at_login(False)
        self.assertFalse(desktop_app.login_entry().exists())
        desktop_app.login_entry().write_text("[Desktop Entry]\nExec=other\n")
        desktop_app.start_at_login(False)
        self.assertTrue(desktop_app.login_entry().exists())


@unittest.skipUnless(LINUX, "The installed app is for Linux")
class SwitchTests(unittest.TestCase):
    """The real program files and real record files, moved between versions."""
    @classmethod
    def setUpClass(cls):
        cls.files = tracked()
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.start = Path(folder.name) / "start"
        from oracle import OracleServer
        with OracleServer(cls.start / "records") as server:
            server.managed.dispatch("managedStatus", {})
        (cls.start / "records/expansion.json").write_text("{}")
        Versions(cls.start / "app").add(1, cls.files, "a" * 40)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        shutil.copytree(self.start, Path(folder.name) / "x")
        self.versions, self.home = Versions(Path(folder.name) / "x/app"), Path(folder.name) / "x/records"
        self.versions.save(current=1, home=str(self.home))

    def second(self, number=2, **changes):
        self.versions.add(number, {**self.files, **{n: (d, False) for n, d in changes.items()}}, "b" * 40)
        self.versions.save(wish=number)

    def test_switch_and_back(self):
        before = versions.inspect(self.home)
        self.second()
        self.assertEqual(self.versions.switch(), 2, self.versions.state())
        state = self.versions.state()
        self.assertEqual((state["current"], state["previous"], state["proven"]), (2, 1, False))
        copy, = self.versions.copies.iterdir()
        self.assertEqual(versions.inspect(copy), before)
        self.assertTrue((copy / "expansion.json").exists())
        self.assertEqual(self.versions.recover(), 1)  # It never came up.
        self.assertEqual(self.versions.state()["last"]["what"], "returned")
        self.assertEqual(versions.inspect(self.home), before)

    def test_a_newer_package_replaces_a_version_that_is_gone(self):
        bundle = self.home.parent / "bundle"
        bundle.mkdir()
        shutil.copytree(self.versions.slot(1), bundle / "app")
        (bundle / "version.json").write_text('{"version": 2, "commit": ""}')
        shutil.rmtree(self.versions.slot(1))
        with patch.object(desktop_app, "ROOT", bundle / "app"), patch.object(desktop_app, "Versions", lambda: self.versions):
            self.assertEqual(desktop_app.repair(), {"start": 2})
        state = self.versions.state()
        self.assertEqual((state["current"], state["previous"], state["home"]), (2, None, str(self.home)))

    def test_nothing_goes_back_once_something_new_is_saved(self):
        self.second()
        self.versions.switch()
        from oracle import OracleServer
        with OracleServer(self.home) as server:
            server.managed.dispatch("managedSetup", {"restart": False, "setup": {
                "dollars": 10_000, "years": 10, "maxLossPct": 30, "reservePct": 10, "goal": "balance", "funds": ["us"]}})
        now = versions.inspect(self.home)
        with self.assertRaisesRegex(Problem, "records are safe"):
            self.versions.recover()
        self.assertEqual((versions.inspect(self.home), self.versions.state()["current"]), (now, 2))

    def test_a_version_that_cannot_open_the_records_never_starts(self):
        for name, broken in (("oracle.py", b"raise SystemExit(3)"), ("desktop_app.py", b"print('{\"heads\": {}}')")):
            with self.subTest(name):
                self.second(**{name: broken})
                self.assertEqual(self.versions.switch(), 1)
                state = self.versions.state()
                self.assertEqual((state["current"], state["wish"], state["last"]["what"]), (1, None, "stayed"))
                shutil.rmtree(self.versions.slot(2))
                (self.versions.slots / "2.json").unlink()

    def test_changed_files_full_disk_and_busy_records(self):
        self.second()
        (self.versions.slot(2) / "extra.py").write_text("x")
        self.assertEqual(self.versions.switch(), 1)
        self.assertIn("have changed", self.versions.state()["last"]["words"])
        (self.versions.slot(2) / "extra.py").unlink()
        with patch.object(shutil, "disk_usage", return_value=shutil._ntuple_diskusage(1, 1, 0)):
            self.versions.save(wish=2)
            self.assertEqual(self.versions.switch(), 1)
            self.assertIn("free space", self.versions.state()["last"]["words"])
            with self.assertRaisesRegex(Problem, "free space"):
                self.versions.add(3, self.files, "c" * 40)
        from storage import exclusive_ledger
        with exclusive_ledger(self.home), patch.object(versions.time, "monotonic", side_effect=[0, 61]):
            self.versions.save(wish=2)
            self.assertEqual(self.versions.switch(), 1)
        self.assertEqual(self.versions.state()["last"]["words"], versions.UNREADY)

    def test_power_loss_at_every_write(self):
        """Stop the switch at each place where it writes. What starts next is always complete."""
        self.second()
        before = versions.inspect(self.home)

        class PowerLoss(BaseException):
            pass
        real, places = os.fsync, 0
        while True:
            left = [places]

            def fsync(fd):
                if not left[0]:
                    raise PowerLoss
                left[0] -= 1
                real(fd)
            self.versions.save(current=1, previous=None, proven=True, wish=2)
            # The check of the new version has its own test. It writes only to a throwaway copy.
            with patch.object(os, "fsync", fsync), patch.object(self.versions, "try_on"):
                try:
                    done = self.versions.switch()
                except PowerLoss:
                    done = None
            state = self.versions.state()
            self.versions.check(state["current"])
            self.assertEqual(versions.inspect(self.home), before)
            if done == 2:
                break
            places += 1
        self.assertGreater(places, 4)

    def test_a_half_written_version_does_not_count(self):
        with patch.object(versions, "write_safely", side_effect=OSError), self.assertRaises(OSError):
            self.versions.add(5, self.files, "d" * 40)
        self.assertNotIn(5, self.versions.known())
        self.versions.add(5, self.files, "d" * 40)
        self.assertIn(5, self.versions.known())

    def test_tidy_keeps_what_is_used(self):
        self.versions.save(current=1)
        for n in (2, 3, 4):
            self.versions.add(n, {"oracle.py": (b"", False), "desktop_app.py": (b"", False)}, "e" * 40)
        self.versions.save(current=4, previous=3)
        with patch.object(versions, "timer_uses", lambda folder: folder.name == "1"):
            self.versions.tidy()
        self.assertEqual(self.versions.known(), [1, 3, 4])

    def test_the_weather_checks_run_from_a_place_that_lasts(self):
        """Every way a version folder can go away: two updates, a return and a repair of damaged files."""
        import field55
        started, slot = [], self.versions.slot(1)

        def run(command, **_):
            if command[0].endswith("systemd-run"):
                started.append(Path(command[command.index("collect") - 1]))
            return Mock(returncode=0, stdout=b"active\n")
        with patch.object(field55, "ROOT", slot), patch.object(desktop_app, "ROOT", slot), \
                patch.object(desktop_app, "Versions", lambda: self.versions), patch.object(field55.subprocess, "run", run), \
                patch.object(field55.sys, "platform", "linux"):
            self.assertEqual(field55.scheduler(self.home, "enable", approved=True), "active")
        place, = started
        self.assertNotIn(self.versions.slots, place.parents)
        small = {"oracle.py": (b"", False), "desktop_app.py": (b"", False)}
        with patch.object(versions, "timer_uses", lambda folder, option="": folder == place.parent):
            for n in (2, 3, 4):
                self.versions.add(n, small, "e" * 40)
                self.versions.save(current=n, previous=n - 1)
                self.versions.tidy()
            self.assertFalse(slot.exists())
            self.versions.add(4, small, "e" * 40)
        with tempfile.TemporaryDirectory() as home:
            os.chmod(home, 0o700)
            done = subprocess.run([sys.executable, "-E", "-s", "-B", str(place), "status", "--home", home], capture_output=True, check=False)
            self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.versions.weather_program(4).name, "4")  # A later press uses the version of that day.
        self.versions.tidy_weather(self.versions.folder / "weather/4")
        self.assertEqual([p.name for p in (self.versions.folder / "weather").iterdir()], ["4"])

    def test_a_damaged_weather_copy_is_replaced_unless_it_is_in_use(self):
        place = self.versions.weather_program(1)
        (place / "field55.py").write_text("damaged")
        with patch.object(versions, "timer_uses", return_value=True):
            self.assertEqual(self.versions.weather_program(1).joinpath("field55.py").read_text(), "damaged")
        with patch.object(versions, "timer_uses", return_value=False):
            self.versions.weather_program(1)
        self.assertEqual((place / "field55.py").read_bytes(), (self.versions.slot(1) / "field55.py").read_bytes())

    def test_the_weather_journal_may_go_on(self):
        heads = {"oracle.sqlite3": "a", versions.WEATHER: "b"}
        with patch.object(versions, "inspect", return_value={"oracle.sqlite3": "a", versions.WEATHER: "c"}):
            self.assertTrue(self.versions.unchanged(self.home, heads))
        with patch.object(versions, "inspect", return_value={"oracle.sqlite3": "c", versions.WEATHER: "b"}):
            self.assertFalse(self.versions.unchanged(self.home, heads))


@unittest.skipUnless(LINUX and hasattr(os, "geteuid") and os.geteuid() != 0 and Path("/usr/bin/python3").exists(), "Needs a normal Linux user")
class StarterTests(unittest.TestCase):
    """The starter as the desktop runs it: first opening, an update, a version that fails, and a second press."""
    @classmethod
    def setUpClass(cls):
        cls.files = tracked()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        bundle = self.tmp / "bundle"
        for name, (data, _) in self.files.items():
            (bundle / "app" / name).parent.mkdir(parents=True, exist_ok=True)
            (bundle / "app" / name).write_bytes(data)
        (bundle / "version.json").write_text(json.dumps({"version": 1, "commit": "a" * 40}))
        self.env = {"HOME": str(self.tmp), "XDG_DATA_HOME": str(self.tmp / "d"), "XDG_CONFIG_HOME": str(self.tmp / "c"),
                    "PATH": os.defpath, "ORACLE_BUNDLE": str(bundle), "BROWSER": "true"}
        self.versions = Versions(self.tmp / "d/barta-oracle")

    def start(self):
        child = subprocess.Popen(["/usr/bin/python3", "-I", "-B", str(ROOT / "packaging/launcher.py"), "--no-browser"],
                                 env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.addCleanup(child.stderr.close)
        self.addCleanup(child.wait)
        self.addCleanup(child.terminate)
        return child

    def tearDown(self):
        if self.versions.state():
            self.control("stop")

    def until(self, check, child):
        for _ in range(600):
            if check():
                return
            if child.poll() is not None:
                self.fail(child.stderr.read().decode())
            time.sleep(.1)
        self.fail("It took too long.")

    def control(self, action):
        home = self.versions.state()["home"]
        return subprocess.run([sys.executable, "-E", "-s", "-B", str(ROOT / "oracle.py"), "--kalshi-balance", "--home", home, f"--{action}"],
                              env=self.env, capture_output=True, timeout=30, check=False).stdout.decode()

    def test_first_opening_then_a_version_that_does_not_come_up(self):
        child = self.start()
        self.until(lambda: self.versions.state() and "is running" in self.control("status"), child)
        self.assertEqual(self.versions.state()["home"], str(self.tmp / ".barta-oracle"))
        self.assertIn("stopped", self.control("stop"))
        self.assertEqual(child.wait(30), 0)
        # This one passes its check on the copy, then fails with the real records.
        bad = self.files["linux_desktop.py"][0].replace(b"def run(args, server_type) -> int:\n", b"def run(args, server_type) -> int:\n    return 1\n")
        self.versions.add(2, {**self.files, "linux_desktop.py": (bad, False)}, "b" * 40)
        self.versions.save(wish=2)
        self.assertEqual(self.versions.switch(), 2, self.versions.state())
        child = self.start()
        self.until(lambda: self.versions.state()["proven"] and "is running" in self.control("status"), child)
        state = self.versions.state()
        self.assertEqual((state["current"], state["last"]["what"]), (1, "returned"))
        self.control("stop")
        self.assertEqual(child.wait(30), 0)
        # And one that does come up.
        self.versions.add(3, self.files, "c" * 40)
        self.versions.save(wish=3)
        self.versions.switch()
        child = self.start()
        self.until(lambda: self.versions.state()["proven"], child)
        self.assertEqual(self.versions.state()["current"], 3)
        self.until(lambda: "is running" in self.control("status"), child)
        self.control("stop")
        self.assertEqual(child.wait(30), 0)


if __name__ == "__main__":
    unittest.main()
