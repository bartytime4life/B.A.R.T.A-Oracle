"""Paper orders on real Kalshi contracts. Pretend money, one approval per order, no order route.

Prices come from Kalshi's public pages through KalshiReader. This module holds no key and
sends nothing except those reads. Records stay in their own local, append-only ledger.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time

import kalshi_score as score

CENT = 10_000            # Money is in microdollars.
START = 10_000 * 100 * CENT
DOLLAR = 10_000          # Contract prices are in $0.0001 units.
POLICY = {"version": 1, "startMicros": START, "orderPct": 5, "eventPct": 10, "totalPct": 50,
          "dayLossPct": 5, "weekLossPct": 10, "ticketSeconds": 86400}
MAX_COUNT = 10_000
ROUNDING = 600           # Most that per-level rounding can add across five levels.
ZERO = "0" * 64
SCHEMA = (
    "CREATE TABLE events(seq INTEGER PRIMARY KEY, time INTEGER NOT NULL, kind TEXT NOT NULL, "
    "body TEXT NOT NULL, prev TEXT NOT NULL, hash TEXT UNIQUE NOT NULL)",
    *(f"CREATE TRIGGER lock_events_{op} BEFORE {op} ON events "
      "BEGIN SELECT RAISE(ABORT,'append-only history'); END" for op in ("UPDATE", "DELETE")),
)
MISSES = {"price": "The price moved past your limit.",
          "fees": "Fees rose above the most you approved.",
          "rules": "Kalshi changed the contract rules.",
          "forecast": "The linked forecast is missing, changed or already resolved."}
MARKET = ("ticker", "event", "title", "label", "primary", "secondary", "close", "expected")


class Blocked(ValueError):
    """A limit or the stop button refused an order. The refusal is recorded."""


def _need(ok, message="Paper ledger verification failed. Use a verified backup."):
    if not ok:
        raise ValueError(message)


def _allow(ok, message):
    if not ok:
        raise Blocked(message)


def _encode(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _receipt(seq, stamp, kind, body, prev) -> str:
    return hashlib.sha256(_encode([seq, stamp, kind, body, prev]).encode()).hexdigest()


def _now() -> int:
    return int(time.time())


def _seconds(value: str) -> int:
    return int(datetime.fromisoformat(value).timestamp())


def _words(value, name, limit) -> str:
    _need(isinstance(value, str) and 0 < len(value.strip()) <= limit and "\0" not in value,
          f"Enter {name} of up to {limit} characters.")
    return value.strip()


def _link(d, now) -> None:
    """A forecast is linked as a copy: what it said, when it was locked and its fingerprint."""
    _need(set(d) == {"source", "case", "receipt", "locked", "chance", "about"})
    _need(d["source"] in ("weather", "journal") and re.fullmatch("[0-9a-f]{64}", d["receipt"]) is not None)
    _words(d["case"], "a forecast", 64)
    _words(d["about"], "a forecast description", 200)
    _need(type(d["locked"]) is int and d["locked"] < now, "Link only a forecast locked before this order.")
    _need(type(d["chance"]) is int and 0 <= d["chance"] <= DOLLAR)


def charge(levels, count, multiplier) -> dict:
    """Taker cost of `count` whole contracts. Mirrors ContractMath.sweep in the browser."""
    left, cost, paid, pool, used = count * 100, 0, 0, 0, []
    for price, size in levels:
        n = min(left, size)
        amount = price * n
        raw = 7 * multiplier * n * price * (DOLLAR - price)
        fee = (raw + 99_999_999) // 100_000_000
        extra = -(amount + fee) % 100
        pool += extra
        rebate = min(pool, fee + extra) // 100 * 100
        pool -= rebate
        cost += amount
        paid += amount + fee + extra - rebate
        used.append([price, n])
        left -= n
        if not left:
            break
    _need(left == 0 and count > 0)
    return {"levels": used, "cost": cost, "fees": paid - cost, "paid": paid}


def offers(book, side) -> list:
    """Asking prices for one side, best first, as [price, hundredths of a contract]."""
    return [[DOLLAR - price, int(Decimal(size) * 100)] for price, size in book["no" if side == "yes" else "yes"]]


class _Book:
    """Everything is rebuilt from the records, and every record is checked again on the way."""

    def __init__(self):
        self.cash, self.stopped, self.time = START, False, 0
        self.tickets, self.positions, self.settled = {}, {}, []
        self.denied, self.rules, self.locks = [], {}, 0
        self.skips = []

    @property
    def invested(self):
        return sum(p["paid"] for p in self.positions.values())

    def loss(self, now, days):
        """Net settled loss over today, or over the last seven UTC days including today."""
        first = now // 86400 - days + 1
        return max(0, -sum(s["net"] for s in self.settled if s["time"] // 86400 >= first))

    def ready(self, now):
        _allow(not self.stopped, "Paper trading is stopped. Resume it before placing orders.")
        _allow(self.loss(now, 1) < START * POLICY["dayLossPct"] // 100,
               "Daily loss limit reached. New paper orders are off until tomorrow, UTC.")
        _allow(self.loss(now, 7) < START * POLICY["weekLossPct"] // 100,
               "Weekly loss limit reached. New paper orders are off until older losses pass seven days.")

    def room(self, ticket, amount, now):
        self.ready(now)
        equity, market = self.cash + self.invested, ticket["market"]
        held = self.positions.get(market["ticker"])
        _allow(held is None or held["side"] == ticket["side"],
               "You hold the other side of this contract. Oracle cannot close positions early yet.")
        same = sum(p["paid"] for p in self.positions.values() if p["event"] == market["event"])
        _allow(amount * 100 <= equity * POLICY["orderPct"],
               f"This order could cost more than {POLICY['orderPct']}% of the paper account.")
        _allow((same + amount) * 100 <= equity * POLICY["eventPct"],
               f"This would put more than {POLICY['eventPct']}% of the paper account on one event.")
        _allow((self.invested + amount) * 100 <= equity * POLICY["totalPct"],
               f"This would put more than {POLICY['totalPct']}% of the paper account at risk.")
        _allow(amount <= self.cash, "Not enough paper cash.")

    def looked(self, strategy, event):
        """The order or skip already recorded for this event under the current rules, if any."""
        name = score.key(strategy)
        start = self.rules[name]["seq"] if name in self.rules else 0
        rows = [t for t in self.tickets.values() if t["market"]["event"] == event and t["id"] > start]
        rows += [s for s in self.skips if s["event"] == event and s["seq"] > start]
        return next((r for r in rows if score.key(r["strategy"]) == name), None)

    def waiting(self, number, now):
        ticket = self.tickets.get(number) if type(number) is int else None
        _need(ticket is not None and ticket["state"] == "waiting", "This order is no longer waiting.")
        _need(now < ticket["expires"], "This order expired. Write a new one.")
        return ticket

    def apply(self, seq, now, kind, d):
        _need(now >= self.time, "The computer clock moved backwards. Check the system clock.")
        if kind == "init":
            _need(seq == 1 and d == POLICY)
        elif kind == "ticket":
            # Orders written before forecast links existed have no "forecast" entry.
            _need(set(d) - {"forecast"} == {"market", "side", "count", "limit", "reason", "strategy", "chance",
                                            "multiplier", "maxCost", "expires", "seen"})
            if d.get("forecast") is not None:
                _link(d["forecast"], now)
            _need(set(d["market"]) == set(MARKET) and d["side"] in ("yes", "no"))
            _need(type(d["count"]) is int and 1 <= d["count"] <= MAX_COUNT)
            _need(type(d["limit"]) is int and 0 < d["limit"] < DOLLAR)
            _need(d["maxCost"] == charge([[d["limit"], d["count"] * 100]], d["count"],
                                         d["multiplier"])["paid"] + ROUNDING)
            _need(d["expires"] == min(now + POLICY["ticketSeconds"], _seconds(d["market"]["close"])) > now,
                  "This contract is about to close.")
            self.room(d, d["maxCost"], now)
            self.tickets[seq] = {**d, "id": seq, "created": now, "state": "waiting"}
        elif kind == "reject":
            self.waiting(d["ticket"], now)["state"] = "rejected"
        elif kind == "miss":
            ticket = self.waiting(d["ticket"], now)
            ticket.update(state="missed", note=MISSES[d["reason"]])
        elif kind == "fill":
            ticket = self.waiting(d["ticket"], now)
            _need(d["approved"] is True and set(d) == {
                "ticket", "approved", "count", "levels", "multiplier", "cost", "fees", "paid", "seen"})
            _need(0 < d["count"] <= ticket["count"] and d["paid"] <= ticket["maxCost"])
            _need(all(price <= ticket["limit"] for price, _ in d["levels"]))
            _need({k: d[k] for k in ("levels", "cost", "fees", "paid")}
                  == charge(d["levels"], d["count"], d["multiplier"]))
            self.room(ticket, d["paid"], now)
            market = ticket["market"]
            held = self.positions.setdefault(market["ticker"], {
                "ticker": market["ticker"], "event": market["event"], "label": market["label"],
                "title": market["title"], "close": market["close"], "expected": market["expected"],
                "side": ticket["side"], "count": 0, "paid": 0, "fees": 0, "tickets": []})
            for key in ("count", "paid", "fees"):
                held[key] += d[key]
            held["tickets"].append(ticket["id"])
            self.cash -= d["paid"]
            ticket.update(state="filled", filled=d["count"], paid=d["paid"], fees=d["fees"], approved=now)
        elif kind == "settle":
            _need(type(d["value"]) is int and 0 <= d["value"] <= DOLLAR)
            held = self.positions.pop(d["ticker"])
            each = d["value"] if held["side"] == "yes" else DOLLAR - d["value"]
            payout = held["count"] * each * 100
            self.cash += payout
            self.settled.append({**held, "time": now, "payout": payout, "net": payout - held["paid"]})
            for number in held["tickets"]:
                ticket = self.tickets[number]
                got = ticket["filled"] * each * 100
                ticket.update(state="settled", payout=got, net=got - ticket["paid"], settledSeq=seq)
        elif kind == "stop":
            _need(type(d["stopped"]) is bool)
            self.stopped = d["stopped"]
            for ticket in self.tickets.values():
                if ticket["state"] == "waiting":
                    ticket.update(state="stopped", note="Paper trading was stopped.")
        elif kind == "rules":
            _need(set(d) == {"strategy", "rules", "proof"} and score.valid(d["proof"]))
            _words(d["strategy"], "a strategy name", 60)
            _words(d["rules"], "the rules", 2000)
            self.rules[score.key(d["strategy"])] = {**d, "seq": seq, "time": now}
            self.locks += 1
        elif kind == "skip":
            _need(set(d) == {"strategy", "event", "why"})
            for name, limit in (("strategy", 60), ("event", 160), ("why", 300)):
                _words(d[name], "a " + name, limit)
            _need(not self.looked(d["strategy"], d["event"]), "This day already has its one look.")
            self.skips.append({**d, "seq": seq, "time": now})
        elif kind == "deny":
            self.denied.append({"time": now, "ticker": d["ticker"], "reason": d["reason"]})
        else:
            _need(False)
        # Second calculation: cash must follow from the orders alone.
        _need(self.cash == START + sum(s["net"] for s in self.settled) - self.invested and self.cash >= 0)
        self.time = now

    def rule(self, now):
        """Where the New York high rule stands today. None where New York time is unavailable."""
        import nyc_high
        try:
            today = nyc_high.when(now)
        except (ValueError, KeyError, OSError):
            return None
        name = score.key(nyc_high.STRATEGY)
        done = self.looked(nyc_high.STRATEGY, today["event"])
        lock = self.rules.get(name)
        return {**today, "state": "done" if done else today["state"], "strategy": nyc_high.STRATEGY,
                "locked": None if lock is None else lock["time"], "why": (done or {}).get("why", ""),
                "skipped": sum(score.key(s["strategy"]) == name for s in self.skips)}

    def status(self, now):
        equity = self.cash + self.invested
        rows = []
        for ticket in reversed(self.tickets.values()):
            state = "expired" if ticket["state"] == "waiting" and now >= ticket["expires"] else ticket["state"]
            rows.append({**ticket, "state": state})
        blocked = ""
        try:
            self.ready(now)
        except Blocked as exc:
            blocked = str(exc)
        return {
            "now": now, "start": START, "cash": self.cash, "invested": self.invested, "equity": equity,
            "net": sum(s["net"] for s in self.settled), "stopped": self.stopped, "blocked": blocked,
            "limits": {"order": equity * POLICY["orderPct"] // 100, "event": equity * POLICY["eventPct"] // 100,
                       "total": equity * POLICY["totalPct"] // 100,
                       "day": START * POLICY["dayLossPct"] // 100, "week": START * POLICY["weekLossPct"] // 100,
                       "dayUsed": self.loss(now, 1), "weekUsed": self.loss(now, 7)},
            "waiting": [r for r in rows if r["state"] == "waiting"],
            "positions": sorted(({**p, "orders": [self.tickets[n] for n in p["tickets"]]}
                                 for p in self.positions.values()), key=lambda p: (p["close"], p["ticker"])),
            "history": [r for r in rows if r["state"] not in ("waiting", "filled")][:200],
            "denied": self.denied[:-21:-1],
            "skips": self.skips[:-51:-1], "rule": self.rule(now),
            "scoreboard": score.scoreboard(rows[::-1], self.rules, self.locks, START), "proof": score.PROOF,
        }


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
        raise ValueError("The paper order ledger did not pass its checks. Use a verified backup.") from None


class PaperOrders:
    """One operator, one ledger. Nothing here can reach an account."""
    ACTIONS = frozenset({"paperStatus", "paperTicket", "paperApprove", "paperReject", "paperStop",
                         "paperSettle", "paperBackup", "paperRules", "paperForecasts", "paperRule"})

    def __init__(self, home, reader, forecasts=None):
        self.path = Path(home) / "kalshi-paper.sqlite3"
        self._forecasts = forecasts
        self._reader = reader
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
        _need(not self._closed, "The paper order ledger is closed.")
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
        db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",
                   (seq + 1, now, kind, body, head, _receipt(seq + 1, now, kind, body, head)))

    def _write(self, kind, make, ticker=""):
        """Decide and save inside one transaction. `make` sees the ledger as it is now."""
        with self._lock:
            db = self._open()
            now = _now()
            db.execute("BEGIN IMMEDIATE")
            try:
                book, seq, head = _replay(db)
                try:
                    kind, data = make(book, now) if kind is None else (kind, make(book, now))
                    self._append(db, book, seq, head, kind, data, now)
                except Blocked as exc:
                    book, seq, head = _replay(db)
                    self._append(db, book, seq, head, "deny", {"ticker": ticker, "reason": str(exc)}, now)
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
        fields = {"paperStatus": set(), "paperRule": {"optIn"}, "paperForecasts": {"event"}, "paperBackup": set(),
                  "paperReject": {"id"},
                  "paperStop": {"stopped"}, "paperApprove": {"id", "approved", "optIn"},
                  "paperSettle": {"ticker", "optIn"}, "paperRules": {"strategy", "rules"},
                  "paperTicket": {"ticker", "side", "count", "limit", "reason", "strategy", "chance",
                                  "forecast", "optIn"}}
        _need(action in fields and set(payload) == fields[action], "Invalid paper order request.")
        _need("optIn" not in payload or payload["optIn"] is True, "Explicit Kalshi request required.")
        try:
            return getattr(self, "_" + action)(payload)
        except (sqlite3.Error, OSError):
            raise ValueError("The paper order ledger is unavailable. Check storage and try again.") from None

    def _paperStatus(self, _):
        return self._read().status(_now())

    def _paperTicket(self, p, instead=None):
        """`instead` sees the ledger at the moment of writing and may return a skip to save in place of the order."""
        side, count, limit, chance = p["side"], p["count"], p["limit"], p["chance"]
        _need(side in ("yes", "no"), "Choose Yes or No.")
        _need(type(count) is int and 1 <= count <= MAX_COUNT, "Enter 1 to 10,000 whole contracts.")
        _need(type(limit) is int and 0 < limit < DOLLAR, "Enter a limit price between 0¢ and 100¢.")
        _need(chance is None or type(chance) is int and 0 <= chance <= DOLLAR,
              "Enter a chance from 0 to 100%, or leave it empty.")
        reason, strategy = _words(p["reason"], "a reason", 500), _words(p["strategy"], "a strategy name", 60)
        picked = p["forecast"]
        _need(picked is None or isinstance(picked, dict) and set(picked) == {"source", "case"}
              and all(isinstance(v, str) for v in picked.values()), "Choose a listed forecast.")
        _need(picked is None or self._forecasts is not None, "Forecasts are not available here.")
        self._read()  # A damaged ledger is reported before anything is sent to Kalshi.
        q = self._reader.quote(p["ticker"])
        market = q["market"]
        _need(market["primary"].strip(), "Kalshi returned no settlement rules for this contract.")

        link = None if picked is None else self._forecasts.find(picked["source"], picked["case"], market, _now())

        def make(book, now):
            skip = instead(book, now) if instead else None
            if skip:
                return "skip", skip
            return "ticket", {"forecast": link, "market": {k: market[k] for k in MARKET}, "side": side, "count": count, "limit": limit,
                    "reason": reason, "strategy": strategy, "chance": chance, "multiplier": q["multiplier"],
                    "maxCost": charge([[limit, count * 100]], count, q["multiplier"])["paid"] + ROUNDING,
                    "expires": min(now + POLICY["ticketSeconds"], _seconds(market["close"])),
                    "seen": self._seen(q)}
        return self._write(None, make, market["ticker"])

    @staticmethod
    def _seen(q):
        yes, no = q["book"]["yes"], q["book"]["no"]
        return {"bid": yes[0][0] if yes else None, "ask": DOLLAR - no[0][0] if no else None,
                "received": q["book"]["received"]}

    def _paperApprove(self, p):
        _need(p["approved"] is True, "Approve this order explicitly.")
        ticket = self._read().waiting(p["id"], _now())
        q = self._reader.quote(ticket["market"]["ticker"])
        intact = self._intact(ticket.get("forecast"), q["market"])

        def make(book, now):
            # The order can be stopped, rejected or filled while Kalshi answers, so check it again.
            current = book.waiting(p["id"], now)
            book.ready(now)
            _need(now < _seconds(q["market"]["close"]), "This contract has closed.")

            def miss(reason):
                return "miss", {"ticket": p["id"], "reason": reason}
            if any(q["market"][k] != current["market"][k] for k in ("event", "primary", "secondary")):
                return miss("rules")
            if not intact:
                return miss("forecast")
            levels = [x for x in offers(q["book"], current["side"]) if x[0] <= current["limit"]]
            count = min(current["count"], sum(size for _, size in levels) // 100)
            if not count:
                return miss("price")
            bill = charge(levels, count, q["multiplier"])
            if bill["paid"] > current["maxCost"]:
                return miss("fees")
            return "fill", {"ticket": p["id"], "approved": True, "count": count,
                            "multiplier": q["multiplier"], "seen": self._seen(q), **bill}
        result = self._write(None, make, ticket["market"]["ticker"])
        done = self._read().tickets[p["id"]]
        return {**result, "filledNow": done.get("filled", 0)}

    def _intact(self, link, market) -> bool:
        if link is None:
            return True
        try:
            return self._forecasts.find(link["source"], link["case"], market, _now()) == link
        except (ValueError, AttributeError):
            return False

    def _paperForecasts(self, p):
        _need(isinstance(p["event"], str) and len(p["event"]) <= 160, "Choose a contract first.")
        return {"forecasts": [] if self._forecasts is None else self._forecasts.options(p["event"], _now())}

    def _paperRule(self, _):
        """Apply the fixed New York high rule once: one waiting order, or one recorded skip."""
        import nyc_high
        now = _now()
        book = self._read()
        today = book.rule(now)
        _need(today is not None, "New York time is unavailable on this computer.")
        _need(today["state"] != "done", "Today's look at the New York high is already recorded.")
        _need(today["state"] != "early", "The afternoon forecast locks between 2 and 6 PM New York time.")

        def note(why):
            return {"strategy": nyc_high.STRATEGY, "event": today["event"], "why": why}

        def skip(why):
            return self._write("skip", lambda _book, _now: note(why))

        def recheck(book, now):
            # Another window may have written today's look, or 8 PM may have passed, while Kalshi answered.
            _need(not book.looked(nyc_high.STRATEGY, today["event"]),
                  "Today's look at the New York high is already recorded.")
            current = nyc_high.when(now)
            if (current["event"], current["state"]) != (today["event"], "open"):
                return note("Prices arrived after 8 PM New York time.")
        if today["state"] == "late":
            return skip("Not looked at before 8 PM New York time.")
        _need(self._forecasts is not None, "Forecasts are not available here.")
        case = self._forecasts.weather_case(today["case"])
        if case is None:
            _need(today["forecastOver"], "The afternoon forecast has not locked yet. Try again later.")
            return skip("The afternoon forecast is missing.")
        try:
            book.ready(now)
        except Blocked as exc:
            return skip(str(exc))
        listed = self._reader.series("KXHIGHNY")
        _need(not listed["partial"], "Kalshi's list was incomplete. Try again.")
        contracts = [m for m in listed["markets"] if m["event"] == today["event"]]
        if not contracts:
            return skip("No open contracts for that day.")
        found = nyc_high.decide(case["high"], contracts, listed["multiplier"])
        order = found["order"]
        if order is None:
            return skip(found["why"])
        try:
            return self._paperTicket({
                "ticker": order["ticker"], "side": order["side"], "count": order["count"], "limit": order["limit"],
                "strategy": nyc_high.STRATEGY, "chance": None, "optIn": True,
                "forecast": {"source": "weather", "case": today["case"]},
                "reason": f"{nyc_high.VERSION}: lowest chance {order['chance']:.1%}, "
                          f"edge {order['edge'] / 100:.1f} cents after fees, forecast high {case['high']}°F."}, recheck)
        except Blocked as exc:
            return skip(str(exc))

    def _paperReject(self, p):
        return self._write("reject", lambda _book, _now: {"ticket": p["id"]})

    def _paperStop(self, p):
        _need(type(p["stopped"]) is bool, "Choose stop or resume.")
        return self._write("stop", lambda _book, _now: {"stopped": p["stopped"]})

    def _paperRules(self, p):
        strategy, rules = _words(p["strategy"], "a strategy name", 60), _words(p["rules"], "the rules", 2000)
        return self._write("rules", lambda _book, _now: {"strategy": strategy, "rules": rules,
                                                         "proof": dict(score.PROOF)})

    def _paperSettle(self, p):
        _need(isinstance(p["ticker"], str) and p["ticker"] in self._read().positions,
              "You hold no paper position in this contract.")
        found = self._reader.result(p["ticker"])
        if found["value"] is None:
            return {**self._read().status(_now()), "pending": found["status"]}

        def make(book, _now):
            _need(p["ticker"] in book.positions, "This position is already settled.")
            return {"ticker": p["ticker"], "value": found["value"]}
        return self._write("settle", make)

    def _paperBackup(self, _):
        with self._lock:
            db = self._open()
            _, count, head = _replay(db)
            folder = self.path.parent / "backups"
            folder.mkdir(mode=0o700, exist_ok=True)
            stamp = datetime.fromtimestamp(_now(), timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            path = folder / f"Kalshi-paper-{stamp}-{secrets.token_hex(4)}.sqlite3"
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
