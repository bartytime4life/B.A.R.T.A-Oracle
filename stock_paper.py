"""The managed account. Pretend money, one approval per order, no order route.

Records stay in their own local, append-only ledger, apart from the LAB desk and Kalshi paper
orders. Money is in whole cents. Everything shown is rebuilt from the records each time.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import secrets
import sqlite3
import threading
import time

from kalshi_paper import SCHEMA, ZERO, Blocked, _allow, _encode, _need, _receipt, _words
import stock_prices as market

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
MISSES = {"price": "The price moved past your limit.", "size": "Nothing was on offer at that moment."}
QUOTE = {"bid", "ask", "bidSize", "askSize", "time", "halted"}
MAX_SHARES = 100_000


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


def sale_fees(shares, amount) -> int:
    """What a broker passes on for a sale, each rounded up to a cent. Buying is free here.

    SEC: $20.60 per million dollars since April 4, 2026. FINRA: $0.000195 a share, at most $9.79.
    """
    return -(-amount * 2060 // 100_000_000) + min(979, -(-shares * 195 // 10_000))


def _whole(value, low=0) -> bool:
    return type(value) is int and value >= low


def _pay(shares, micros) -> int:
    """Shares times an amount per share, to the nearest cent."""
    return (shares * micros + 5_000) // 10_000


class _Book:
    """Everything is rebuilt from the records, and every record is checked again on the way."""

    def __init__(self):
        self.time, self.setup, self.started, self.stopped = 0, None, None, False
        self.past, self.denied = [], []
        self._clear(0)

    def _clear(self, cash):
        self.cash, self.realized, self.income, self.fees = cash, 0, 0, 0
        self.held = {}    # Fund to [shares, what they cost]
        self.moves = {}   # Fund to [day, shares after it], to work out who gets a dividend
        self.gone, self.used = set(), set()
        self.marks, self.orders = [], {}

    @property
    def quotes(self):
        return self.marks[-1]["quotes"] if self.marks else {}

    def value(self, fund) -> int:
        return self.held[fund][0] * self.quotes[fund]["bid"] if fund in self.held else 0

    def equity(self) -> int:
        """Cash plus what the shares would sell for at the last prices saved."""
        return self.cash + sum(map(self.value, self.held))

    def losses(self) -> dict:
        """Loss since the last prices saved before today, and since a week ago or the start."""
        start = self.setup["dollars"] * 100
        if not self.marks:
            return {"day": 0, "dayFrom": start, "week": 0, "weekFrom": start}
        today = date.fromisoformat(self.marks[-1]["day"])
        found = {}
        for name, days in (("day", 1), ("week", 7)):
            before = [m["equity"] for m in self.marks if (today - date.fromisoformat(m["day"])).days >= days]
            found[name + "From"] = before[-1] if before else start
            found[name] = max(0, found[name + "From"] - self.equity())
        return found

    def ready(self, buying):
        _allow(not self.stopped, "The account is stopped. Resume it before placing orders.")
        if not buying:
            return  # Selling lowers risk, so loss limits never block it.
        lost, start = self.losses(), self.setup["dollars"] * 100
        _allow(lost["day"] * 100 < lost["dayFrom"] * POLICY["dayLossPct"] or not lost["day"],
               "Daily loss limit reached. Buying is off until the next trading day.")
        _allow(lost["week"] * 100 < lost["weekFrom"] * POLICY["weekLossPct"] or not lost["week"],
               "Weekly loss limit reached. Buying is off until older losses pass seven days.")
        _allow((start - self.equity()) * 100 < start * self.setup["maxLossPct"],
               "The account has lost as much as you said you could accept. Buying is off.")

    def stress(self) -> int:
        """Loss if every fund held fell as far as POLICY assumes, times 100."""
        return sum(self.value(fund) * POLICY["falls"][fund] for fund in self.held)

    def room(self, fund, side, shares, price):
        """Every limit an order must pass, when it is written and again when it fills."""
        self.ready(side == "buy")
        _allow(fund not in self.gone, "This fund has closed.")
        if side == "sell":
            _allow(shares <= self.held.get(fund, [0])[0], "You cannot sell more shares than you hold.")
            return
        cost, equity, setup = shares * price, self.equity(), self.setup
        _allow(fund in setup["funds"], "Your setup does not allow this fund.")
        _allow(cost <= self.cash, "Not enough pretend cash. Borrowing is not available.")
        _allow(cost * 100 <= equity * POLICY["orderPct"],
               f"This order could cost more than {POLICY['orderPct']}% of the account.")
        _allow((self.cash - cost) * 100 >= equity * setup["reservePct"],
               f"This would leave less than your {setup['reservePct']}% cash reserve.")
        _allow(self.stress() + cost * POLICY["falls"][fund] <= equity * setup["maxLossPct"],
               f"In a very bad market this could lose more than the {setup['maxLossPct']}% you said you could accept.")

    def waiting(self, number, now):
        order = self.orders.get(number) if type(number) is int else None
        _need(order is not None and order["state"] == "waiting", "This order is no longer waiting.")
        _need(now < order["expires"], "This order expired. Write a new one.")
        return order

    def _cancel(self, note, fund=None):
        for order in self.orders.values():
            if order["state"] == "waiting" and fund in (None, order["fund"]):
                order.update(state="cancelled", note=note)

    def _move(self, fund, day, shares, cost):
        if shares:
            self.held[fund] = [shares, cost]
        else:
            self.held.pop(fund, None)
        self.moves.setdefault(fund, []).append([day, shares])

    def _action(self, a, day):
        fund, kind, when = a["fund"], a["kind"], a["day"]
        _need(fund in FUNDS and fund not in self.gone and (fund, kind, when) not in self.used)
        _need(date.fromisoformat(when).isoformat() == when <= day)
        self.used.add((fund, kind, when))
        # Only shares owned before the day it takes effect count.
        before = [shares for moved, shares in self.moves.get(fund, []) if moved < when]
        owned, (shares, cost) = before[-1] if before else 0, self.held.get(fund, [0, 0])
        if kind == "dividend":
            _need(set(a) == {"fund", "kind", "day", "micros"} and _whole(a["micros"], 1))
            paid = _pay(owned, a["micros"])
            self.cash += paid
            self.income += paid
            return
        _need(owned == shares, "A split or closure arrived after a later order. Review it before trading this fund.")
        if kind == "split":
            _need(set(a) == {"fund", "kind", "day", "new", "old"} and _whole(a["new"], 1) and _whole(a["old"], 1))
            whole, part = divmod(shares * a["new"], a["old"])
            paid = part * self.quotes[fund]["bid"] // a["old"]  # Part shares are paid in cash.
            self.cash += paid
            self.income += paid
            if shares:
                self.realized -= 0 if whole else cost
                self._move(fund, when, whole, cost)
            self._cancel("The fund split its shares. Write a new order.", fund)
        else:
            _need(kind == "closed" and set(a) == {"fund", "kind", "day", "micros"} and _whole(a["micros"]))
            paid = _pay(shares, a["micros"])
            self.cash += paid
            self.realized += paid - cost
            if shares:
                self._move(fund, when, 0, 0)
            self.gone.add(fund)
            self._cancel("The fund closed.", fund)

    def _mark(self, now, d):
        _need(set(d) == {"day", "quotes", "actions"} and date.fromisoformat(d["day"]).isoformat() == d["day"])
        _need(not self.marks or self.marks[-1]["day"] <= d["day"], "Prices arrived out of order. Try again.")
        closing = {a["fund"] for a in d["actions"] if a["kind"] == "closed"}
        _need(set(d["quotes"]) == set(FUNDS) - self.gone - closing)
        for q in d["quotes"].values():
            _need(set(q) == QUOTE and type(q["halted"]) is bool and 0 < q["time"] <= now + 5)
            _need(all(_whole(q[k]) for k in ("bidSize", "askSize")) and _whole(q["bid"], 1) and _whole(q["ask"], 1)
                  and q["bid"] <= q["ask"], "The price service sent prices that do not make sense.")
        # The first prices saved are the starting line for the account and everything compared with it.
        _need(all(self.marks and a["day"] > self.marks[0]["day"] for a in d["actions"]))
        self.marks.append({**d, "time": now, "equity": 0})
        for action in d["actions"]:
            self._action(action, d["day"])
        self.marks[-1]["equity"] = self.equity()

    def _fill(self, now, d):
        order = self.waiting(d["order"], now)
        _need(set(d) == {"order", "approved", "shares", "price", "fees"} and d["approved"] is True)
        fund, side, shares, price = order["fund"], order["side"], d["shares"], d["price"]
        quote, buying = self.quotes[fund], side == "buy"
        _need(price == quote["ask" if buying else "bid"] and not quote["halted"])
        _need(price <= order["limit"] if buying else price >= order["limit"])
        _need(_whole(shares, 1) and shares <= min(order["shares"], quote["askSize" if buying else "bidSize"]))
        self.room(fund, side, shares, price)
        amount = shares * price
        _need(d["fees"] == (0 if buying else sale_fees(shares, amount)))
        had, cost = self.held.get(fund, [0, 0])
        if buying:
            self.cash -= amount
            self._move(fund, self.marks[-1]["day"], had + shares, cost + amount)
        else:
            part = cost if shares == had else cost * shares // had
            self.cash += amount - d["fees"]
            self.realized += amount - d["fees"] - part
            self._move(fund, self.marks[-1]["day"], had - shares, cost - part)
        self.fees += d["fees"]
        order.update(state="filled", filled=shares, price=price, fees=d["fees"], approved=now)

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
            self._clear(d["dollars"] * 100)
        elif kind == "stop":
            _need(set(d) == {"stopped"} and type(d["stopped"]) is bool and self.setup is not None)
            self.stopped = d["stopped"]
            self._cancel("The account was stopped.")
        elif kind == "mark":
            _need(self.setup is not None)
            self._mark(now, d)
        elif kind == "order":
            _need(set(d) == {"fund", "side", "shares", "limit", "reason", "expires"})
            _need(d["fund"] in FUNDS and d["side"] in ("buy", "sell") and _whole(d["shares"], 1)
                  and d["shares"] <= MAX_SHARES and _whole(d["limit"], 1) and bool(self.marks))
            _words(d["reason"], "a reason", 500)
            _need(d["expires"] == market.next_close(now))
            self.room(d["fund"], d["side"], d["shares"], d["limit"])
            self.orders[seq] = {**d, "id": seq, "written": now, "state": "waiting"}
        elif kind == "reject":
            _need(set(d) == {"order"})
            self.waiting(d["order"], now)["state"] = "rejected"
        elif kind == "miss":
            _need(set(d) == {"order", "why"})
            self.waiting(d["order"], now).update(state="missed", note=MISSES[d["why"]])
        elif kind == "fill":
            self._fill(now, d)
        elif kind == "deny":
            _need(set(d) == {"reason"} and isinstance(d["reason"], str))
            self.denied.append({"time": now, **d})
        else:
            _need(False)
        if self.setup is not None:
            # Second calculation: every cent is the starting amount, a result or a dividend.
            _need(self.cash >= 0 and self.cash + sum(cost for _, cost in self.held.values())
                  == self.setup["dollars"] * 100 + self.realized + self.income)
        self.time = now

    def _limits(self) -> dict:
        blocked = ""
        try:
            self.ready(True)
        except Blocked as exc:
            blocked = str(exc)
        equity = self.equity()
        return {**self.losses(), "blocked": blocked, "order": equity * POLICY["orderPct"] // 100,
                "reserve": equity * self.setup["reservePct"] // 100, "stress": self.stress() // 100,
                "stressMost": equity * self.setup["maxLossPct"] // 100,
                "dayPct": POLICY["dayLossPct"], "weekPct": POLICY["weekLossPct"]}

    def status(self, now):
        rows = [{**o, "state": "expired" if o["state"] == "waiting" and now >= o["expires"] else o["state"]}
                for o in reversed(self.orders.values())]
        return {"now": now, "open": market.is_open(now), "quotes": self.quotes,
                "marked": self.marks[-1]["time"] if self.marks else None,
                "limits": self._limits() if self.setup else None,
                "positions": [{"fund": f, "shares": n, "cost": cost, "value": self.value(f)}
                              for f, (n, cost) in self.held.items()],
                "realized": self.realized, "income": self.income, "fees": self.fees,
                "waiting": [r for r in rows if r["state"] == "waiting"],
                "history": [r for r in rows if r["state"] != "waiting"][:200],
                "prices": POLICY["prices"], "choices": {"funds": FUNDS, "goals": GOALS},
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
              "managedBackup": set(), "managedCheck": set(), "managedReject": {"id"},
              "managedOrder": {"fund", "side", "shares", "limit", "reason"}, "managedApprove": {"id", "approved"}}
    ACTIONS = frozenset(FIELDS)

    def __init__(self, home, prices=None):
        self.prices = prices or market.Invented()
        _need(self.prices.id == POLICY["prices"] and not self.prices.real, "Real prices need their own ledger.")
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
            return self._show(book, now)

    def _read(self):
        with self._lock:
            return _replay(self._open())[0]

    def dispatch(self, action, payload):
        _need(set(payload) == self.FIELDS[action], "Invalid managed account request.")
        try:
            return getattr(self, "_" + action)(payload)
        except (sqlite3.Error, OSError):
            raise ValueError("The managed account ledger is unavailable. Check storage and try again.") from None

    def _show(self, book, now):
        return {**book.status(now), "real": self.prices.real, "names": self.prices.names}

    def _look(self, book, now) -> dict:
        """Current prices, plus every dividend, split or closure not yet in the ledger."""
        day, first = market.latest(now), book.marks[0]["day"] if book.marks else None
        actions = [] if first is None else [
            {"fund": fund, **a} for fund in FUNDS if fund not in book.gone
            for a in self.prices.actions(fund, date.fromisoformat(first), day)
            if (fund, a["kind"], a["day"]) not in book.used]
        actions.sort(key=lambda a: (a["day"], a["fund"], a["kind"]))
        closed = book.gone | {a["fund"] for a in actions if a["kind"] == "closed"}
        quotes = self.prices.quotes(now)
        return {"day": str(day), "actions": actions, "quotes": {f: quotes[f] for f in FUNDS if f not in closed}}

    def _managedStatus(self, _):
        return self._show(self._read(), _now())

    def _managedCheck(self, _):
        def make(book, now):
            _need(book.setup is not None, "Set up the account first.")
            yield "mark", self._look(book, now)
        return self._write(make)

    def _managedOrder(self, p):
        fund, side, shares, limit = p["fund"], p["side"], p["shares"], p["limit"]
        _need(isinstance(fund, str) and fund in FUNDS, "Choose a fund.")
        _need(side in ("buy", "sell"), "Choose buy or sell.")
        _need(_whole(shares, 1) and shares <= MAX_SHARES, "Enter 1 to 100,000 whole shares.")
        _need(_whole(limit, 1) and limit <= 10_000_000, "Enter a limit price in dollars and cents.")
        reason = _words(p["reason"], "a reason", 500)

        def make(book, now):
            _need(book.setup is not None, "Set up the account first.")
            yield "mark", self._look(book, now)
            yield "order", {"fund": fund, "side": side, "shares": shares, "limit": limit, "reason": reason,
                            "expires": market.next_close(now)}
        return self._write(make)

    def _managedReject(self, p):
        return self._write(lambda _book, _now: [("reject", {"order": p["id"]})])

    def _managedApprove(self, p):
        _need(p["approved"] is True, "Approve this order explicitly.")

        def make(book, now):
            book.waiting(p["id"], now)
            _need(market.is_open(now), "The market is closed. Approve this order between 9:30 AM and 4 PM New York time.")
            yield "mark", self._look(book, now)
            order = book.orders[p["id"]]
            if order["state"] != "waiting":
                return  # A split or closure cancelled it.
            quote, buying = book.quotes[order["fund"]], order["side"] == "buy"
            _need(not quote["halted"], "Trading in this fund is halted. Nothing was filled.")
            _need(now - quote["time"] <= market.FRESH, "The latest price is too old to use. Nothing was filled.")
            price, size = (quote["ask"], quote["askSize"]) if buying else (quote["bid"], quote["bidSize"])
            if price > order["limit"] if buying else price < order["limit"]:
                yield "miss", {"order": p["id"], "why": "price"}
                return
            shares = min(order["shares"], size)
            if not shares:
                yield "miss", {"order": p["id"], "why": "size"}
                return
            yield "fill", {"order": p["id"], "approved": True, "shares": shares, "price": price,
                           "fees": 0 if buying else sale_fees(shares, shares * price)}
        return self._write(make)

    def _managedSetup(self, p):
        setup = check_setup(p["setup"])
        _need(type(p["restart"]) is bool)

        def make(book, _now):
            _need(p["restart"] == (book.setup is not None),
                  "This account is already set up. Choose Start over to replace it.")
            yield "setup", setup
            yield "mark", self._look(book, _now)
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
