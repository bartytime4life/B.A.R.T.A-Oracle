"""Reading a published version from GitHub, and the presses that start a change. GitHub is a stand-in here."""
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch
from urllib import request

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "packaging")]
import build  # noqa: E402
import stock_prices as market  # noqa: E402
import updates  # noqa: E402
import versions as store  # noqa: E402
from updates import API, FILES, Missing, Updates, download, newest  # noqa: E402
from versions import Problem, Versions  # noqa: E402

COMMIT = "c" * 40
GOOD = {"oracle.py": (b"print(1)\n", False), "desktop_app.py": (b"x = 1\n", False), "Start.sh": (b"#!/bin/sh\n", True)}


class GitHub:
    """Answers like GitHub for one published version."""
    def __init__(self, files=None, version=2, notes="- One fix"):
        self.files, self.name, self.asked = files or GOOD, f"v1.{version}", []
        with tempfile.TemporaryDirectory() as folder:
            build.archive(self.files, Path(folder) / "a")
            self.data = (Path(folder) / "a").read_bytes()
        rows = [{"path": n, "sha": updates._blob(d), "mode": "100755" if r else "100644", "type": "blob"} for n, (d, r) in self.files.items()]
        self.tag = {"object": {"sha": COMMIT, "type": "commit"}}
        self.place = {"status": "ahead", "behind_by": 0, "merge_base_commit": {"sha": COMMIT}}
        self.tree = {"truncated": False, "tree": [*rows, {"path": "tests", "type": "tree", "sha": "0", "mode": "040000"},
                                                  {"path": "tests/a.py", "type": "blob", "sha": "0" * 40, "mode": "100644"}]}
        file = f"oracle-1.{version}.tar.gz"
        self.release = {"tag_name": self.name, "draft": False, "prerelease": False, "body": notes, "assets": [
            {"name": f"barta-oracle_1.{version}_all.deb"},
            {"name": file, "size": len(self.data), "digest": "sha256:" + store.digest(self.data), "browser_download_url": f"{FILES}{self.name}/{file}"}]}

    def __call__(self, url, most, seen=lambda size: None):
        self.asked.append(url)
        path = url.removeprefix(API)
        found = {"releases/latest": self.release, f"git/ref/tags/{self.name}": self.tag, f"compare/{COMMIT}...main?per_page=1&page=2": self.place,
                 f"git/trees/{COMMIT}?recursive=1": self.tree}.get(path)
        if found is None and url != self.release["assets"][1]["browser_download_url"]:
            raise Missing
        seen(len(self.data) if found is None else 0)
        return self.data if found is None else json.dumps(found).encode()


class DownloadTests(unittest.TestCase):
    def refused(self, hub, words):
        with self.assertRaisesRegex(Problem, words):
            download(newest(hub), hub)

    def test_a_published_version(self):
        hub = GitHub()
        found = newest(hub)
        self.assertEqual((found["version"], found["notes"]), (2, "- One fix"))
        self.assertEqual(download(found, hub), (GOOD, COMMIT))
        self.assertIsNone(newest(MagicMock(side_effect=Missing)))

    def test_a_release_that_looks_wrong(self):
        for change in ({"tag_name": "v2.1"}, {"tag_name": "v1.2/../x"}, {"draft": True}, {"prerelease": True}, {"assets": []}, {"tag_name": None}):
            hub = GitHub()
            hub.release.update(change)
            with self.subTest(change), self.assertRaises(Problem):
                newest(hub)
        for change in ({"digest": None}, {"digest": "sha256:1"}, {"size": 0}, {"size": 2 ** 40}, {"browser_download_url": "https://example.com/oracle-1.2.tar.gz"}):
            hub = GitHub()
            hub.release["assets"][1].update(change)
            with self.subTest(change), self.assertRaises(Problem):
                newest(hub)
        for answer in (b"", b"[]", b"{}", b"<html>", b"[" * 100_000):
            with self.subTest(answer[:9]), self.assertRaises(Problem):
                newest(lambda *_, a=answer: a)

    def test_notes_are_plain_text(self):
        notes = newest(GitHub(notes="a\u202eb\x1b[1m <b>c</b>\r\nd" + "e" * 9000))["notes"]
        self.assertNotRegex(notes, "[\u202e\x1b\r]")
        self.assertLessEqual(len(notes), 4000)

    def test_a_damaged_download(self):
        hub = GitHub()
        found, hub.data = newest(hub), hub.data[:-1]
        with self.assertRaisesRegex(Problem, "damaged"):
            download(found, hub)

    def test_a_download_with_the_right_checksum_but_other_files(self):
        """Someone who can replace the file on the release page can also replace its checksum."""
        for files in ({**GOOD, "oracle.py": (b"evil", False)}, {**GOOD, "extra.py": (b"", False)}, {**GOOD, "Start.sh": (b"#!/bin/sh\n", False)},
                      {n: f for n, f in GOOD.items() if n != "Start.sh"}):
            hub = GitHub(files)
            hub.tree = GitHub().tree
            with self.subTest(list(files)):
                self.refused(hub, "not the version that is on GitHub")

    def test_a_version_outside_main(self):
        for change in ({"status": "diverged"}, {"behind_by": 1}, {"merge_base_commit": {"sha": "d" * 40}}):
            hub = GitHub()
            hub.place.update(change)
            with self.subTest(change):
                self.refused(hub, "not part of Oracle's main branch")
        hub = GitHub()
        hub.tag["object"]["type"] = "tag"
        self.refused(hub, "did not match")
        hub = GitHub()
        hub.tree["truncated"] = True
        self.refused(hub, "did not match")
        hub = GitHub()
        hub.name = "v1.9"  # The tag is gone
        self.refused(hub, "no longer on GitHub")

    def test_links_and_paths_that_leave_the_folder(self):
        for name, kind in (("../x.py", tarfile.REGTYPE), ("/x.py", tarfile.REGTYPE), ("x.py", tarfile.SYMTYPE), ("x.py", tarfile.LNKTYPE), ("oracle.py", tarfile.REGTYPE)):
            packed = io.BytesIO()
            with tarfile.open(fileobj=packed, mode="w:gz") as tar:
                for n, k in (("oracle.py", tarfile.REGTYPE), ("desktop_app.py", tarfile.REGTYPE), (name, kind)):
                    item = tarfile.TarInfo(n)
                    item.type, item.linkname = k, "/etc/passwd"
                    tar.addfile(item)
            with self.subTest(name), self.assertRaisesRegex(Problem, "unexpected"):
                store.read_package(packed.getvalue())

    def test_only_this_project_is_asked(self):
        for url in ("https://example.com/", "http://api.github.com/repos/" + updates.REPO, "https://api.github.com/repos/other/x"):
            with self.subTest(url), self.assertRaises(Problem):
                updates.fetch(url, 10)
        rule, old = updates._Storage(), request.Request(FILES + "v1.2/a")
        self.assertTrue(rule.redirect_request(old, None, 302, "", {}, "https://release-assets.githubusercontent.com/a"))
        for url in ("http://release-assets.githubusercontent.com/a", "https://githubusercontent.com.example.com/a", "https://github.com/other", "file:///etc/passwd"):
            with self.subTest(url), self.assertRaises(Problem):
                rule.redirect_request(old, None, 302, "", {}, url)
        with self.assertRaises(Problem):  # A renamed or replaced project
            rule.redirect_request(request.Request(API + "releases/latest"), None, 301, "", {}, "https://release-assets.githubusercontent.com/a")

    def test_no_internet_and_an_endless_answer(self):
        with patch.object(request.OpenerDirector, "open", side_effect=OSError), self.assertRaisesRegex(Problem, "could not be reached"):
            updates.fetch(API + "x", 10)
        with patch.object(request.OpenerDirector, "open") as opened:
            opened.return_value.__enter__.return_value.read.return_value = b"x" * 65536
            with self.assertRaises(Problem):
                updates.fetch(API + "x", 100_000)
            with patch.object(updates.time, "monotonic", side_effect=[0, 9999]), self.assertRaisesRegex(Problem, "too long"):
                updates.fetch(API + "x", 2 ** 30)


@unittest.skipUnless(sys.platform == "linux", "The installed app is for Linux")
class PressTests(unittest.TestCase):
    """The page's actions, with a stand-in for the server and for the check of the new version."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.versions, home = Versions(Path(folder.name) / "app"), Path(folder.name) / "records"
        home.mkdir()
        self.versions.add(1, GOOD, "a" * 40)
        self.versions.save(current=1, home=str(home))
        self.book = SimpleNamespace(orders={}, job=SimpleNamespace(on=False, done=lambda day: False), stopped=False, tests=[])
        self.clock = market.stamp(market.date(2027, 1, 5), (12, 0))
        self.desk = SimpleNamespace(live=None, _asking=threading.Lock(), path=home, _read=lambda: self.book, now=lambda: self.clock,
                                    _busy=lambda book, now: bool(book.orders))
        self.server = SimpleNamespace(fleet_home=home, managed=self.desk, market=None, job=SimpleNamespace(gate=threading.Lock()),
                                      leaving=0, shutdown=MagicMock())
        self.hub = GitHub()
        self.app = Updates(self.server, self.versions, self.hub, lambda: self.clock)
        for target, new in ((updates.time, {"sleep": lambda _: None}), (self.app, {"fits": lambda n: {"ai": self.ai}})):
            patcher = patch.multiple(target, **new)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.ai = {"model": "m", "rules": "r", "prices": "p"}

    def do(self, action, **payload):
        self.app.dispatch(action, payload)
        until = time.monotonic() + 20
        while self.app.work and time.monotonic() < until:
            pause()
        return self.app.status()

    def update(self, version=2, end=False):
        return self.do("appUpdate", version=version, endTest=end)

    def test_one_press_updates(self):
        self.assertIsNone(self.app.status()["new"])
        self.assertEqual(self.do("appCheck")["new"]["name"], "1.2")
        self.assertEqual(self.versions.known(), [1])  # Looking installs nothing.
        self.update()
        self.assertEqual((self.server.leaving, self.versions.state()["wish"], self.versions.state()["current"]), (store.SWITCH, 2, 1))
        self.server.shutdown.assert_called_once_with()
        self.assertTrue(self.desk._asking.locked() and self.server.job.gate.locked())  # No other work starts now.

    def test_later_hides_it_for_a_week(self):
        self.do("appCheck")
        self.assertTrue(self.do("appLater", version=2)["new"]["later"])
        self.clock += updates.WEEK
        self.assertFalse(self.app.status()["new"]["later"])

    def test_only_the_newest_and_never_an_older_version(self):
        with self.assertRaises(Problem):
            self.update()  # Not looked yet
        self.do("appCheck")
        for version in (1, 3, True, "2"):
            with self.subTest(version), self.assertRaises(Problem):
                self.update(version)
        self.versions.save(current=2)
        self.assertIsNone(self.app.status()["new"])
        with self.assertRaises(Problem):
            self.update()

    def test_it_never_interrupts_work(self):
        self.do("appCheck")
        monday = market.stamp(market.date(2027, 1, 4), (8, 0))
        cases = {"weekly work is running": lambda: setattr(self.desk, "live", {"step": "ai"}), "AI is answering": self.desk._asking.acquire,
                 "order is waiting": lambda: self.book.orders.update({1: 1}),
                 "due today": lambda: (setattr(self.book.job, "on", True), setattr(self, "clock", monday))}
        for words, begin in cases.items():
            begin()
            with self.subTest(words):
                self.assertIn(words, self.app.status()["wait"])
                with self.assertRaisesRegex(Problem, words):
                    self.update()
            self.desk.live, self.book.orders = None, {}
            if self.desk._asking.locked():
                self.desk._asking.release()
        self.book.job.done = lambda day: True
        self.assertEqual(self.app.status()["wait"], "")
        self.book.job.done = lambda day: False
        self.clock = market.stamp(market.date(2027, 1, 4), (16, 0))
        self.assertEqual(self.app.status()["wait"], "")

    def test_work_that_starts_during_the_download_wins(self):
        self.do("appCheck")
        self.app.fits = lambda n: self.server.job.gate.acquire() and {}
        self.assertIn("other work", self.update()["problem"])
        self.assertEqual((self.server.leaving, self.versions.state()["wish"]), (0, None))
        self.assertFalse(self.desk._asking.locked())

    def test_a_locked_test_needs_a_second_answer(self):
        self.server.market = self.desk
        self.server.managed = SimpleNamespace(**{**vars(self.desk), "_asking": threading.Lock()})
        self.book.tests = [{"by": {**self.ai, "digest": "d"}}]
        self.do("appCheck")
        self.ai = {**self.ai, "rules": "other"}
        self.assertEqual((self.update()["ends"], self.server.leaving), (2, 0))
        self.update(end=True)
        self.assertEqual(self.server.leaving, store.SWITCH)

    def test_a_locked_test_with_the_same_ai_goes_on(self):
        self.server.market, self.server.managed = self.desk, SimpleNamespace(**{**vars(self.desk), "_asking": threading.Lock()})
        self.book.tests = [{"by": {**self.ai, "digest": "d"}}]
        self.do("appCheck")
        self.assertIsNone(self.update()["ends"])
        self.assertEqual(self.server.leaving, store.SWITCH)

    def test_failures_change_nothing(self):
        self.do("appCheck")
        self.hub.data = b"x" * len(self.hub.data)
        self.assertIn("damaged", self.update()["problem"])
        with patch.object(updates.shutil, "disk_usage", return_value=SimpleNamespace(free=0)):
            self.assertIn("free space", self.update()["problem"])
        self.app.get = MagicMock(side_effect=Problem(updates.AWAY))
        self.assertIn("internet", self.update()["problem"])
        self.clock += 60
        shown = self.do("appCheck")
        self.assertIn("internet", shown["checkProblem"])
        self.assertEqual((shown["new"]["id"], self.versions.known(), self.server.leaving), (2, [1], 0))
        self.assertIsNone(self.versions.state()["wish"])

    def test_two_presses_start_one_change(self):
        self.do("appCheck")
        self.app.work = {"step": "download", "done": 1}
        self.app.dispatch("appUpdate", {"version": 2, "endTest": False})
        self.assertEqual(len(self.hub.asked), 1)

    def test_go_back(self):
        with self.assertRaises(Problem):
            self.do("appBack", version=2, endTest=False)
        self.versions.add(2, GOOD, "b" * 40)
        self.versions.save(current=2, previous=1)
        self.app.fits = MagicMock(side_effect=Problem("Version 1.1 could not read your records."))
        self.do("appLook")
        for _ in range(200):
            if self.app._back:
                break
            pause()
        self.assertIs(self.app.status()["back"]["fits"], False)
        self.app.fits = lambda n: {}
        self.do("appBack", version=1, endTest=False)
        self.assertEqual((self.versions.state()["wish"], self.server.leaving), (1, store.SWITCH))

    def test_uninstall_needs_a_second_answer_to_delete(self):
        for payload in ({"records": "delete", "confirm": ""}, {"records": "keep", "confirm": "delete"}, {"records": "", "confirm": ""}):
            with self.subTest(payload), self.assertRaises(Problem):
                self.do("appUninstall", keys=False, **payload)
        self.assertEqual(self.server.leaving, 0)
        self.do("appUninstall", keys=True, records="keep", confirm="")
        self.assertEqual((self.server.leaving, self.versions.state()["leave"]), (store.UNINSTALL, {"records": "keep", "keys": True}))

    def test_the_daily_look(self):
        self.app._stop = MagicMock()
        looks = lambda n: setattr(self.app._stop.wait, "side_effect", [False] * n + [True]) or self.app._loop()
        looks(3)
        self.assertEqual(len(self.hub.asked), 1)
        self.clock += updates.DAY
        looks(3)
        self.assertEqual(len(self.hub.asked), 2)
        self.app.get = MagicMock(side_effect=Problem(updates.AWAY))
        self.clock += updates.DAY
        looks(3)
        self.assertEqual(self.app.get.call_count, 1)  # After a failure it waits an hour.
        self.clock += updates.HOUR
        looks(3)
        self.assertEqual(self.app.get.call_count, 2)


def pause():
    threading.Event().wait(.01)


if __name__ == "__main__":
    unittest.main()
