"""A second copy of every record, in one folder the owner chose, and the way back from it.

The real price account already makes its own automatic copies. This module does the same for the other
records and keeps all of them in the same folder. A copy is a SQLite snapshot that was replayed from its first
entry before it got its name. The weather check is never locked out: a snapshot takes a moment, and none
starts near minutes 10 and 40 of the hour. Nothing here writes to a record.

    python3 record_copies.py restore /records                       asks for the folder in a window
    python3 record_copies.py restore /records /folder/with/copies
"""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import threading

from connections import helper_env
from record_files import LEDGERS, inspect
from stock_job import quiet
from stock_second import AWAY, EMPTY, Second

MAIN, PRACTICE, REAL, PAPER, WEATHER, ARENA, READING = LEDGERS
LABELS = {MAIN: "Oracle-auto", PRACTICE: "Managed-practice-auto", REAL: "Managed-real-auto", PAPER: "Kalshi-paper-auto", WEATHER: "Weather-auto", ARENA: "Arena-auto", READING: "Reading-auto"}
WORDS = {MAIN: "main ledger", PRACTICE: "practice account", REAL: "real price account", PAPER: "Kalshi paper orders", WEATHER: "weather journal", ARENA: "practice arena", READING: "kept articles"}
KEEP = 4                # In the second folder. Each copy holds everything since the first day, so older ones add nothing.
HERE = 2                # On this computer, to send from
COPY_AFTER = 6 * 3600   # Seconds between two copies of one record, as for the real price account
RETRY = 1800
OLD = 24 * 3600         # A changed record with an older copy needs the owner.
HANGS = 600             # A share that is gone can hold up a copy for a long time.
SPARE = 2 ** 30         # Bytes. The weather checks need free space more than the copies do.
UNREAD = "This record could not be read or did not pass its check, so no new copy was made."
TIGHT = "Less than 1 GiB is free on Oracle's own disk, so no new copies are made."
WATCHED = "The weather checks run in a terminal window. Press Ctrl+C there, then try again. Nothing was changed."
OTHERS = ("This folder already holds copies of other records, perhaps from before a loss. Choose an empty folder, "
          "or bring those records back first. The guide on managed accounts shows how.")


NONE = "This folder holds no copies made by Oracle."
CLOSE = ("Go back to Oracle now, open Kalshi markets and press Shut down Oracle. Then press Continue here.\n\nOracle brings back the newest good copy of each "
         "record. The records that are here now are moved to a folder beside them. Nothing is deleted.")


def copies(folder, key) -> list:
    """(time, path) of every automatic copy of one record in a folder, oldest first."""
    found = []
    for path in Path(folder).glob(LABELS[key] + "-*.sqlite3"):
        made = re.fullmatch(re.escape(LABELS[key]) + r"-(\d{8}T\d{6}Z)-[0-9a-f]{8}\.sqlite3", path.name)
        if made and path.is_file() and not path.is_symlink():
            try:
                at = datetime.strptime(made[1], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            except ValueError:
                continue  # Not a name Oracle made
            found.append((int(at.timestamp()), path))
    return sorted(found)


def holds(path, key, head) -> bool:
    """Whether a live record contains this entry. It only reads."""
    table = "receipts" if key == WEATHER else "events"
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=4)) as db:
        return db.execute(f"SELECT 1 FROM {table} WHERE hash=?", (head,)).fetchone() is not None


class Copies:
    WAKE = 30

    def __init__(self, server):
        self.server, self.home = server, Path(server.fleet_home)
        self.seconds = {key: Second(self.home, lambda folder, key=key: copies(folder, key), KEEP, f"second-copy-{LABELS[key][:-5].lower()}.json")
                        for key in LEDGERS if key != REAL}
        for key in LEDGERS:  # Also the real price account, which its own thread sends
            self.second(key).same = lambda folder, key=key: self._same(folder, key)
        self.problems, self.tried = {}, False
        self._wait, self._began, self._window = 0, None, None
        self._busy, self._stop = threading.Lock(), threading.Event()
        self._ended, self._saving = 0, threading.Lock()  # How often the owner ended the copies. Held only for a moment.

    def start(self):
        threading.Thread(target=self._loop, name="oracle-copies", daemon=True).start()

    def close(self):
        self._stop.set()

    def now(self) -> int:
        return self.server.market.now()

    def _loop(self):
        while not self._stop.wait(self.WAKE):
            try:
                self.tick()
            except Exception as problem:  # Say what kind, never the details, and try again later.
                print(f"Copying the records was interrupted ({type(problem).__name__}).", file=sys.stderr)

    def second(self, key) -> Second:
        return self.server.market.second if key == REAL else self.seconds[key]

    def existing(self) -> list:
        return [key for key in LEDGERS if (self.home / key).is_file()]

    def folder(self) -> str | None:
        """The one folder for all records. A choice made before the others were copied still counts."""
        return next((d["folder"] for key in (REAL, *self.seconds) if (d := self.second(key).status())), None)

    # Making copies

    def tick(self, asked=False) -> bool:
        now = self.now()
        if now < self._wait or quiet(now) and not asked or self.folder() is None or not self._busy.acquire(blocking=False):
            return False
        try:
            self._wait, self._began = now + RETRY, now
            folder = self.folder()
            for key in self.existing():
                self._one(key, folder)
            self.tried = True
            return True
        finally:
            self._began = None
            self._busy.release()

    def _one(self, key, folder):
        """Copy one record and send it. A problem with one never holds up the others."""
        second, ended = self.second(key), self._ended
        if self.folder() != folder:
            return  # The owner ended the copies in the meantime.
        try:
            if key == REAL:
                if second.status():
                    return  # The weekly work's own thread copies and sends this one.
                found = self._real()
            else:
                found = self._local(key)
        except (ValueError, OSError, sqlite3.Error) as problem:
            self.problems[key] = TIGHT if str(problem) == TIGHT else UNREAD
            return
        self.problems.pop(key, None)
        state = second.status()
        if state is None:  # A record that is new since the owner chose the folder
            try:
                self._known(folder)
                self._keep({key: second.place(folder, found)}, ended)
            except ValueError as problem:
                self.problems[key] = str(problem)
        elif not (state["at"] == found[-1][0] and not state["problem"] and self._there(folder, found[-1][1])):
            second.send(found)

    def _keep(self, places, ended) -> bool:
        """Save the folder, unless the owner ended the copies while they were being sent."""
        with self._saving:
            if ended != self._ended:
                return False
            for key, setting in places.items():
                self.second(key).keep(setting)
            return True

    @staticmethod
    def _there(folder, copy) -> bool:
        """The newest copy was read back once when it was sent. After that, looking at its size is enough."""
        try:
            return (Path(folder) / copy.name).stat().st_size == copy.stat().st_size
        except OSError:
            return False

    @staticmethod
    def _known(folder):
        """Without its drive, the folder can be an empty one on another disk. So it must hold an earlier copy."""
        try:
            if any(copies(folder, key) for key in LEDGERS):
                return
        except OSError:
            raise ValueError(AWAY) from None
        raise ValueError(EMPTY if Path(folder).is_dir() else AWAY)

    def _same(self, folder, key):
        """Never let the copies of a new or older record push out the copies of a lost one."""
        for _, copy in reversed(copies(folder, key)):
            try:
                head = inspect(copy, key)["head"]
            except (ValueError, sqlite3.Error):
                continue  # A damaged copy protects nothing. The one before it may be good.
            try:
                same = set(head) == {"0"} or holds(self.home / key, key, head)
            except sqlite3.Error:
                raise ValueError(UNREAD) from None
            if not same:
                raise ValueError(OTHERS)
            return

    def _real(self, fresh=False) -> list:
        desk = self.server.market
        found = desk._copies()
        if not found or fresh and desk.path.stat().st_mtime >= found[-1][0]:
            desk._managedBackup({}, auto=True)
        return desk._copies()

    def _local(self, key, fresh=False) -> list:
        """Make a checked copy if the record changed, then drop the older ones on this computer."""
        folder, now = self.home / "backups", self.now()
        found = [c for c in copies(folder, key) if c[0] <= now]
        last = found[-1][0] if found else None
        # An entry from the same second as the copy may have come just after it, so it counts as new.
        if last is not None and ((self.home / key).stat().st_mtime < last or not fresh and now - last < COPY_AFTER):
            return found
        if shutil.disk_usage(self.home).free < SPARE:
            raise ValueError(TIGHT)
        folder.mkdir(mode=0o700, exist_ok=True)
        stamp = datetime.fromtimestamp(now, timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = folder / f"{LABELS[key]}-{stamp}-{secrets.token_hex(4)}.sqlite3"
        part = path.with_suffix(".part")
        os.close(os.open(part, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600))
        try:
            with closing(sqlite3.connect((self.home / key).resolve().as_uri() + "?mode=ro", uri=True, timeout=4)) as live, \
                    closing(sqlite3.connect(part)) as copy:
                copy.execute("PRAGMA synchronous=OFF")  # So a reader's lock on the live file stays short. It is saved below.
                live.backup(copy)
            inspect(part, key)
            with part.open("rb+") as done:
                os.fsync(done.fileno())
            os.replace(part, path)
        except BaseException:
            part.unlink(missing_ok=True)
            raise
        for _, old in copies(folder, key)[:-HERE]:
            old.unlink(missing_ok=True)
        return copies(folder, key)

    # The page

    def dispatch(self, action, payload) -> dict:
        if action == "recordCopies" and payload == {}:
            return self.status()
        if action == "recordCopyAgain" and payload == {}:
            return self.again()
        if action == "recordRestore" and payload == {}:
            return self.ask()
        text = payload.get("folder")
        if action != "recordCopyFolder" or set(payload) != {"folder"} or not isinstance(text, str) or len(text) > 1000 or "\0" in text:
            raise ValueError("Enter a folder.")
        if not text.strip():
            with self._saving:  # It never waits for a slow drive.
                self._ended += 1
                for key in LEDGERS:
                    self.second(key).forget()
            self.problems.clear()
        else:
            self.choose(text)
        return self.status()

    def ask(self) -> dict:
        """Open the window that brings records back. It works on after Oracle closed, because nothing is replaced before."""
        if self._window is not None and self._window.poll() is None:
            raise ValueError("That window is already open.")
        try:
            self._window = subprocess.Popen(
                [sys.executable, "-E", "-s", "-B", str(Path(__file__).resolve()), "restore", str(self.home.resolve())], start_new_session=True,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=helper_env(window=True))
        except OSError:
            raise ValueError("The window could not be opened.") from None
        return self.status()

    def again(self) -> dict:
        """The owner connected the drive and does not want to wait for the next look."""
        if self.folder() is None:
            raise ValueError("Choose the folder first.")
        if self.server.market.second.status():
            self.server.market.job_second()
        self._wait = 0
        self.tick(asked=True)
        return self.status()

    def choose(self, text):
        if not self._busy.acquire(timeout=20):
            raise ValueError("Oracle is still copying. Try again in a minute.")
        try:
            self._began = self.now()
            existing, places, ended = self.existing(), {}, self._ended
            for key in existing:
                self.second(key).place(text)  # Look first, so a folder that is refused gets no copies.
            for key in existing:
                try:
                    found = self._real(fresh=True) if key == REAL else self._local(key, fresh=True)
                except (OSError, sqlite3.Error):
                    raise ValueError(f"The {WORDS[key]} could not be copied. " + UNREAD) from None
                places[key] = self.second(key).place(text, found)
            if not self._keep(places, ended):  # All records change to the new folder together, or none does.
                raise ValueError("Second copies were turned off in the meantime, so the folder was not saved.")
            for key in LEDGERS:
                if key not in places:
                    self.second(key).forget()
            self.problems.clear()
            self.tried = True
        finally:
            self._began = None
            self._busy.release()

    def status(self) -> dict:
        """How each record stands. It looks at this computer only, so a missing drive cannot hold it up."""
        now, folder, rows = self.now(), self.folder(), []
        for key in self.existing():
            d = self.second(key).status() or {"at": None, "problem": ""}
            changed = d["at"] is None or (self.home / key).stat().st_mtime >= d["at"]
            rows.append({"name": WORDS[key], "at": d["at"], "changed": changed, "problem": self.problems.get(key) or d["problem"]})
        behind = min((r for r in rows if r["changed"]), key=lambda r: r["at"] or 0, default=None)
        problem = next((f"{r['problem']} This is about the {r['name']}." if r["problem"] in (UNREAD, OTHERS) else r["problem"] for r in rows if r["problem"]), "")
        if self._began is not None and now - self._began > HANGS:
            problem = AWAY
        state = ("none" if folder is None else "problem" if problem else
                 "old" if self.tried and behind and now - (behind["at"] or 0) > OLD else "ok")
        return {"state": state, "folder": folder, "records": rows, "behind": behind, "problem": problem, "now": now}


# The way back

def restore(folder, home, wait=5) -> dict:
    """Bring back the newest good copy of every record. Records that are there now are moved aside, never deleted."""
    import field55
    from versions import holding
    folder, home = Path(folder).expanduser(), Path(home).expanduser().resolve()
    if not any(copies(folder, key) for key in LEDGERS):
        raise ValueError(NONE)
    if home in (Path.home().resolve(), *Path.home().resolve().parents) or (home / ".git").exists():
        raise ValueError("Choose a folder that holds only Oracle's records.")
    new = home.with_name(f".{home.name}-restoring-{secrets.token_hex(4)}")
    new.parent.mkdir(parents=True, exist_ok=True)
    new.mkdir(mode=0o700)
    try:
        found = {}
        for key in LEDGERS:
            for at, copy in reversed(copies(folder, key)):
                target = new / key
                target.parent.mkdir(mode=0o700, exist_ok=True)
                shutil.copyfile(copy, target)
                target.chmod(0o600)
                try:
                    found[key] = {"at": at, "head": inspect(target, key)["head"]}
                    break
                except (ValueError, OSError, sqlite3.Error):
                    target.unlink()  # Damaged. The copy before it may be good.
        if not found:
            raise ValueError("None of the copies passed its check. Nothing was changed.")
        os.sync()
        aside = None
        if home.exists():
            with holding(home, wait=wait):  # Oracle is closed and no weather check is writing.
                if field55.watching(home / "forward55"):
                    raise ValueError(WATCHED)
                if any(home.iterdir()):
                    aside = home.with_name(f"{home.name}-before-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}")
                    os.rename(home, aside)
                else:
                    home.rmdir()
                os.rename(new, home)
        else:
            os.rename(new, home)
        return {"records": found, "aside": aside}
    finally:
        shutil.rmtree(new, ignore_errors=True)


def said(done, home) -> str:
    rows = []
    for key in LEDGERS:
        d = done["records"].get(key)
        when = d and datetime.fromtimestamp(d["at"]).strftime("%B %-d, %Y, %-I:%M %p")
        rows.append(f"{WORDS[key].capitalize()}: " + (f"back, as it was on {when}" if d else "there was no usable copy"))
    if done["aside"]:
        rows.append(f"\nWhat was there before is now in\n{done['aside']}")
    return f"Oracle's records are back in\n{home}\n\n" + "\n".join(rows)


def main() -> int:
    from desktop_app import window
    if len(sys.argv) not in (3, 4) or sys.argv[1] != "restore":
        print(__doc__)
        return 2
    home, folder = sys.argv[2], sys.argv[3] if len(sys.argv) == 4 else None
    asks = folder is None
    os.umask(0o077)
    try:
        if asks:
            folder = window("--file-selection", "--directory", "--title=Choose the folder with Oracle's second copies")
            if folder is None:
                return 1
            if not any(copies(folder, key) for key in LEDGERS):
                raise ValueError(NONE)
            if window("--question", "--no-markup", "--width=520", "--ok-label=Continue", "--cancel-label=Cancel", "--text=" + CLOSE) is None:
                return 1
        words, code = said(restore(folder, home, wait=60 if asks else 5), home) + "\n\nOpen Oracle again." * asks, 0
    except ValueError as problem:
        words, code = str(problem), 1
    except OSError:
        words, code = "The records could not be brought back. Check the drive and the free space. Your copies were not changed.", 1
    print(words)
    if asks:
        window("--error" if code else "--info", "--no-markup", "--width=520", "--text=" + words)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
