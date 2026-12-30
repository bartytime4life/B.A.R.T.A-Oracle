"""The managed account. Pretend money, one approval per order, no order route.

Records stay in their own local, append-only ledger, apart from the LAB desk and Kalshi paper
orders. Money is in whole cents. Everything shown is rebuilt from the records each time.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import sqlite3
import threading
import time

from kalshi_paper import SCHEMA, ZERO, Blocked, _encode, _need, _receipt

FILE = "stock-practice.sqlite3"
# Saved with the first record. "falls" is how far Oracle assumes each fund could drop in a very bad
# market, in percent. It is Oracle's own round number, not a forecast.
POLICY = {"version": 1, "prices": "invented-1", "orderPct": 25, "dayLossPct": 5, "weekLossPct": 10,
          "falls": {"us": 55, "world": 60, "bonds": 20}}
FUNDS = {"us": "US large companies", "world": "Companies outside the US", "bonds": "US bonds"}
GOALS = {"grow": "Growth", "balance": "Balanced", "protect": "Safety first"}
RANGES = {"dollars": (1_000, 1_000_000, "an amount from $1,000 to $1,000,000, in whole dollars"),
          "years": (1, 40, "1 to 40 years"),
          "maxLossPct": (5, 60, "a largest acceptable loss from 5% to 60%"),
          "reservePct": (1, 90, "a cash reserve from 1% to 90%")}


def _now() -> int:
    return int(time.time())


def check_setup(d) -> dict:
    """The owner's goal and limits. Nothing else in Oracle can set or change them."""
    _need(isinstance(d, dict) and set(d) == {*RANGES, "goal", "funds"}, "Fill in every part of the setup.")
    for name, (low, high, words) in RANGES.items():
        _need(type(d[name]) is int and low <= d[name] <= high, f"Enter {words}.")
    _need(isinstance(d["goal"], str) and d["goal"] in GOALS, "Choose a goal.")
    funds = d["funds"]
    _need(isinstance(funds, list) and funds and all(isinstance(f, str) and f in FUNDS for f in funds)
          and len(set(funds)) == len(funds), "Choose at least one kind of fund.")
    return {**d, "funds": [f for f in FUNDS if f in funds]}


class _Book:
    """Everything is rebuilt from the records, and every record is checked again on the way."""

    def __init__(self):
        self.time, self.setup, self.started, self.stopped = 0, None, None, False
        self.cash, self.past, self.denied = 0, [], []

    def equity(self) -> int:
        return self.cash

    def apply(self, seq, now, kind, d):
        _need(now >= self.time, "The computer clock moved backwards. Check the system clock.")
        if kind == "init":
            _need(seq == 1 and d == POLICY)
        elif kind == "setup":
            _need(check_setup(d) == d)
            if self.setup is not None:
                self.past.append({"setup": self.setup, "started": self.started, "ended": now,
                                  "start": self.setup["dollars"] * 100, "end": self.equity()})
            self.setup, self.started, self.stopped = d, now, False
            self.cash = d["dollars"] * 100
        elif kind == "stop":
            _need(set(d) == {"stopped"} and type(d["stopped"]) is bool and self.setup is not None)
            self.stopped = d["stopped"]
        elif kind == "deny":
            _need(set(d) == {"reason"} and isinstance(d["reason"], str))
            self.denied.append({"time": now, **d})
        else:
            _need(False)
        self.time = now

    def status(self, now):
        return {"now": now, "prices": POLICY["prices"], "choices": {"funds": FUNDS, "goals": GOALS},
                "setup": self.setup, "started": self.started, "stopped": self.stopped,
                "cash": self.cash, "equity": self.equity(), "past": self.past[::-1],
                "denied": self.denied[:-21:-1]}


def _replay(db) -> tuple[_Book, int, str]:
    try:
        installed = {row[0] for row in db.execute(
            "SELECT sql FROM sqlite_master WHERE type IN ('table','trigger','view') "
            "AND substr(name,1,7) <> 'sqlite_'")}
        _need(installed == set(SCHEMA))
        book, seq, head = _Book(), 0, ZERO
        for number, stamp, kind, body, prev, receipt in db.execute(
                "SELECT seq,time,kind,body,prev,hash FROM events ORDER BY seq"):
            data = json.loads(body)
            _need(number == seq + 1 and prev == head and _encode(data) == body
                  and _receipt(number, stamp, kind, body, prev) == receipt and (kind == "init") == (seq == 0))
            book.apply(number, stamp, kind, data)
            seq, head = number, receipt
        _need(seq > 0)
        return book, seq, head
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError, sqlite3.Error):
        raise ValueError("The managed account ledger did not pass its checks. Use a verified backup.") from None


class StockPaper:
    """One operator, one ledger. Nothing here can reach a broker."""
    FIELDS = {"managedStatus": set(), "managedSetup": {"setup", "restart"}, "managedStop": {"stopped"},
              "managedBackup": set()}
    ACTIONS = frozenset(FIELDS)

    def __init__(self, home):
        self.path = Path(home) / FILE
        self._lock = threading.RLock()
        self._db = None
        self._closed = False

    def close(self):
        with self._lock:
            self._closed = True
            if self._db is not None:
                self._db.close()
                self._db = None

    def _open(self):
        """The file is created on first use, so a problem here never stops the rest of Oracle."""
        _need(not self._closed, "The managed account ledger is closed.")
        if self._db is not None:
            return self._db
        fresh = not self.path.exists()
        if fresh:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.close(os.open(self.path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600))
        db = sqlite3.connect(self.path, isolation_level=None, check_same_thread=False)
        try:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            if fresh:
                db.execute("BEGIN IMMEDIATE")
                for sql in SCHEMA:
                    db.execute(sql)
                self._append(db, _Book(), 0, ZERO, "init", POLICY, _now())
                db.execute("COMMIT")
            _replay(db)
        except BaseException:
            db.close()
            if fresh:
                self.path.unlink(missing_ok=True)
            raise
        self._db = db
        return db

    @staticmethod
    def _append(db, book, seq, head, kind, data, now):
        body = _encode(data)
        book.apply(seq + 1, now, kind, json.loads(body))
        receipt = _receipt(seq + 1, now, kind, body, head)
        db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)", (seq + 1, now, kind, body, head, receipt))
        return seq + 1, receipt

    def _write(self, make):
        """Save what `make(book, now)` yields, all or nothing. Each record is applied before the next is made."""
        with self._lock:
            db = self._open()
            now = _now()
            db.execute("BEGIN IMMEDIATE")
            try:
                book, seq, head = _replay(db)
                try:
                    for kind, data in make(book, now):
                        seq, head = self._append(db, book, seq, head, kind, data, now)
                except Blocked as exc:
                    db.execute("ROLLBACK")
                    db.execute("BEGIN IMMEDIATE")
                    book, seq, head = _replay(db)
                    self._append(db, book, seq, head, "deny", {"reason": str(exc)}, now)
                    db.execute("COMMIT")
                    raise
                db.execute("COMMIT")
            finally:
                if db.in_transaction:
                    db.execute("ROLLBACK")
            return book.status(now)

    def _read(self):
        with self._lock:
            return _replay(self._open())[0]

    def dispatch(self, action, payload):
        _need(set(payload) == self.FIELDS[action], "Invalid managed account request.")
        try:
            return getattr(self, "_" + action)(payload)
        except (sqlite3.Error, OSError):
            raise ValueError("The managed account ledger is unavailable. Check storage and try again.") from None

    def _managedStatus(self, _):
        return self._read().status(_now())

    def _managedSetup(self, p):
        setup = check_setup(p["setup"])
        _need(type(p["restart"]) is bool)

        def make(book, _now):
            _need(p["restart"] == (book.setup is not None),
                  "This account is already set up. Choose Start over to replace it.")
            yield "setup", setup
        return self._write(make)

    def _managedStop(self, p):
        _need(type(p["stopped"]) is bool, "Choose stop or resume.")

        def make(book, _now):
            _need(book.setup is not None, "Set up the account first.")
            yield "stop", {"stopped": p["stopped"]}
        return self._write(make)

    def _managedBackup(self, _):
        with self._lock:
            db = self._open()
            _, count, head = _replay(db)
            folder = self.path.parent / "backups"
            folder.mkdir(mode=0o700, exist_ok=True)
            stamp = datetime.fromtimestamp(_now(), timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            path = folder / f"Managed-paper-{stamp}-{secrets.token_hex(4)}.sqlite3"
            os.close(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600))
            try:
                copy = sqlite3.connect(path)
                try:
                    db.backup(copy)
                    _need(_replay(copy)[1:] == (count, head))
                finally:
                    copy.close()
            except BaseException:
                path.unlink(missing_ok=True)
                raise
            return {"name": path.name, "events": count}
