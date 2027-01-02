"""The record files Oracle keeps, and the check that replays each one and reads its last entry."""
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3

import arena
from core import Core
import field55
import kalshi_paper
import reading
import stock_feed
import stock_paper

LEDGERS = ("oracle.sqlite3", "stock-practice.sqlite3", "stock-real-prices.sqlite3",
           "kalshi-paper.sqlite3", "forward55/public.sqlite3", arena.NAME, reading.NAME)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inspect(path, key):
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1, "Unsupported file")
    require(not any(Path(str(path)+ext).exists() for ext in ("-wal", "-journal", "-shm")),
            "Stop writers and resolve SQLite sidecars first")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite check failed")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        require(version == int(key in (LEDGERS[0], LEDGERS[4])), "Unsupported schema")
        if key == LEDGERS[0]:
            head = Core.inspect(path)["head"]
        elif key == LEDGERS[4]:
            events = field55.replay(db)
            head = events[-1]["hash"] if events else field55.GENESIS
        elif key == LEDGERS[3]:
            head = kalshi_paper._replay(db)[2]
        elif key == arena.NAME:
            head = arena._replay(db)[2]
        elif key == reading.NAME:
            head = reading.verify(db)
        else:
            rules = stock_paper.POLICY if key == LEDGERS[1] else stock_paper.policy(stock_feed.Alpaca)
            head = stock_paper._replay(db, rules)[2]
    return dict(sha256=digest(path), schema=version, head=head)


def inventory(home):
    require(home.is_dir() and not (home/"forward55").is_symlink(), "Missing or redirected ledger home")
    found = {k: inspect(home/k, k) for k in LEDGERS if (home/k).exists() or (home/k).is_symlink()}
    require(LEDGERS[0] in found, "Main ledger required")
    return found
