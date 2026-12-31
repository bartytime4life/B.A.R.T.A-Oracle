"""A private request counter shared by Oracle's EODHD helpers, including after a restart.

No keys, symbols or prices are stored. Reserve before the request: an interrupted or failed read
still spends its place. This counts Oracle's calls, not calls made by other programs using the key.
"""
from contextlib import closing
from datetime import date, datetime, timezone
import os
from pathlib import Path
import sqlite3

from key_store import Failure

LIMIT = 20


def reserve():
    """Spend one of today's calls, or refuse without sending a request. Days reset at midnight GMT."""
    folder = Path.home() / ".barta-oracle"
    path = folder / "eodhd-requests.sqlite3"
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        if folder.is_symlink():
            raise OSError
        # Create with private permissions, including on a desktop with a permissive umask.
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            fd = None
        if fd is not None:
            os.close(fd)
        # Windows reports synthetic mode bits, not its ACL. Desktop credential helpers run on Linux.
        if path.is_symlink() or not path.is_file() or os.name == "posix" and path.stat().st_mode & 0o077:
            raise OSError
        day = datetime.now(timezone.utc).date().isoformat()
        with closing(sqlite3.connect(path, timeout=5, isolation_level=None)) as db:
            try:
                db.execute("PRAGMA trusted_schema=OFF")
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE IF NOT EXISTS budget (id INTEGER PRIMARY KEY CHECK(id=1), day TEXT NOT NULL, used INTEGER NOT NULL)")
                row = db.execute("SELECT day, used FROM budget WHERE id=1").fetchone()
                if row and date.fromisoformat(row[0]).isoformat() != row[0]:
                    raise Failure("budget")
                if row and (type(row[1]) is not int or not 0 <= row[1] <= LIMIT or row[0] > day):
                    raise Failure("budget")
                used = row[1] if row and row[0] == day else 0
                if used >= LIMIT:
                    raise Failure("limit")
                db.execute("INSERT OR REPLACE INTO budget VALUES (1, ?, ?)", (day, used + 1))
                db.execute("COMMIT")
            finally:
                if db.in_transaction:
                    db.execute("ROLLBACK")
    except (OSError, sqlite3.Error, ValueError):
        raise Failure("budget") from None
