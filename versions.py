"""Installed versions of Oracle, each in its own folder, and the safe switch from one to another.

    ~/.local/share/barta-oracle/
        state.json          which version runs, the one before it, and where the records are
        versions/12/        the program files of version 1.12, exactly as they are on GitHub
        versions/12.json    their SHA-256 values
        copies/             checked copies of the records, made before every switch
        weather/12/         the program the weather checks run, copied when the owner turned them on

The records stay in their own folder and are never moved. A switch copies them, opens the copy in the
new version, and changes one line in state.json. Whatever goes wrong before that line changes, the old
version is still the one that starts.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zlib

ROOT = Path(__file__).resolve().parent
SWITCH = 75               # Oracle closes with this code when another version should start
UNINSTALL = 76            # and with this one when it should be removed
KEEP = 3                  # Copies of the records
SPARE = 64 * 2 ** 20      # Bytes that must stay free
LARGEST, MOST = 64 * 2 ** 20, 2000  # Of an unpacked version, in bytes and files
LEFT_OUT = ("tests/", ".github/", ".githooks/")  # Not part of an installed version
WEATHER = "forward55/public.sqlite3"
TIMER = "barta-oracle-forward55.service"
UNREADY = "Another Oracle or a weather check is using the records. Try again in a minute."


class Problem(ValueError):
    """Fixed words for the owner."""


def need(ok, words):
    if not ok:
        raise Problem(words)


def label(number) -> str:
    return f"1.{number}"


def digest(data) -> str:
    return hashlib.sha256(data).hexdigest()


def data_folder() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "barta-oracle"


def write_safely(path, value):
    """Replace a small file in one step, so a power cut leaves the old one or the new one."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".new-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(value, out, sort_keys=True)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise
    sync(path.parent)


def sync(folder):
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


# What goes into a version

def included(name) -> bool:
    return not name.startswith(LEFT_OUT)


def safe_name(name) -> bool:
    path = PurePosixPath(name)
    return (bool(re.fullmatch(r"[A-Za-z0-9._/ -]{1,200}", name)) and not path.is_absolute()
            and str(path) == name and ".." not in path.parts)


def read_package(data) -> dict:
    """{name: (bytes, runnable)}. Only plain files with plain names, and no more than expected."""
    found, size = {}, 0
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            for item in tar:
                size += item.size
                need(item.isreg() and safe_name(item.name) and item.name not in found and included(item.name)
                     and size <= LARGEST and len(found) < MOST, "The download holds something unexpected. Nothing was installed.")
                found[item.name] = tar.extractfile(item).read(), bool(item.mode & 0o100)
    except (tarfile.TarError, OSError, EOFError, UnicodeError, zlib.error):
        raise Problem("The download is damaged. Nothing was installed.") from None
    need("oracle.py" in found and "desktop_app.py" in found, "The download is not a complete Oracle. Nothing was installed.")
    return found


def read_folder(folder) -> dict:
    return {p.relative_to(folder).as_posix(): (p.read_bytes(), bool(p.stat().st_mode & 0o100))
            for p in sorted(folder.rglob("*")) if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts}


class Versions:
    def __init__(self, folder=None):
        self.folder = Path(folder or data_folder())
        self.slots, self.copies = self.folder / "versions", self.folder / "copies"

    # State

    def state(self) -> dict:
        try:
            found = json.loads((self.folder / "state.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return found if type(found) is dict and type(found.get("current")) is int and type(found.get("home")) is str else {}

    def save(self, **changes) -> dict:
        state = {"format": 1, "previous": None, "proven": True, "heads": {}, "wish": None, "leave": None, "last": None, **self.state(), **changes}
        write_safely(self.folder / "state.json", state)
        return state

    @contextmanager
    def alone(self):
        import fcntl
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (self.folder / ".lock").open("w") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Problem("Oracle is already changing its version.") from None
            yield

    # Version folders

    def slot(self, number) -> Path:
        need(type(number) is int and number > 0, "Unknown version.")
        return self.slots / str(number)

    def add(self, number, files, commit) -> Path:
        """Write a version beside the others. Its list of files comes last, so a half-written one never counts."""
        slot, listing = self.slot(number), self.slots / f"{number}.json"
        if listing.exists():
            try:
                return self.check(number)
            except Problem:
                pass
        need(shutil.disk_usage(self.existing(self.folder)).free > sum(len(data) for data, _ in files.values()) + SPARE,
             "There is not enough free space on this computer. Nothing was changed.")
        listing.unlink(missing_ok=True)
        shutil.rmtree(slot, ignore_errors=True)
        self.slots.mkdir(mode=0o700, parents=True, exist_ok=True)
        for name, (data, runnable) in files.items():
            need(safe_name(name), "The version holds an unexpected file name. Nothing was installed.")
            target = slot / name
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o700 if runnable else 0o600)
        os.sync()  # Every file is on the disk before the list says so.
        write_safely(listing, {"version": number, "commit": commit, "files": {n: digest(d) for n, (d, _) in files.items()}})
        return self.check(number)

    @staticmethod
    def existing(folder) -> Path:
        while not folder.exists():
            folder = folder.parent
        return folder

    def about(self, number) -> dict:
        try:
            found = json.loads((self.slots / f"{number}.json").read_text(encoding="utf-8"))
            need(found["version"] == number and type(found["files"]) is dict, "")
            return found
        except (OSError, ValueError, KeyError, TypeError):
            raise Problem(f"Version {label(number)} is not complete.") from None

    def check(self, number) -> Path:
        """Every file is there and unchanged. Extra files are refused too, because Python would load them."""
        slot, files = self.slot(number), self.about(number)["files"]
        links = slot.is_symlink() or any(p.is_symlink() for p in slot.rglob("*"))
        need(slot.is_dir() and not links and {n: digest(d) for n, (d, _) in read_folder(slot).items()} == files,
             f"The files of version {label(number)} have changed.")
        return slot

    def known(self) -> list:
        return sorted(int(p.stem) for p in self.slots.glob("*.json") if p.stem.isdigit())

    def tidy(self):
        """Remove versions and copies that are no longer needed. The weather timer may still run from one."""
        state = self.state()
        for number in self.known():
            slot = self.slot(number)
            if number not in (state.get("current"), state.get("previous"), state.get("wish")) and not timer_uses(slot):
                (self.slots / f"{number}.json").unlink(missing_ok=True)
                shutil.rmtree(slot, ignore_errors=True)
        for old in sorted(p for p in self.copies.glob("*") if p.is_dir())[:-KEEP]:
            shutil.rmtree(old, ignore_errors=True)

    # The weather checks. Their timer goes on while Oracle is closed, updated or repaired, so it never runs from a slot.

    def weather_program(self, number) -> Path:
        """A copy of this version for the weather timer. Only a new press on the button starts the checks from another one."""
        place, files = self.folder / "weather" / str(number), self.about(number)["files"]
        if place.is_dir() and (timer_uses(place) or {n: digest(d) for n, (d, _) in read_folder(place).items()} == files):
            return place
        slot = self.check(number)
        need(shutil.disk_usage(self.folder).free > sum(p.stat().st_size for p in slot.rglob("*") if p.is_file()) + SPARE,
             "There is not enough free space on this computer. The weather checks were not turned on.")
        place.parent.mkdir(mode=0o700, exist_ok=True)
        partial = place.with_name(".partial")
        shutil.rmtree(partial, ignore_errors=True)
        shutil.copytree(slot, partial)
        os.sync()
        shutil.rmtree(place, ignore_errors=True)
        os.rename(partial, place)
        return place

    def tidy_weather(self, place):
        """The timer now runs from `place`, so no other copy is needed."""
        for old in place.parent.iterdir():
            if old != place:
                shutil.rmtree(old, ignore_errors=True)

    # Running a version

    def ask(self, number, *command, wait=180) -> dict:
        """Run one of a version's own commands and read its answer."""
        done = subprocess.run([sys.executable, "-E", "-s", "-B", str(self.slot(number) / "desktop_app.py"), *map(str, command)],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=wait, check=False)
        try:
            need(done.returncode == 0, "")
            found = json.loads(done.stdout.decode().strip().splitlines()[-1])
            need(type(found) is dict, "")
            return found
        except (ValueError, IndexError):
            raise Problem(f"Version {label(number)} did not pass its check on this computer.") from None

    def try_on(self, number, copy, heads) -> dict:
        """Open a copy of the records in this version. Every last entry must be the same as before."""
        self.check(number)
        with tempfile.TemporaryDirectory(dir=self.folder, prefix=".try-") as folder:
            shutil.copytree(copy, Path(folder) / "records")
            found = self.ask(number, "probe", Path(folder) / "records")
        need(heads.items() <= dict(found.get("heads") or {}).items(), f"Version {label(number)} could not read your records.")
        return found

    # The switch. Oracle's server is closed while this runs.

    def switch(self) -> int:
        """Do what state.json asks for. Returns the version that should start now."""
        with self.alone():
            state = self.state()
            old, new = state["current"], state.get("wish")
            if new is None:
                return old
            try:
                need(new != old, "That version is already running.")
                heads, copy = self.copy(Path(state["home"]), f"{old}-to-{new}")
                self.try_on(new, copy, heads)
                self.save(current=new, previous=old, proven=False, heads=heads, wish=None, last=None)
                return new
            except Exception as found:
                self.stay(found)
                return old

    def stay(self, found):
        words = str(found) if isinstance(found, Problem) else "The new version could not be prepared."
        self.save(wish=None, last={"what": "stayed", "words": words, "at": int(time.time())})

    def copy(self, home, name) -> tuple:
        """A checked copy of every record. Nothing may write while it is made."""
        with holding(home):
            heads, files = inspect(home), records(home)
            size = sum((home / n).stat().st_size for n in files)
            need(shutil.disk_usage(self.folder).free > 3 * size + SPARE,
                 "There is not enough free space to copy your records first. Nothing was changed.")
            target = self.copies / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{name}"
            partial = target.with_name(".partial")
            shutil.rmtree(partial, ignore_errors=True)
            for n in files:
                (partial / n).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with (home / n).open("rb") as source, (partial / n).open("xb") as out:
                    shutil.copyfileobj(source, out)
                    out.flush()
                    os.fsync(out.fileno())
                (partial / n).chmod(0o600)
            need(inspect(partial) == heads and all(digest((partial / n).read_bytes()) == digest((home / n).read_bytes()) for n in files),
                 "The copy of your records did not match. Nothing was changed.")
            os.rename(partial, target)
            sync(self.copies)
            return heads, target

    def reopen(self):
        """Before a new version opens the real records, read every last entry once more."""
        state = self.state()
        if not state["proven"]:
            with holding(Path(state["home"])):
                need(self.unchanged(Path(state["home"]), state["heads"]), "The records changed during the switch.")

    def prove(self):
        """The version that was just switched to runs with the real records. From now on it is the normal one."""
        state = self.state()
        if state and not state["proven"]:
            self.save(proven=True, last={"what": "changed", "version": state["current"], "at": int(time.time())})
        if state:
            self.tidy()

    def unchanged(self, home, heads) -> bool:
        """Whether nothing was written since the switch. The weather checks go on by themselves and don't count."""
        now = inspect(home)
        return all(now.get(k) == v for k, v in heads.items() if k != WEATHER) and set(now) <= set(heads) | {WEATHER}

    def recover(self) -> int:
        """The new version did not start. Go back, unless it already wrote something the old one may not know."""
        with self.alone():
            state = self.state()
            if state["proven"] or state["previous"] is None:
                return state["current"]
            with holding(Path(state["home"])):
                same = self.unchanged(Path(state["home"]), state["heads"])
            need(same, "The new version stopped after it had saved something new. Your records are safe and were left "
                       "as they are. Ask for help before you open Oracle again.")
            self.check(state["previous"])
            self.save(current=state["previous"], previous=None, proven=True, last={
                "what": "returned", "version": state["current"], "at": int(time.time())})
            return state["previous"]


# Records

def records(home) -> list:
    """Every file Oracle keeps in the records folder, except older copies."""
    skip = lambda p: p.is_symlink() or "backups" in p.relative_to(home).parts or p.name.startswith((".", "receipt-", "restore-"))
    return sorted(p.relative_to(home).as_posix() for p in home.rglob("*") if p.is_file() and not skip(p))


def inspect(home) -> dict:
    """The last entry of every record file, after replaying it from the start."""
    from record_files import inventory
    try:
        return {name: found["head"] for name, found in inventory(home).items()}
    except (ValueError, OSError):
        raise Problem("Oracle could not check your records. Nothing was changed.") from None


@contextmanager
def holding(home, wait=60):
    """Keep Oracle and the weather checks from writing. A weather check takes a few seconds, so wait for it."""
    import field55
    from storage import exclusive_ledger
    until = time.monotonic() + wait
    with ExitStack() as stack:
        while True:
            try:
                with ExitStack() as tried:
                    tried.enter_context(exclusive_ledger(home))
                    if (home / "forward55").is_dir():
                        tried.enter_context(field55.guard(home / "forward55"))
                    stack.push(tried.pop_all())
                break
            except (ValueError, OSError):
                need(time.monotonic() < until, UNREADY)
                time.sleep(.5)
        yield


def timer_uses(folder, option="") -> bool:
    """Whether the weather timer runs from this folder, or has it as an option. If that can't be told, assume it does."""
    if not Path("/run/systemd/system").exists():
        return False  # No timers here at all
    try:
        run, timer = (subprocess.run(["/usr/bin/systemctl", "--user", "show", unit, f"--property={part}"],
                                     capture_output=True, timeout=10, check=False)
                      for unit, part in ((TIMER, "ExecStart"), (TIMER.replace(".service", ".timer"), "ActiveState")))
    except (OSError, subprocess.SubprocessError):
        return True
    command = run.stdout.decode("utf-8", "replace")
    if run.returncode or timer.returncode or "field55.py" not in command and b"=active" in timer.stdout:
        return True
    return f"{option} {folder} " in command if option else f"{folder}/" in command
