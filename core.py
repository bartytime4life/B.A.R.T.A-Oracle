"""Local evidence store and isolated single-instrument simulation.

All authoritative accounting uses integer cents. The simulation has no broker,
network code, credentials, execution plug-ins, or ways to change its mark.
"""
from __future__ import annotations

import csv
import hashlib
import forward_lab
import io
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

INITIAL = 1_000_000  # cents
POLICY = {"version": 1, "mode": "synthetic", "symbol": "LAB", "initialCents": INITIAL,
          "maxShares": 1000, "positionPct": 20, "frictionBps": 10,
          "dailyTurnoverCents": INITIAL, "ttl": 60}
NOTES = ("note", "experiment", "decision", "prediction")
ZERO = "0" * 64
HEADER = ["date", "open", "high", "low", "close", "volume"]
MAX_CSV = 4 * 1024 * 1024
SCHEMA = (
    "CREATE TABLE events(seq INTEGER PRIMARY KEY, time TEXT NOT NULL, kind TEXT NOT NULL, "
    "body TEXT NOT NULL, prev TEXT NOT NULL, hash TEXT UNIQUE NOT NULL)",
    "CREATE TABLE datasets(id TEXT PRIMARY KEY, raw TEXT NOT NULL)",
    *(f"CREATE TRIGGER lock_{table}_{operation} BEFORE {operation} ON {table} "
      "BEGIN SELECT RAISE(ABORT,'append-only history'); END"
      for table in ("events", "datasets") for operation in ("DELETE", "UPDATE")),
    "PRAGMA user_version=1",
)


def _check(ok: bool, message: str = "Receipt verification failed.") -> None:
    if not ok:
        raise ValueError(message)


def _digest(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _encode(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False,
                      ensure_ascii=False)


def _iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat().replace("+00:00", "Z")


def _day(s: str) -> str:
    _check(isinstance(s, str) and bool(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", s)),
           "A calendar date in YYYY-MM-DD format is required.")
    try:
        return date.fromisoformat(s).isoformat()
    except ValueError:
        raise ValueError("Invalid calendar date.") from None


def _text(value: Any, name: str, limit: int = 500) -> str:
    _check(isinstance(value, str) and 0 < len(value.strip()) <= limit and
           not any(ord(c) < 32 and c not in "\n\t\r" for c in value),
           f"Provide {name} (1–{limit} characters).")
    return value.strip()


def _keys(payload: dict, *keys: str) -> None:
    _check(type(payload) is dict and set(payload) == set(keys),
           "Unexpected or missing request fields.")


def _bars(raw: str) -> list[dict]:
    _check(isinstance(raw, str) and 0 < len(raw.encode("utf-8")) <= MAX_CSV,
           "Use a UTF-8 CSV of at most 4 MiB.")
    reader = csv.reader(io.StringIO(raw.removeprefix("\ufeff"), newline=""), strict=True)
    rows = []
    try:
        _check([v.strip().lower() for v in next(reader, [])] == HEADER,
               "Expected CSV header date,open,high,low,close,volume.")
        for fields in reader:
            if not fields:
                continue
            _check(len(rows) < 25000, "Limit imports to 25,000 rows.")
            _check(len(fields) == 6, f"Expected six columns at line {reader.line_num}.")
            d, o, h, l, c, v = [x.strip() for x in fields]
            _check(not rows or rows[-1]["date"] < d, "Dates must be unique and ascending.")
            _day(d)
            _check(all(re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", s)
                       for s in (o, h, l, c)),
                   f"{d} requires positive OHLC prices with at most 2 decimal places.")
            op, hi, lo, cl = (int(Decimal(s) * 100) for s in (o, h, l, c))
            _check(0 < lo <= min(op, cl) <= max(op, cl) <= hi <= 1_000_000_000,
                   f"{d} requires consistent OHLC prices between $0.01 and $10,000,000.")
            _check(bool(re.fullmatch(r"[0-9]{1,16}", v)) and int(v) <= 2**53 - 1,
                   f"{d} requires nonnegative integer volume.")
            rows.append(dict(zip(HEADER, (d, op / 100, hi / 100, lo / 100, cl / 100, int(v)))))
    except csv.Error:
        raise ValueError(f"Malformed CSV at line {reader.line_num}.") from None
    _check(len(rows) >= 2, "Provide at least two daily bars.")
    return rows


def _metadata(p: dict, now: str) -> dict:
    _keys(p, "name", "source", "license", "asOf", "raw")
    rows = _bars(p["raw"])
    meta = {k: _text(p[k], k, n) for k, n in (("name", 80), ("source", 500), ("license", 240))}
    meta.update(asOf=_day(p["asOf"]), count=len(rows), first=rows[0]["date"],
                last=rows[-1]["date"], rawSha256=_digest(p["raw"]))
    _check(meta["last"] <= meta["asOf"] <= now[:10],
           "As-of date must cover the final bar and cannot be in the future.")
    return {**meta, "id": _digest(_encode(meta))}


@dataclass
class _Book:
    price: int
    cash: int = INITIAL
    shares: int = 0
    basis: int = 0
    costs: int = 0
    realized: int = 0
    stopped: bool = False
    turnover: dict = field(default_factory=dict)
    pending: dict | None = None
    datasets: dict = field(default_factory=dict)
    forecasts: dict = field(default_factory=dict)
    last_forward: str = ""
    seq: int = 0
    head: str = ZERO

    @property
    def equity(self) -> int:
        return self.cash + self.shares * self.price

    def terms(self, p: dict, day: str) -> dict:
        """Return one deterministic risk decision for both preview and execution."""
        _keys(p, "side", "qty", "thesis", "exit")
        _check(not self.stopped, "Emergency stop is active. All simulations are locked.")
        side, qty = p["side"], p["qty"]
        _check(side in ("buy", "sell"), "Only LAB buy or sell is supported.")
        _check(type(qty) is int and 1 <= qty <= POLICY["maxShares"],
               "Use 1–1,000 whole LAB shares.")
        amount = qty * self.price
        cost = (amount * POLICY["frictionBps"] + 9999) // 10000
        sign = 1 if side == "buy" else -1
        cash = self.cash - sign * amount - cost
        shares = self.shares + sign * qty
        value = shares * self.price
        _check(shares >= 0, "Short selling is disabled. Sell only shares held.")
        _check(cash >= 0, "Insufficient cash including simulated costs.")
        _check(cash + value > 0, "No simulation capital remains.")
        if side == "buy":
            _check(value * 100 <= POLICY["positionPct"] * (cash + value),
                   "LAB would exceed the 20% position cap after costs.")
            _check(self.turnover.get(day, 0) + amount + value <= POLICY["dailyTurnoverCents"],
                   "Daily $10,000 turnover budget must leave room to exit.")
            _check(cash + value >= 9 * INITIAL // 10,
                   "10% cumulative loss lock. Further purchases are disabled.")
        return dict(side=side, qty=qty, price=self.price / 100, amount=amount / 100,
                    cost=cost / 100, total=abs(cash - self.cash) / 100,
                    before=self.shares * self.price / self.equity, after=value / (cash + value),
                    cashAfter=cash / 100, thesis=_text(p["thesis"], "a thesis"),
                    exit=_text(p["exit"], "exit conditions"))

    def apply(self, kind: str, d: dict, stamp: str) -> None:
        if kind == "stop":
            _check(type(d["stopped"]) is bool)
            self.stopped, self.pending = d["stopped"], None
        elif kind == "preview":
            args = {k: d[k] for k in ("side", "qty", "thesis", "exit")}
            ts = int(datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp())
            expected = dict(self.terms(args, stamp[:10]), asOf=stamp,
                            expires=ts + POLICY["ttl"], previewId=d["previewId"])
            _check(d == expected)
            self.pending = d
        elif kind == "fill":
            _check(self.pending is not None and d == {**self.pending, "approved": True})
            _check(d["asOf"] <= stamp < _iso(d["expires"]))
            args = {k: d[k] for k in ("side", "qty", "thesis", "exit")}
            terms = self.terms(args, stamp[:10])
            _check(all(d[k] == v for k, v in terms.items()))
            qty = d["qty"]
            amount = qty * self.price
            cost = (amount * POLICY["frictionBps"] + 9999) // 10000
            if d["side"] == "buy":
                self.basis += amount + cost
                self.shares += qty
                self.cash -= amount + cost
            else:
                # Pro rata cost basis, nearest cent, with ties rounded up.
                used = (2 * self.basis * qty + self.shares) // (2 * self.shares)
                self.basis -= used
                self.realized += amount - cost - used
                self.shares -= qty
                self.cash += amount - cost
            self.costs += cost
            self.turnover[stamp[:10]] = self.turnover.get(stamp[:10], 0) + amount
            self.pending = None
            _check(self.cash >= 0 and self.shares >= 0 and self.equity == INITIAL - self.costs)
            _check(self.equity == INITIAL + self.realized + self.shares * self.price - self.basis)
        elif kind == "import":
            _check(d["id"] not in self.datasets and d["asOf"] <= stamp[:10])
            self.datasets[d["id"]] = d
        elif kind == "deny":
            if d["action"] == "preview":
                self.pending = None
        else:
            _check(kind in NOTES)
            if kind == "prediction" and d.get("protocol") == forward_lab.MARKER:
                _check(stamp >= self.last_forward, "Forecast clock moved backwards. Check the system clock.")
                forward_lab.apply(self.forecasts, d, stamp)
                self.last_forward = stamp

    def status(self) -> dict:
        return dict(cash=self.cash / 100, shares=self.shares, price=self.price / 100,
                    equity=self.equity / 100, exposure=self.shares * self.price / self.equity,
                    realized=self.realized / 100, unrealized=(self.shares * self.price - self.basis) / 100,
                    basis=self.basis / 100, costs=self.costs / 100, stopped=self.stopped,
                    events=self.seq, head=self.head, verified=True,
                    datasets=list(reversed(self.datasets.values())))


def _hash(seq: int, stamp: str, kind: str, body: str, prev: str) -> str:
    return _digest(_encode([seq, stamp, kind, body, prev]))


def _append(db: sqlite3.Connection, book: _Book, kind: str, data: dict, stamp: str) -> str:
    body = _encode(data)
    if kind != "init":
        book.apply(kind, data, stamp)
    seq = book.seq + 1
    receipt = _hash(seq, stamp, kind, body, book.head)
    db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)", (seq, stamp, kind, body, book.head, receipt))
    book.head, book.seq = receipt, seq
    return receipt


def _replay(db: sqlite3.Connection, deep: bool = False) -> _Book:
    """Replay from genesis. A dataset or position cannot be substituted in place."""
    try:
        _check(db.execute("PRAGMA user_version").fetchone() == (1,))
        installed = {row[0] for row in db.execute(
            "SELECT sql FROM sqlite_master WHERE type IN ('table','trigger','view') "
            "AND substr(name,1,7) <> 'sqlite_'")}
        _check(installed == set(SCHEMA[:-1]))
        if deep:
            _check(db.execute("PRAGMA quick_check").fetchall() == [("ok",)])
        book = None
        for seq, stamp, kind, body, prev, receipt in db.execute(
                "SELECT seq,time,kind,body,prev,hash FROM events ORDER BY seq"):
            data = json.loads(body)
            _check(type(data) is dict and _encode(data) == body)
            _check(_hash(seq, stamp, kind, body, prev) == receipt)
            if book is None:
                _check(kind == "init" and data == {**POLICY, "priceCents": data["priceCents"]})
                _check(type(data["priceCents"]) is int and data["priceCents"] > 0)
                book = _Book(data["priceCents"])
            else:
                book.apply(kind, data, stamp)
            _check(seq == book.seq + 1 and prev == book.head)
            book.seq, book.head = seq, receipt
        _check(book is not None)
        seen = set()
        for key, raw in db.execute("SELECT id,raw FROM datasets"):
            meta = book.datasets[key]
            _check(_digest(raw) == meta["rawSha256"])
            if deep:
                p = {k: meta[k] for k in ("name", "source", "license", "asOf")}
                _check(meta == _metadata(dict(p, raw=raw), "9999-12-31"))
            seen.add(key)
        _check(seen == book.datasets.keys())
        return book
    except (ValueError, TypeError, KeyError, OverflowError, sqlite3.Error, RecursionError,
            AttributeError, ZeroDivisionError):
        raise ValueError("Receipt or dataset verification failed. Use a verified backup.") from None


def _reserve(path: Path) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.close(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600))


def _connect(path: str, *, readonly: bool = False) -> sqlite3.Connection:
    db = sqlite3.connect(path, uri=readonly, isolation_level=None, check_same_thread=False)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA recursive_triggers=ON")
        db.execute("PRAGMA synchronous=FULL")
    except sqlite3.Error:
        db.close()
        raise
    return db


def _file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _copy(db: sqlite3.Connection, path: Path) -> dict:
    _reserve(path)
    try:
        target = _connect(str(path))
        try:
            db.backup(target)
            book = _replay(target, deep=True)
        finally:
            target.close()
        return {"name": path.name, "sha256": _file_digest(path), "head": book.head}
    except Exception:
        path.unlink(missing_ok=True)
        raise


class Core:
    """Share one instance among local handlers. Never send client-supplied paths."""
    def __init__(self, path: str | Path, price: float):
        try:
            mark = Decimal(str(price))
            _check(mark.is_finite() and 0 < mark <= 999_999_999 and
                   mark * 100 == int(mark * 100), "Use a positive LAB price in whole cents.")
            self._price = int(mark * 100)
        except (InvalidOperation, OverflowError):
            raise ValueError("Invalid simulation price.") from None
        self._lock = threading.RLock()
        self._session = secrets.token_bytes(32)
        self.path = None if str(path) == ":memory:" else Path(path).absolute()
        fresh = self.path is None or not self.path.exists()
        if self.path is not None and fresh:
            _reserve(self.path)
        try:
            self.db = _connect(":memory:" if self.path is None else str(self.path))
        except sqlite3.Error:
            raise ValueError("Cannot open the ledger. Check storage or use a verified backup.") from None
        self._closed = False
        try:
            self.db.execute("BEGIN IMMEDIATE")
            if fresh:
                _check(self.db.execute("SELECT count(*) FROM sqlite_master").fetchone()[0] == 0)
                for sql in SCHEMA:
                    self.db.execute(sql)
                _append(self.db, _Book(self._price), "init", {**POLICY, "priceCents": self._price},
                        _iso(int(time.time())))
            self._verified(deep=True)
            self.db.commit()
        except sqlite3.Error:
            self.db.close()
            raise ValueError("Cannot read the ledger. Check storage or use a verified backup.") from None
        except Exception:
            self.db.close()
            raise

    def _verified(self, deep: bool = False) -> _Book:
        book = _replay(self.db, deep)
        _check(book.price == self._price,
               "Simulation price differs from this ledger. Use its original LAB snapshot.")
        return book

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self.db.close()

    @staticmethod
    def restore(source: str | Path, destination: str | Path, *,
                sha256: str | None = None, head: str | None = None) -> dict:
        """Offline only. Never overwrite or merge a ledger."""
        return _offline(Path(source), Path(destination), sha256, head)

    @staticmethod
    def inspect(source: str | Path, *, sha256: str | None = None,
                head: str | None = None) -> dict:
        """Verify an offline file without creating a new database or changing policy."""
        return _offline(Path(source), None, sha256, head)

    def dispatch(self, action: str, payload: dict | None = None) -> dict:
        p = {} if payload is None else payload
        _check(type(action) is str and type(p) is dict, "Invalid request.")
        with self._lock:
            _check(not self._closed, "Ledger is closed.")
            try:
                if action == "backup":
                    _keys(p)
                    _check(self.path is not None, "Backup requires a file ledger.")
                    self._verified(deep=True)
                    name = f"Oracle-{int(time.time())}-{secrets.token_hex(5)}.sqlite3"
                    return _copy(self.db, self.path.parent / "backups" / name)
                read_only = action in ("verify", "events", "dataset", "status", "trials", "forwardReport",
                                       "cpiStatus")
                self.db.execute("BEGIN" if read_only else "BEGIN IMMEDIATE")
                try:
                    book = self._verified(deep=action == "verify")
                except ValueError as exc:
                    if action == "verify":
                        return dict(verified=False, head="", events=0, error=str(exc))
                    raise
                now = int(time.time())
                stamp = _iso(now)
                try:
                    result = self._execute(action, p, book, now, stamp)
                except ValueError as exc:
                    if action in ("preview", "confirm"):
                        # Only a fixed message is recorded. A token must never reach disk.
                        denial = {"action": action, "reason": str(exc)[:160]}
                        if action == "preview" and p.get("side") in ("buy", "sell"):
                            denial["side"] = p["side"]
                            if type(p.get("qty")) is int and abs(p["qty"]) < 10**12:
                                denial["qty"] = p["qty"]
                        _append(self.db, book, "deny", denial, stamp)
                        self.db.commit()
                    raise
                self.db.commit()
                return result
            except (sqlite3.Error, OSError):
                raise ValueError("Local database unavailable. Check storage and retry.") from None
            except (TypeError, RecursionError, OverflowError):
                raise ValueError("Unsupported payload.") from None
            finally:
                if self.db.in_transaction:
                    self.db.rollback()

    def _execute(self, action: str, p: dict, book: _Book, now: int, stamp: str) -> dict:
        if action in ("status", "verify"):
            _keys(p)
            if action == "verify":
                return dict(verified=True, head=book.head, events=book.seq)
            return book.status()
        if action == "trials":
            _keys(p, "dataset")
            selected = p["dataset"]
            _check(type(selected) is str and (selected == "LAB-42" or re.fullmatch(r"equity-[0-9a-f]{64}",selected) or selected in book.datasets),
                   "Unknown experiment source.")
            ids = {selected}
            if selected in book.datasets:
                digest = book.datasets[selected]["rawSha256"]
                ids.update(d["id"] for d in book.datasets.values() if d["rawSha256"] == digest)
            counts = dict(runs=0, failures=0, reveals=0, stresses=0)
            for (body,) in self.db.execute("SELECT body FROM events WHERE kind='experiment'"):
                item = json.loads(body)
                if type(item.get("dataset")) is str and item["dataset"] in ids:
                    if item.get("type") == "reveal":
                        counts["reveals"] += 1
                    elif item.get("type") == "stress":
                        counts["stresses"] += 1
                    elif item.get("config"):
                        counts["runs"] += 1
                        counts["failures"] += int("failed" in item)
            return counts
        if action == "events":
            _keys(p)
            return {"events": [dict(seq=i, time=t, kind=k, data=json.loads(b), prev=v, hash=h)
                               for i, t, k, b, v, h in self.db.execute(
                               "SELECT seq,time,kind,body,prev,hash FROM events ORDER BY seq DESC LIMIT 200")]}
        if action == "forwardReport":
            _keys(p)
            return forward_lab.report(book.forecasts, now)
        if action in ("cpiStatus", "cpiLock"):
            import cpi_lab
            forecast = cpi_lab.release()["practice"]
            spec = forecast["entry"]
            if action == "cpiStatus":
                _keys(p)
                return dict(asOf=now, registered=spec["case"] in book.forecasts)
            _keys(p, "confirmed", "receipt")
            _check(p["confirmed"] is True and p["receipt"] == forecast["receipt"],
                   "Review the current BLS schedule and practice rules first.")
            _check(stamp[:10] >= forecast["reviewed"], "Check the local clock.")
            entry = dict(protocol=forward_lab.MARKER, step="lock", input=spec)
            return {"hash": _append(self.db, book, "prediction", entry, stamp)}
        if action == "forwardEntry":
            _keys(p, "step", "input")
            if isinstance(p["input"], dict) and p["input"].get("case") == forward_lab.CPI_CASE:
                _check(p["step"] != "lock", "Use the CPI lab to lock this case.")
                row = book.forecasts.get(forward_lab.CPI_CASE)
                if row and p["step"] == "resolve" and p["input"].get("outcome") != "void":
                    _check(now >= row["cutoff"] + 86400, "Wait for the scheduled CPI release.")
            entry = {"protocol": forward_lab.MARKER, **p}
            return {"hash": _append(self.db, book, "prediction", entry, stamp)}
        if action == "record":
            _keys(p, "kind", "data")
            _check(p["kind"] in NOTES and type(p["data"]) is dict and p["data"],
                   "Supply a note, experiment, decision or prediction with data.")
            _check(p["data"].get("protocol") != forward_lab.MARKER, "Use the forward lab.")
            _check(len(_encode(p["data"]).encode()) <= 65536, "Journal data exceeds 64 KiB.")
            return {"hash": _append(self.db, book, p["kind"], p["data"], stamp)}
        if action == "import":
            meta = _metadata(p, stamp)
            if meta["id"] not in book.datasets:
                self.db.execute("INSERT INTO datasets VALUES(?,?)", (meta["id"], p["raw"]))
                _append(self.db, book, "import", meta, stamp)
            return meta
        if action == "dataset":
            _keys(p, "id")
            _check(type(p["id"]) is str and p["id"] in book.datasets, "Unknown dataset.")
            raw = self.db.execute("SELECT raw FROM datasets WHERE id=?", (p["id"],)).fetchone()[0]
            return dict(meta=book.datasets[p["id"]], raw=raw, bars=_bars(raw))
        if action == "stop":
            _keys(p, "stopped")
            _check(type(p["stopped"]) is bool, "Provide a boolean stop state.")
            _append(self.db, book, action, p, stamp)
            return book.status()
        if action == "preview":
            terms = book.terms(p, stamp[:10])
            terms.update(asOf=stamp, expires=now + POLICY["ttl"])
            token = secrets.token_hex(32)
            pid = hashlib.sha256(self._session + token.encode()).hexdigest()
            _append(self.db, book, action, dict(terms, previewId=pid), stamp)
            return dict(terms, token=token)
        if action == "confirm":
            _keys(p, "token", "approved")
            _check(p["approved"] is True, "Explicit simulation approval required.")
            _check(not book.stopped, "Emergency stop is active.")
            quote = book.pending
            token = p["token"]
            _check(quote is not None and type(token) is str and
                   bool(re.fullmatch("[a-f0-9]{64}", token)) and secrets.compare_digest(
                       quote["previewId"], hashlib.sha256(self._session + token.encode()).hexdigest()),
                   "Preview missing, replaced or already used. Preview again.")
            _check(quote["asOf"] <= stamp and now < quote["expires"],
                   "Preview expired or clock changed. Preview again.")
            _append(self.db, book, "fill", {**quote, "approved": True}, stamp)
            return book.status()
        raise ValueError("Action unavailable in simulation.")


def _offline(source: Path, destination: Path | None,
             sha256: str | None, head: str | None) -> dict:
    try:
        db = _connect(source.resolve().as_uri() + "?mode=ro", readonly=True)
        try:
            db.execute("BEGIN")
            book = _replay(db, deep=True)
            digest = _file_digest(source)
            _check(sha256 is None or digest == sha256.lower(), "Backup SHA-256 mismatch.")
            _check(head is None or book.head == head.lower(), "Ledger head mismatch.")
            if destination is not None:
                return _copy(db, destination)
            return dict(name=source.name, verified=True, sha256=digest, events=book.seq,
                        head=book.head, price=book.price / 100)
        finally:
            db.close()
    except (sqlite3.Error, OSError):
        raise ValueError("Check the source file and choose an unused restore destination.") from None


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser(description="Verify or restore a stopped Oracle ledger.")
    commands = cli.add_subparsers(dest="operation", required=True)
    for command in ("verify", "restore"):
        parser = commands.add_parser(command)
        parser.add_argument("source", type=Path)
        if command == "restore":
            parser.add_argument("destination", type=Path)
        parser.add_argument("--sha256", required=command == "restore")
        parser.add_argument("--head")
    args = cli.parse_args()
    try:
        report = _offline(args.source, getattr(args, "destination", None), args.sha256, args.head)
    except ValueError as error:
        cli.error(str(error))
    print(json.dumps(report))
