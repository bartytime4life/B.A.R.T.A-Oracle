"""Look for a newer version of Oracle on GitHub once a day, and install one when the owner presses Update.

A version counts only if all of this holds:
- It is the newest published version of this repository, with a higher number than the one that runs.
- Its commit is part of the main branch.
- The download is the file GitHub lists for it, and every file inside is exactly the file in that commit.

This does not protect against someone who controls the owner's GitHub account, or GitHub itself.
Asking sends nothing about the owner. GitHub sees this computer's internet address, as any website does.
"""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
from urllib import error, parse, request

import desktop_app
from stock_job import quiet
import stock_prices as market
import versions as store
from versions import SPARE, SWITCH, UNINSTALL, Problem, label, need

REPO = "bartytime4life/B.A.R.T.A-Oracle"
API = f"https://api.github.com/repos/{REPO}/"
FILES = f"https://github.com/{REPO}/releases/download/"
LARGEST = 32 * 2 ** 20  # Bytes of a download
ANSWER = 16 * 2 ** 20   # Bytes of an answer from GitHub
PATIENCE = 900          # Seconds for one download
DAY, HOUR, WEEK = 86400, 3600, 7 * 86400
AWAY = "GitHub could not be reached. Check the internet connection and try again."
STRANGE = "GitHub's answer did not match what Oracle expects. Nothing was installed."
UNLIKE = "The download is not the version that is on GitHub. Nothing was installed."


class Missing(Exception):
    """GitHub has nothing at this address."""


class _Storage(request.HTTPRedirectHandler):
    """GitHub sends downloads on to its own file storage. Nothing else is followed."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = parse.urlsplit(req.full_url), parse.urlsplit(newurl)
        if old.hostname != "github.com" or new.scheme != "https" or not (new.hostname or "").endswith(".githubusercontent.com") or new.port:
            raise Problem(STRANGE)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, most, seen=lambda size: None) -> bytes:
    """Read one address, at most `most` bytes. No name, key or cookie is sent."""
    need(url.startswith((API, FILES)), STRANGE)
    query = request.Request(url, headers={"User-Agent": "Oracle", "Accept": "application/vnd.github+json" if url.startswith(API) else "*/*"})
    until, found = time.monotonic() + PATIENCE, bytearray()
    try:
        with request.build_opener(_Storage()).open(query, timeout=20) as answer:
            while part := answer.read(65536):
                found += part
                need(len(found) <= most, STRANGE)
                need(time.monotonic() < until, "The download took too long. Try again later. Nothing was installed.")
                seen(len(found))
    except error.HTTPError as failed:
        failed.close()
        if failed.code == 404:
            raise Missing from None
        raise Problem("GitHub is not answering right now. Try again later.") from None
    except (OSError, error.URLError, ValueError) as failed:
        if isinstance(failed, Problem):
            raise
        raise Problem(AWAY) from None
    return bytes(found)


def ask(path, get) -> dict:
    try:
        found = json.loads(get(API + path, ANSWER))
        need(type(found) is dict, STRANGE)
        return found
    except Problem:
        raise
    except (ValueError, RecursionError):
        raise Problem(STRANGE) from None


def newest(get=None) -> dict | None:
    """The newest published version: its number, notes and archive. None if nothing was published yet."""
    try:
        found = ask("releases/latest", get or fetch)
    except Missing:
        return None
    try:
        number = re.fullmatch(r"v1\.([1-9][0-9]{0,6})", found["tag_name"])
        need(number and found["draft"] is False and found["prerelease"] is False, STRANGE)
        name = f"oracle-{number[0][1:]}.tar.gz"
        file, = [a for a in found["assets"] if a["name"] == name]
        digest = re.fullmatch("sha256:([0-9a-f]{64})", file["digest"] or "")
        need(digest and type(file["size"]) is int and 0 < file["size"] <= LARGEST
             and file["browser_download_url"] == f"{FILES}{number[0]}/{name}", STRANGE)
        notes = "".join(c if c == "\n" or c.isprintable() else " " for c in str(found["body"] or "").replace("\r\n", "\n")[:4000])
        return {"version": int(number[1]), "notes": notes, "size": file["size"], "sha256": digest[1]}
    except Problem:
        raise
    except (KeyError, TypeError, ValueError):
        raise Problem(STRANGE) from None


def download(release, get=None, seen=lambda size: None) -> tuple:
    """(files, commit) of a published version, after comparing every file with the main branch on GitHub."""
    get, name = get or fetch, f"v{label(release['version'])}"
    try:
        tag = ask(f"git/ref/tags/{name}", get)["object"]
        commit = tag["sha"]
        need(tag["type"] == "commit" and re.fullmatch("[0-9a-f]{40}", commit), STRANGE)
        place = ask(f"compare/{commit}...main?per_page=1&page=2", get)
        need(place["status"] in ("ahead", "identical") and place["behind_by"] == 0 and place["merge_base_commit"]["sha"] == commit,
             "This version is not part of Oracle's main branch. Nothing was installed.")
        tree = ask(f"git/trees/{commit}?recursive=1", get)
        need(tree["truncated"] is False, STRANGE)
        listed = {row["path"]: (row["sha"], row["mode"]) for row in tree["tree"] if row["type"] != "tree" and store.included(row["path"])}
        data = get(f"{FILES}{name}/oracle-{name[1:]}.tar.gz", release["size"], seen)
    except Missing:
        raise Problem("This version is no longer on GitHub. Nothing was installed.") from None
    except (KeyError, TypeError):
        raise Problem(STRANGE) from None
    need(len(data) == release["size"] and store.digest(data) == release["sha256"], "The download is damaged. Nothing was installed.")
    files = store.read_package(data)
    need({n: (_blob(d), "100755" if runnable else "100644") for n, (d, runnable) in files.items()} == listed, UNLIKE)
    return files, commit


def _blob(data) -> str:
    """The name Git gives to this content."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def snapshot(home, target):
    """Copy the records while Oracle runs. SQLite waits for a write to finish."""
    for name in store.records(home):
        if name.endswith((".sqlite3-journal", ".sqlite3-wal", ".sqlite3-shm")):
            continue
        (target / name).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if name.endswith(".sqlite3"):
            with closing(sqlite3.connect(f"{(home / name).resolve().as_uri()}?mode=ro", uri=True)) as old, \
                    closing(sqlite3.connect(target / name)) as new:
                old.backup(new)
        else:
            shutil.copyfile(home / name, target / name)


class Updates:
    """What the Settings page of the installed app can do. Every change needs a press on that page."""
    FIELDS = {"appStatus": set(), "appCheck": set(), "appLook": set(), "appLater": {"version"}, "appSeen": set(),
              "appLogin": {"on"}, "appUpdate": {"version", "endTest"}, "appBack": {"version", "endTest"},
              "appUninstall": {"records", "keys", "confirm"}}
    ACTIONS = frozenset(FIELDS)
    WAKE = 60

    def __init__(self, server, versions, get=None, now=time.time):
        self.server, self.versions, self.get, self.now = server, versions, get, lambda: int(now())
        self.home = Path(server.fleet_home).resolve()
        self.file = versions.folder / "updates.json"
        self.work, self.problem, self.ends = None, "", None
        self._gate, self._stop = threading.Lock(), threading.Event()
        self._back = None  # (previous version, its answer about these records)

    # Once a day

    def start(self):
        threading.Thread(target=self._loop, name="oracle-updates", daemon=True).start()

    def close(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.wait(self.WAKE):
            saved, now = self._saved(), self.now()
            due = now - saved.get("checked", 0) >= DAY and now - saved.get("tried", 0) >= HOUR
            if (due or saved.get("tried", 0) > now) and not quiet(now):
                try:
                    self.check()
                except Exception as found:  # The page says so. Oracle goes on.
                    print(f"Looking for a new version failed ({type(found).__name__}).", file=sys.stderr)

    def _saved(self) -> dict:
        try:
            found = json.loads(self.file.read_text(encoding="utf-8"))
            return found if type(found) is dict else {}
        except (OSError, ValueError):
            return {}

    def _save(self, **changes):
        store.write_safely(self.file, {**self._saved(), **changes})

    def check(self):
        now = self.now()
        self._save(tried=now)
        try:
            self._save(found=newest(self.get), checked=now, problem="")
        except Problem as found:
            self._save(problem=str(found))

    # The page

    def dispatch(self, action, payload) -> dict:
        need(set(payload) == self.FIELDS[action], "Invalid request.")
        getattr(self, "_" + action)(**payload)
        return self.status()

    def status(self) -> dict:
        state, saved = self.versions.state(), self._saved()
        found, previous = saved.get("found"), state["previous"]
        newer = found and found["version"] > state["current"]
        return {"installed": True, "version": label(state["current"]), "home": str(self.home),
                "new": {"id": found["version"], "name": label(found["version"]), "notes": found["notes"], "size": found["size"],
                        "later": saved.get("later") == found["version"] and self.now() < saved.get("until", 0)} if newer else None,
                "checked": saved.get("checked"), "checkProblem": saved.get("problem", ""),
                "back": previous and {"id": previous, "name": label(previous), **(
                    self._back[1] if self._back and self._back[0] == previous else {"fits": None, "why": ""})},
                "contents": desktop_app.contents(self.home), "copies": str(self.versions.copies),
                "login": desktop_app.starts_at_login(), "wait": self.waiting(), "work": self.work, "problem": self.problem,
                "ends": self.ends, "last": state["last"] and {**state["last"], "name": label(state["last"].get("version", state["current"]))}}

    def _appStatus(self):
        pass

    def _appCheck(self):
        need(self.now() - self._saved().get("tried", 0) >= 10 or self._saved().get("tried", 0) > self.now(), "Oracle has just looked. Wait a few seconds.")
        self.check()

    def _appLater(self, version):
        self._save(later=version, until=self.now() + WEEK)

    def _appSeen(self):
        with self.versions.alone():
            self.versions.save(last=None)

    def _appLogin(self, on):
        need(type(on) is bool, "Choose on or off.")
        desktop_app.start_at_login(on)

    def _appUpdate(self, version, endTest):
        found = self._saved().get("found")
        need(found and type(version) is int and version == found["version"] > self.versions.state()["current"],
             "This version is no longer the newest one. Check for updates again.")
        self._begin(version, endTest, found)

    def _appBack(self, version, endTest):
        need(type(version) is int and version == self.versions.state()["previous"], "There is no version to go back to.")
        self._begin(version, endTest)

    def _appLook(self):
        """Try the previous version on a copy, so Go back is only offered if it can read today's records."""
        previous = self.versions.state()["previous"]
        if previous is None or self._back and self._back[0] == previous and self._back[2] > self.now() - HOUR or not self._gate.acquire(blocking=False):
            return

        def look():
            try:
                self.fits(previous)
                answer = {"fits": True, "why": ""}
            except Exception as found:
                answer = {"fits": False, "why": str(found) if isinstance(found, Problem) else "It could not be tried."}
            finally:
                self._gate.release()
            self._back = previous, answer, self.now()
        threading.Thread(target=look, name="oracle-look-back", daemon=True).start()

    def _appUninstall(self, records, keys, confirm):
        """Close Oracle and let the starter remove it. Deleting records takes a second, separate answer."""
        need(records in ("keep", "delete") and type(keys) is bool and confirm == ("" if records == "keep" else "delete"),
             "Confirm separately that the records should be deleted.")
        if self.work:
            return
        need(not (wait := self.waiting()), wait)
        desktop_app.removable(self.versions, self.home, records == "delete")
        need(self._gate.acquire(blocking=False), "Oracle is still checking a version. Try again in a minute.")
        self.work, self.problem = {"step": "leave", "done": 0}, ""

        def leave():
            try:
                self._leave(UNINSTALL, leave={"records": records, "keys": keys})
            except Exception as found:
                self.problem = str(found) if isinstance(found, Problem) else "This did not work, and nothing was removed."
            finally:
                self.work = None
                self._gate.release()
        threading.Thread(target=leave, name="oracle-uninstall", daemon=True).start()

    # Never in the middle of something

    def waiting(self, asking=True) -> str:
        """Why Oracle should not close now, or nothing."""
        for desk in (self.server.managed, self.server.market):
            if desk is None:
                continue
            if desk.live is not None:
                return "The weekly work is running. Wait until it is done."
            if asking and desk._asking.locked():
                return "The AI is answering. Wait until it is done."
            if not desk.path.exists():
                continue
            book, now = desk._read(), desk.now()
            if desk._busy(book, now):
                return "An order is waiting for you. Decide on it first, or wait until it expires."
            day = market.new_york_day(now)
            if (book.job.on and not book.stopped and market.weekly(day) == day and not book.job.done(day)
                    and now < market.stamp(day, market.closing(day))):
                return "The weekly work is due today. Wait until it is done."
        return ""

    def _begin(self, version, end_test, release=None):
        need(type(end_test) is bool, "Invalid request.")
        if self.work:  # A second press changes nothing.
            return
        need(not (wait := self.waiting()), wait)
        need(self._gate.acquire(blocking=False), "Oracle is still checking a version. Try again in a minute.")
        self.work, self.problem, self.ends = {"step": "download" if release else "check", "done": 0}, "", None
        threading.Thread(target=self._run, args=(version, end_test, release), name="oracle-change", daemon=True).start()

    def _run(self, version, end_test, release):
        try:
            self._change(version, end_test, release)
        except Exception as found:
            self.problem = str(found) if isinstance(found, Problem) else "This did not work, and nothing was changed. Try again later."
        finally:
            self.work = None
            self._gate.release()

    def _change(self, version, end_test, release):
        if release:
            need(shutil.disk_usage(self.versions.folder).free > 4 * release["size"] + SPARE, "There is not enough free space on this computer. Nothing was changed.")
            files, commit = download(release, self.get, lambda size: self.work.update(done=100 * size // release["size"]))
            self.work = {"step": "check", "done": 0}
            with self.versions.alone():
                self.versions.add(version, files, commit)
        found = self.fits(version)
        if not end_test and self.ends_test(found):
            self.ends = version
            return
        self.work = {"step": "wait", "done": 0}
        while quiet(self.now()) and (self.home / "forward55").is_dir():  # Leave the weather study its minutes.
            need(not self._stop.wait(5), "Oracle was closed. Nothing was changed.")
        self._leave(SWITCH, wish=version)

    def fits(self, number) -> dict:
        """Let a version open a copy of today's records. Nothing else changes."""
        self.versions.check(number)
        size = sum((self.home / n).stat().st_size for n in store.records(self.home))
        need(shutil.disk_usage(self.versions.folder).free > 3 * size + SPARE, "There is not enough free space on this computer. Nothing was changed.")
        with tempfile.TemporaryDirectory(dir=self.versions.folder, prefix=".look-") as folder:
            copy = Path(folder) / "copy"
            snapshot(self.home, copy)
            return self.versions.try_on(number, copy, store.inspect(copy))

    def ends_test(self, found) -> bool:
        """Whether a locked test of the AI fits only the version that runs now."""
        desk = self.server.market
        tests = desk._read().tests if desk is not None and desk.path.exists() else []
        return bool(tests) and any(tests[-1]["by"][k] != (found.get("ai") or {}).get(k) for k in ("model", "rules", "prices"))

    def _leave(self, code, **wish):
        """Close Oracle, so its starter can go on. Nothing new may begin from here on."""
        held = [desk._asking for desk in (self.server.managed, self.server.market) if desk is not None]
        if self.server.job is not None:
            held.append(self.server.job.gate)
        taken = []
        try:
            for lock in held:
                need(lock.acquire(blocking=False), "Oracle has just started other work. Try again when it is done.")
                taken.append(lock)
            need(not (wait := self.waiting(asking=False)), wait)
            self.work = {"step": "switch" if code == SWITCH else "leave", "done": 0}
            with self.versions.alone():
                self.versions.save(**wish)
            time.sleep(2)  # The page asks every second, so it can still say what happens next.
            self.server.leaving = code
            self.server.shutdown()
        except BaseException:
            for lock in taken:
                lock.release()
            raise
