"""A second place for the automatic copies of one record, in a folder the owner chose.

Only copies that already passed their check are sent, byte for byte. The folder must be on another file
system than Oracle's own, and that is checked again every time: without its drive, the folder of a USB
drive can be an ordinary empty folder on the main disk. For the same reason, later copies go only where an
earlier one already is. The setting stays on this computer.
"""
from __future__ import annotations

import errno
import json
import os
from pathlib import Path
import threading

SETTING = "managed-second-copy.json"
AWAY = "The folder for the second copy could not be reached. Connect its drive or share. Oracle tries again every half hour."
FULL = "The folder for the second copy has no space left."
SAME = "The folder for the second copy is on the same disk as Oracle. If it belongs to a USB drive or a share, connect that first."
EMPTY = "The folder for the second copy no longer holds the earlier copies, so its drive may be away. If this is the right place, save the folder again."


class Second:
    def __init__(self, home, ours, keep, setting=SETTING):
        """`ours(folder)` lists (time, path) of this record's automatic copies in a folder, oldest first."""
        self.home, self._ours, self._keep, self._setting = Path(home), ours, keep, setting
        self.same = lambda folder: None  # Refuses, with a ValueError, a folder with copies of a record that was lost since
        self._lock = threading.Lock()  # For the setting only. A folder that hangs never holds it.

    def status(self) -> dict | None:
        """The folder, the time of the newest copy there, and the last problem. It never touches the folder."""
        try:
            d = json.loads((self.home / self._setting).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        good = isinstance(d, dict) and set(d) == {"folder", "at", "problem"} and all(isinstance(d[k], str) for k in ("folder", "problem"))
        return d if good and type(d["at"]) is int else None

    def _save(self, d):
        path = self.home / self._setting
        part = path.with_suffix(".part")
        part.unlink(missing_ok=True)
        with os.fdopen(os.open(part, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(part, path)

    def choose(self, text, copies):
        """Send the newest copy first. The folder is kept only if that worked."""
        self.keep(self.place(text, copies))

    def place(self, text, copies=None) -> dict:
        """Check a folder and, with copies, send the newest one. It returns the setting without saving it."""
        folder = Path(text.strip()).expanduser()
        if not folder.is_absolute():
            raise ValueError("Enter the full path of a folder, such as /media/you/drive/oracle.")
        try:
            self._check(folder, known=False)
            at = self._put(folder, copies) if copies else 0
        except OSError as problem:
            raise ValueError("The folder was not saved. " + self._words(problem)) from None
        return {"folder": str(folder), "at": at, "problem": ""}

    def keep(self, setting):
        with self._lock:
            self._save(setting)

    def forget(self):
        """Copies already sent stay where they are."""
        with self._lock:
            (self.home / self._setting).unlink(missing_ok=True)

    def send(self, copies) -> bool:
        """Send the newest copy unless it is there already. Returns whether it is there now."""
        now = self.status()
        if now is None or not copies:
            return False
        at, problem = now["at"], ""
        try:
            self._check(Path(now["folder"]), known=True)
            at = self._put(Path(now["folder"]), copies)
        except OSError as failed:
            problem = self._words(failed)
        except ValueError as failed:
            problem = str(failed)
        with self._lock:
            latest = self.status()
            if latest and latest["folder"] == now["folder"] and latest != (done := {**now, "at": at, "problem": problem}):
                self._save(done)
        return not problem

    @staticmethod
    def _words(problem) -> str:
        return FULL if problem.errno in (errno.ENOSPC, errno.EDQUOT) else AWAY

    def _check(self, folder, known):
        if folder.stat().st_dev == self.home.stat().st_dev:
            raise ValueError(SAME)
        if known and not self._ours(folder):
            raise ValueError(EMPTY)
        self.same(folder)

    def _put(self, folder, copies) -> int:
        at, source = copies[-1]
        data, target = source.read_bytes(), folder / source.name
        if not target.is_file() or target.read_bytes() != data:
            part = folder / (source.name + ".part")
            try:
                with open(part, "wb") as f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())
                if part.read_bytes() != data:
                    raise ValueError("The second copy did not match the first. Check that drive.")
                os.replace(part, target)
            except BaseException:
                try:
                    part.unlink(missing_ok=True)
                except OSError:
                    pass  # The drive is gone. The first problem is the one to report.
                raise
        for _, old in self._ours(folder)[:-self._keep]:
            old.unlink(missing_ok=True)
        return at
