"""The managed account. Pretend money, one approval per order, no order route.

Records stay in their own local, append-only ledger, apart from the LAB desk and Kalshi paper
orders. Money is in whole cents. Everything shown is rebuilt from the records each time.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time

from kalshi_paper import SCHEMA, ZERO, Blocked, _allow, _encode, _need, _receipt, _words
import ai_test
import analyst
import baseline
from holdings import Holdings, sale_fees, whole as _whole
import planner
import stock_evidence
from stock_forecasts import Forecasts, rules
import stock_job
import stock_second
import stock_prices as market

FILES = {False: "stock-practice.sqlite3", True: "stock-real-prices.sqlite3"}  # Real prices or not
# Saved with the first record. "falls" is how far Oracle assumes each fund could drop in a very bad
# market, in percent. It is Oracle's own round number, not a forecast.
POLICY = {"version": 1, "prices": "invented-1", "orderPct": 25, "dayLossPct": 5, "weekLossPct": 10,
          "falls": {"us": 55, "world": 60, "bonds": 20}}


def policy(feed) -> dict:
    """The first record of a ledger. It ties the file to one price service and its funds."""
    return {**POLICY, "prices": feed.id, "names": feed.names} if feed.real else POLICY


FUNDS = {"us": "US large companies", "world": "Companies outside the US", "bonds": "US bonds"}
GOALS = {"grow": "Growth", "balance": "Balanced", "protect": "Safety first"}
RANGES = {"dollars": (1_000, 1_000_000, "an amount from $1,000 to $1,000,000, in whole dollars"),
          "years": (1, 40, "1 to 40 years"),
          "maxLossPct": (5, 60, "a largest acceptable loss from 5% to 60%"),
          "reservePct": (1, 90, "a cash reserve from 1% to 90%")}
MISSES = {"price": "The price moved past your limit.", "size": "Nothing was on offer at that moment."}
QUOTE = {"bid", "ask", "bidSize", "askSize", "time", "halted"}
MAX_SHARES = 100_000
PLAN_AGE = 600  # Seconds a plan can be turned into orders
COPIES = 20             # Automatic copies kept. Each one holds the whole record since the first day.
COPY_AFTER = 6 * 3600   # Seconds between automatic copies, so an evening copy has the day's decisions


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


class _Book(Holdings):
    """Everything is rebuilt from the records, and every record is checked again on the way."""

    def __init__(self, rules):
        self.rules = rules
        self.time, self.setup, self.started, self.stopped = 0, None, None, False
        self.past, self.denied = [], []
        self.live = False  # True once the saved records are read, so new ones are being written.
        self.forecasts = Forecasts(POLICY["falls"])  # Kept across Start over, so a bad record cannot be cleared.
        self.ai = False  # Off until the owner turns it on. Kept across Start over too.
        # With real prices the AI is asked on fixed days only, so nobody can pick the good ones.
        self.weekly = "names" in rules
        self.turn, self.missed = None, []  # The next day to ask, once the first test is locked
        self.tests = []  # Every test ever locked. None can be edited or removed.
        self.job = stock_job.Runs()  # The weekly work. Off until the owner turns it on.
        self.plans = {}  # What each order was based on, as it was then
        self.exchanges = {}  # Exact AI requests and returned reply text; old forecasts need not have one.
        self._clear(0)

    def _clear(self, cash):
        Holdings.__init__(self, cash)
        self.marks, self.orders = [], {}

    @property
    def quotes(self):
        return self.marks[-1]["quotes"] if self.marks else {}

    def value(self, fund) -> int:
        return self.held[fund][0] * self.quotes[fund]["bid"] if fund in self.held else 0

    def equity(self) -> int:
        """Cash plus what the shares would sell for at the last prices saved."""
        return self.worth(self.quotes)

    def losses(self) -> dict:
        """Loss since the last prices saved before today, and since a week ago or the start."""
        start = self.setup["dollars"] * 100
        if not self.marks:
            return {"day": 0, "dayFrom": start, "week": 0, "weekFrom": start, "dayHit": False}
        today = date.fromisoformat(self.marks[-1]["day"])
        found = {}
        for name, days in (("day", 1), ("week", 7)):
            before = [m["equity"] for m in self.marks if (today - date.fromisoformat(m["day"])).days >= days]
            found[name + "From"] = before[-1] if before else start
            found[name] = max(0, found[name + "From"] - self.equity())
        # Once reached, the daily limit holds for the session, even if prices recover.
        found["dayHit"] = any((found["dayFrom"] - m["equity"]) * 100 >= found["dayFrom"] * POLICY["dayLossPct"]
                              for m in self.marks if m["day"] == self.marks[-1]["day"])
        return found

    def ready(self, buying):
        _allow(not self.stopped, "The account is stopped. Resume it before placing orders.")
        if not buying:
            return  # Selling lowers risk, so loss limits never block it.
        if not self.live:
            return  # A saved purchase met the loss limits of its day. A later, stricter rule must not void it.
        lost, start = self.losses(), self.setup["dollars"] * 100
        _allow(not lost["dayHit"],
               "Daily loss limit reached. Buying is off until the next trading day.")
        _allow(lost["week"] * 100 < lost["weekFrom"] * POLICY["weekLossPct"] or not lost["week"],
               "Weekly loss limit reached. Buying is off while the loss over seven days stays this large.")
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

    def _cancel(self, note, fund=None, now=0):
        for order in self.orders.values():
            if order["state"] == "waiting" and now < order["expires"] and fund in (None, order["fund"]):
                order.update(state="cancelled", note=note)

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
            _need(action["fund"] in FUNDS and action["day"] <= d["day"])
            self.act(action, d["quotes"])
            if action["kind"] == "split":
                self._cancel("The fund split its shares. Write a new order.", action["fund"])
            elif action["kind"] == "closed":
                self._cancel("The fund closed.", action["fund"])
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
        _need(d["fees"] == (0 if buying else sale_fees(shares, amount, self.marks[-1]["day"])))
        self.trade(fund, side, shares, price, self.marks[-1]["day"])
        self.marks[-1]["equity"] = self.equity()  # So comparisons and loss limits include the cost of this trade.
        order.update(state="filled", filled=shares, price=price, fees=d["fees"], approved=now)

    def apply(self, seq, now, kind, d):
        _need(now >= self.time, "The computer clock moved backwards. Check the system clock.")
        self.pass_weeks(now)
        if kind == "init":
            _need(seq == 1 and d == self.rules)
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
            self._cancel("The account was stopped.", now=now)
        elif kind == "ai":
            _need(set(d) == {"on"} and type(d["on"]) is bool)
            self.ai = d["on"]
        elif kind == "job":
            _need(self.weekly and self.setup is not None and set(d) == {"on"} and type(d["on"]) is bool)
            self.job.switch(d["on"], now)
        elif kind == "run":
            _need(self.job.on and not self.stopped and self.setup is not None and stock_job.ready(now)
                  and d == {"day": str(market.latest(now))} and not self.job.done(d["day"]), "This day's work is already done.")
            self.job.begin(seq, now, d["day"])
        elif kind == "ran":
            _need(set(d) == {"run", "state", "steps", "plan"} and d["state"] in stock_job.STATES
                  and self.job.rows[d["run"]]["state"] == "running" and (d["plan"] is None or d["plan"] in self.plans))
            for step, result, words in d["steps"]:
                _need(step in stock_job.STEPS and result in stock_job.RESULTS and type(words) is str and len(words) <= 500)
            self.job.end(now, d)
        elif kind == "plan":
            _need(set(d) == planner.FIELDS | {"run", "quotes"} and set(d["quotes"]) <= set(FUNDS) and bool(self.marks) and self.marks[-1]["time"] == now)
            _need(d["run"] is None or d["run"] in self.job.rows and self.job.rows[d["run"]]["state"] == "running")
            _need(all(row["fund"] in FUNDS and (row["forecast"] is None or row["forecast"] in self.forecasts.rows)
                      for row in d["lines"]))
            self.plans[seq] = {**d, "id": seq, "time": now}
        elif kind == "lock":
            _need(self.weekly and set(d) == {*ai_test.terms(1, {}, 0)} and set(d["by"]) == {"model", "digest", "rules", "prices"})
            _need(d["tries"] == len(self.tests) + 1 and _whole(d["periods"], 20) and 50 <= d["sure"] < 100)
            _need(self.lockable(d["by"], now), "This test is already locked and still running.")
            self.tests.append({**d, "id": seq, "time": now})
            self.turn = self.turn or market.next_weekly(now)
        elif kind == "mark":
            _need(self.setup is not None)
            self._mark(now, d)
        elif kind == "order":
            _need(set(d) - {"plan"} == {"fund", "side", "shares", "limit", "reason", "expires"})
            if "plan" in d:  # The forecast behind it, if any. It says where the order came from, not that it passed.
                p = d["plan"]
                _need({"forecast"} <= set(p) <= {"forecast", "saved", "after"})
                _need(p["forecast"] is None or p["forecast"] in self.forecasts.rows)
                _need("saved" not in p or p["saved"] in self.plans)
                _need("after" not in p or self.orders[p["after"]]["state"] == "missed")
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
        elif kind == "forecast":
            _need(self.setup is not None and not self.stopped and bool(self.marks) and self.marks[-1]["time"] == now)
            _need(d["fund"] in self.setup["funds"] and d["fund"] in self.quotes and market.is_open(now))
            same = d["by"]["prices"] == self.rules["prices"]
            if self.live:
                self.tested(d["by"])
            self.forecasts.add(seq, now, self.marks[-1]["day"], self.quotes[d["fund"]] if same else None, d, self.setup)
        elif kind == "outcome":
            self.forecasts.settle(d)
        elif kind == "exchange":
            _need(set(d) == {"forecast", "request", "raw"} and type(d["forecast"]) is int)
            f = self.forecasts.rows.get(d["forecast"])
            _need(f is not None and seq == f["id"] + 1 and now == f["asked"] and f["id"] not in self.exchanges)
            q = d["request"]
            _need(type(q) is dict and set(q) == {"model", "system", "prompt", "format", "stream", "think", "keep_alive", "options"})
            _need(q["model"] == f["by"]["model"] and type(q["system"]) is str and type(q["prompt"]) is str
                  and type(q["format"]) is dict and type(q["options"]) is dict and q["stream"] is False and q["think"] is False)
            prompt = json.loads(q["prompt"])
            _need(set(prompt) == {"fund", "tradingDays", "usualRatePercent", "evidence"}
                  and prompt["evidence"] == f["evidence"] and prompt["usualRatePercent"] == f["usual"])
            _need(type(d["raw"]) is str)
            self.exchanges[f["id"]] = {"request": q, "raw": d["raw"]}
        elif kind == "deny":
            _need(set(d) == {"reason"} and isinstance(d["reason"], str))
            self.denied.append({"time": now, **d})
        else:
            _need(False)
        if self.setup is not None:
            # Second calculation: every cent is the starting amount, a result or a dividend.
            self.check(self.setup["dollars"] * 100)
        self.time = now

    def pass_weeks(self, now):
        """Note every asking day that closed without a question. The setup of that time still applies here."""
        self.job.pass_weeks(now, self.stopped)
        while self.turn and market.stamp(self.turn, market.closing(self.turn)) <= now:
            funds = self.setup["funds"] if self.setup else []
            left = [f for f in funds if f not in self.gone and not self.forecasts.asked(f, str(self.turn))]
            if left:
                self.missed.append({"day": str(self.turn), "funds": left})
            self.turn = market.weekly(self.turn + timedelta(days=7))

    def trials(self, now) -> list:
        """Every locked test and where it stands, newest first."""
        rows, ends = list(self.forecasts.rows.values()), [t["id"] for t in self.tests[1:]] + [None]
        return [ai_test.progress(t, rows, POLICY["falls"], market.next_weekly(now), end)
                for t, end in list(zip(self.tests, ends))[::-1]]

    def lockable(self, by, now) -> bool:
        """A test can be locked once per version of the AI, and again only after the last one has ended."""
        return not self.tests or self.tests[-1]["by"] != by or self.trials(now)[0]["state"] != "running"

    def tested(self, by):
        """Real prices are only for the version of the AI whose test is locked."""
        if self.weekly:
            _need(self.tests, "Lock the AI's test first.")
            _need(self.tests[-1]["by"] == by, "The AI model or Oracle's rules changed after the test was locked. "
                  "Lock a new test for this version. Nothing was saved.")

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
        self.pass_weeks(now)
        used = {o["plan"]["saved"] for o in list(self.orders.values())[-60:] if "saved" in o.get("plan", {})}
        used |= {r["plan"] for r in list(self.job.rows.values())[-100:]}
        forecasts = self.forecasts.status({row["forecast"] for n in used & set(self.plans) for row in self.plans[n]["lines"]})
        today, following = market.latest(now), market.next_weekly(now)
        due = not self.weekly or self.tests and today == market.weekly(today)
        rows = [{**o, "state": "expired" if o["state"] == "waiting" and now >= o["expires"] else o["state"]}
                for o in reversed(self.orders.values())]
        return {"now": now, "open": market.is_open(now), "quotes": self.quotes,
                "marked": self.marks[-1]["time"] if self.marks else None,
                "limits": self._limits() if self.setup else None,
                "positions": [{"fund": f, "shares": n, "cost": cost, "value": self.value(f)}
                              for f, (n, cost) in self.held.items()],
                "compare": baseline.compare(self.marks, self.setup, POLICY["falls"]) if self.setup else None,
                "realized": self.realized, "income": self.income, "fees": self.fees,
                "waiting": [r for r in rows if r["state"] == "waiting"],
                "history": [r for r in rows if r["state"] != "waiting"][:200],
                "forecasts": forecasts,
                "exchanges": {f["id"]: self.exchanges[f["id"]] for f in forecasts["rows"] if f["id"] in self.exchanges},
                "toAsk": [f for f in self.setup["funds"] if f not in self.gone
                          and not self.forecasts.asked(f, str(today))] if self.setup and due else [],
                "weekly": {"next": str(following), "missed": self.missed[::-1],
                           "tests": self.trials(now), "terms": ai_test.terms(len(self.tests) + 1, {}, analyst.HORIZON),
                           "earliest": ai_test.earliest(following, ai_test.PERIODS, analyst.HORIZON),
                           # managedAI also checks the model file, which only Ollama knows.
                           "changed": bool(self.tests) and self.tests[-1]["by"]["rules"] != rules()} if self.weekly else None,
                "job": self.job.status(now) if self.weekly else None, "falls": POLICY["falls"],
                "plans": {n: p for n, p in self.plans.items() if n in used},
                "prices": self.rules["prices"], "choices": {"funds": FUNDS, "goals": GOALS},
                "setup": self.setup, "started": self.started, "stopped": self.stopped,
                "cash": self.cash, "equity": self.equity(), "past": self.past[::-1],
                "denied": self.denied[:-21:-1]}


def _replay(db, rules) -> tuple[_Book, int, str]:
    try:
        installed = {row[0] for row in db.execute(
            "SELECT sql FROM sqlite_master WHERE type IN ('table','trigger','view') "
            "AND substr(name,1,7) <> 'sqlite_'")}
        _need(installed == set(SCHEMA))
        book, seq, head = _Book(rules), 0, ZERO
        for number, stamp, kind, body, prev, receipt in db.execute(
                "SELECT seq,time,kind,body,prev,hash FROM events ORDER BY seq"):
            data = json.loads(body)
            _need(number == seq + 1 and prev == head and _encode(data) == body
                  and _receipt(number, stamp, kind, body, prev) == receipt and (kind == "init") == (seq == 0))
            book.apply(number, stamp, kind, data)
            seq, head = number, receipt
        _need(seq > 0)
        book.live = True
        return book, seq, head
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError, sqlite3.Error):
        raise ValueError("The managed account ledger did not pass its checks. Use a verified backup.") from None


class StockPaper:
    """One operator, one ledger. Nothing here can reach a broker."""
    FIELDS = {"managedStatus": set(), "managedSetup": {"setup", "restart"}, "managedStop": {"stopped"},
              "managedBackup": set(), "managedCheck": set(), "managedReject": {"id"},
              "managedForecast": {"fund"}, "managedAI": set(), "managedAISwitch": {"on"}, "managedLock": {"confirm"},
              "managedJob": {"on"}, "managedCopyFolder": {"folder"}, "managedPlan": set(), "managedPlanOrders": {"plan"},
              "managedOrder": {"fund", "side", "shares", "limit", "reason"}, "managedApprove": {"id", "approved"}}
    ACTIONS = frozenset(FIELDS)

    def __init__(self, home, prices=None, public=None, ask=analyst.ask, study=None):
        self.prices = prices or market.Invented()
        self.study = study or self.prices  # What the AI reads and is scored on
        self.rules = policy(self.prices)
        _need(self.prices.id == self.rules["prices"], "These prices need their own ledger.")
        self.path = Path(home) / FILES[self.prices.real]
        self._public, self._ask, self._plan = public, ask, None
        self.second = stock_second.Second(self.path.parent, self._copies, COPIES)
        self._lock, self._asking = threading.RLock(), threading.Lock()
        self._db = None
        self._closed = False
        self.live = None  # The step the weekly work is on. Shown, never saved.

    now = staticmethod(lambda: _now())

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
                self._append(db, _Book(self.rules), 0, ZERO, "init", self.rules, _now())
                db.execute("COMMIT")
            _replay(db, self.rules)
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

    def _write(self, make, job=False):
        """Save what `make(book, now)` yields, all or nothing. Each record is applied before the next is made."""
        with self._lock:
            db = self._open()
            now = _now()
            db.execute("BEGIN IMMEDIATE")
            try:
                book, seq, head = _replay(db, self.rules)
                try:
                    for kind, data in make(book, now):
                        _need(not job or kind in stock_job.KINDS, "The weekly work may not do this.")
                        seq, head = self._append(db, book, seq, head, kind, data, now)
                except Blocked as exc:
                    db.execute("ROLLBACK")
                    db.execute("BEGIN IMMEDIATE")
                    book, seq, head = _replay(db, self.rules)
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
            return _replay(self._open(), self.rules)[0]

    def dispatch(self, action, payload):
        _need(set(payload) == self.FIELDS[action], "Invalid managed account request.")
        try:
            return getattr(self, "_" + action)(payload)
        except (sqlite3.Error, OSError):
            raise ValueError("The managed account ledger is unavailable. Check storage and try again.") from None

    def _show(self, book, now):
        shown = book.status(now)
        if shown["job"]:
            shown["job"]["copied"] = max((at for at, _ in self._copies()), default=None)
            shown["job"]["second"] = self.second.status()
        return {**shown, "live": self.live, "real": self.prices.real, "names": self.prices.names,
                "source": self.prices.source,
                "ai": {"on": book.ai, "source": self.study.source, "model": analyst.MODEL}}

    def _fetch(self, fresh=False) -> dict:
        """Ask the price service. Call this before the ledger is locked, because a reply can be slow."""
        book, now = self._read(), _now()
        _need(fresh or book.setup is not None, "Set up the account first.")
        first = None if fresh or not book.marks else date.fromisoformat(book.marks[0]["day"])
        return {"day": market.latest(now), **self.prices.look(first, now)}

    @staticmethod
    def _look(book, now, found) -> dict:
        """The prices just read, plus every dividend, split or closure not yet in the ledger."""
        _need(market.latest(now) == found["day"], "The trading day changed while prices were read. Try again.")
        first = book.marks[0]["day"] if book.marks else None
        actions = [a for a in found["actions"] if first is not None and a["day"] > first
                   and a["fund"] not in book.gone and (a["fund"], a["kind"], a["day"]) not in book.used]
        actions.sort(key=lambda a: (a["day"], a["fund"], a["kind"]))
        closed = book.gone | {a["fund"] for a in actions if a["kind"] == "closed"}
        return {"day": str(found["day"]), "actions": actions,
                "quotes": {f: found["quotes"][f] for f in FUNDS if f not in closed}}

    def _managedStatus(self, _):
        return self._show(self._read(), _now())

    def _managedCheck(self, _, job=False):
        found, note = self._fetch(), ""
        for fund in self._read().forecasts.ripe(str(found["day"])):
            try:
                self.study.load(fund, _now())
            except ValueError as problem:
                note = str(problem)  # The account's own prices are still good. Score it another time.

        def make(book, now):
            _need(book.setup is not None, "Set up the account first.")
            yield "mark", self._look(book, now, found)
            yield from book.forecasts.due(self.study, now)
        return {**self._write(make, job), "note": note}

    def _fit(self, book, fund, now):
        """A forecast starts from a price the owner could have had, so the market must be open."""
        _need(book.ai, "The AI is off. Turn it on first.")
        _need(book.setup is not None, "Set up the account first.")
        _need(not book.weekly or book.tests, "Lock the AI's test first.")
        _need(not book.stopped, "The account is stopped. Resume it first.")
        _need(fund in book.setup["funds"] and fund not in book.gone, "Your setup does not allow this fund.")
        _need(market.is_open(now), "Ask between 9:30 AM and 4 PM New York time on a trading day.")
        _need(not book.weekly or market.latest(now) == market.weekly(market.latest(now)), "With real prices the AI is asked "
              f"only on the first trading day of each week. The next one is {market.next_weekly(now):%B} {market.next_weekly(now).day}.")
        _need(not book.forecasts.asked(fund, str(market.latest(now))), "The AI already looked at this fund today.")

    def _managedAI(self, _):
        """Whether the model on this computer could answer now. Nothing is saved, and the model is not asked."""
        try:
            by = self._by(analyst.version(wait=5))
        except ValueError as found:
            return {"problem": str(found), "changed": False}
        tests = self._read().tests
        return {"problem": "", "changed": bool(tests) and tests[-1]["by"] != by}

    def _managedAISwitch(self, p):
        _need(type(p["on"]) is bool, "Choose on or off.")
        return self._write(lambda _book, _now: [("ai", {"on": p["on"]})])

    def _by(self, digest) -> dict:
        """The version of the AI. Any change here is a different AI, with its own record."""
        return {"model": analyst.MODEL, "digest": digest, "rules": rules(), "prices": self.study.id}

    def _managedLock(self, p):
        """Lock the AI's test. It binds this exact version, and nothing can edit it afterwards."""
        _need(p["confirm"] == "lock", "Confirm that the test cannot be changed.")
        _need(self.prices.real, "Only the real price account has a test.")
        by = self._by(analyst.version())

        def make(book, _now):
            _need(book.setup is not None, "Set up the account first.")
            yield "lock", ai_test.terms(len(book.tests) + 1, by, analyst.HORIZON)
        return self._write(make)

    def _managedForecast(self, p, job=False):
        """Ask the AI about one fund. It sees only the evidence. The ledger is free while it thinks."""
        fund = p["fund"]
        _need(isinstance(fund, str) and fund in FUNDS, "Choose a fund.")
        _need(self._asking.acquire(blocking=False), "The AI is still working on another forecast.")
        try:
            began = _now()
            self._fit(self._read(), fund, began)
            self.study.load(fund, began)
            rates, news = self._public.load(began)
            seen, usual = stock_evidence.gather(self.study, fund, began, rates, news, analyst.HORIZON)
            _need(len({e["kind"] for e in seen}) >= analyst.SOURCES, "There is too little recent evidence for a forecast.")
            name = f"{FUNDS[fund]} ({self.prices.names[fund]})"
            request = json.loads(json.dumps(analyst.request(name, seen, usual)))
            digest, raw = self._ask(name, seen, usual)
            answer = analyst.judge(raw, seen, usual)
            found = self._fetch()

            def make(book, now):
                self._fit(book, fund, now)
                book.tested(self._by(digest))
                _need(market.latest(now) == market.latest(began), "The day changed while the AI was working. Ask again.")
                yield "mark", self._look(book, now, found)
                quote = book.quotes.get(fund)
                _need(quote and not quote["halted"] and now - quote["time"] <= market.FRESH,
                      "There is no current price for this fund. Nothing was saved.")
                yield from book.forecasts.due(self.study, now)
                chance = answer["probability"]
                yield "forecast", {
                    "fund": fund, "due": str(market.after(market.latest(now), analyst.HORIZON)),
                    "by": self._by(digest),
                    "usual": usual, "evidence": seen, **answer,
                    "tilt": 0 if chance is None else baseline.tilt(chance, usual)}
                yield "exchange", {"forecast": max(book.forecasts.rows), "request": request, "raw": raw}
            return self._write(make, job)
        finally:
            self._asking.release()

    @staticmethod
    def _plannable(book):
        _need(book.setup is not None, "Set up the account first.")
        _need(not book.stopped, "The account is stopped. Resume it first.")

    @staticmethod
    def _busy(book, now) -> bool:
        return any(o["state"] == "waiting" and now < o["expires"] for o in book.orders.values())

    @staticmethod
    def _propose(book, plain=False) -> dict:
        """`plain` leaves out every forecast, for a week in which the AI did not finish."""
        blocked = ""
        try:
            book.ready(True)
        except Blocked as exc:
            blocked = str(exc)
        rows = [] if plain else list(book.forecasts.rows.values())[::-1]
        return {**planner.propose(book.setup, POLICY, book.quotes, book.held, book.cash, rows, book.marks[-1]["day"], blocked),
                "quotes": book.quotes}  # Orders may be written minutes later, at other prices.

    @staticmethod
    def _save_plan(book, now, plan, run=None):
        """The plan as it was worked out, then its orders. Each one still waits for its own approval."""
        yield "plan", {**{k: plan[k] for k in planner.FIELDS | {"quotes"}}, "run": run}
        saved, lines = max(book.plans), {row["fund"]: row for row in plan["lines"]}
        for o in plan["orders"]:
            row = lines[o["fund"]]
            why = f"Plan: from {row['now']}% toward {row['target']}% of the account. Plain mix {row['plain']}%"
            yield "order", {**{k: o[k] for k in ("fund", "side", "shares", "limit")},
                            "reason": why + (f", AI forecast {row['tilt']:+d}." if row["tilt"] else "."),
                            "expires": market.next_close(now), "plan": {"forecast": o["forecast"], "saved": saved}}

    def _managedPlan(self, _):
        """Work out a plan from fresh prices. It is shown, not saved, and orders nothing."""
        made, found = {}, self._fetch()

        def make(book, now):
            self._plannable(book)
            _need(not self._busy(book, now), "Approve or reject the waiting orders first.")
            yield "mark", self._look(book, now, found)
            made.update(self._propose(book), id=secrets.token_hex(8), time=now, orders_before=len(book.orders), started=book.started)
        with self._lock:
            shown = self._write(make)
            self._plan = made
        return {**shown, "plan": {k: v for k, v in made.items() if k not in ("orders_before", "started")}}

    def _managedPlanOrders(self, p):
        """Write the shown plan as separate orders. Each one still waits for its own approval."""
        found = self._fetch()

        def make(book, now):
            self._plannable(book)
            plan = self._plan
            _need(plan is not None and p["plan"] == plan["id"] and plan["orders"]
                  and 0 <= now - plan["time"] <= PLAN_AGE and plan["orders_before"] == len(book.orders)
                  and plan["started"] == book.started, "This plan is out of date. Make a new one.")
            yield "mark", self._look(book, now, found)
            yield from self._save_plan(book, now, plan)
        return self._write(make)

    def _managedOrder(self, p):
        fund, side, shares, limit = p["fund"], p["side"], p["shares"], p["limit"]
        _need(isinstance(fund, str) and fund in FUNDS, "Choose a fund.")
        _need(side in ("buy", "sell"), "Choose buy or sell.")
        _need(_whole(shares, 1) and shares <= MAX_SHARES, "Enter 1 to 100,000 whole shares.")
        _need(_whole(limit, 1) and limit <= 10_000_000, "Enter a limit price in dollars and cents.")
        reason = _words(p["reason"], "a reason", 500)
        found = self._fetch()

        def make(book, now):
            _need(book.setup is not None, "Set up the account first.")
            yield "mark", self._look(book, now, found)
            yield "order", {"fund": fund, "side": side, "shares": shares, "limit": limit, "reason": reason,
                            "expires": market.next_close(now)}
        return self._write(make)

    def _managedReject(self, p):
        return self._write(lambda _book, _now: [("reject", {"order": p["id"]})])

    @staticmethod
    def _again(book, now, order, quote):
        """A planned order whose price moved away gets a fresh card, so the owner need not start over."""
        if "saved" not in order.get("plan", {}):
            return  # The owner chose this limit.
        limit, low, high = planner.limit(order["side"], quote), 0, order["shares"]
        while low < high:  # The most shares that still pass every limit
            shares = (low + high + 1) // 2
            try:
                book.room(order["fund"], order["side"], shares, limit)
                low = shares
            except Blocked:
                high = shares - 1
        if low:
            yield "order", {**{k: order[k] for k in ("fund", "side", "reason", "expires")}, "shares": low, "limit": limit,
                            "plan": {**order["plan"], "after": order["id"]}}

    # The weekly work. `job=True` keeps every write to the kinds of record in stock_job.KINDS.
    def _managedJob(self, p):
        """The owner's one switch. Turning it on also turns on the AI, which still needs its locked test."""
        _need(type(p["on"]) is bool, "Choose on or off.")
        _need(self.prices.real, "Only the real price account has weekly work.")

        def make(book, _now):
            _need(book.setup is not None, "Set up the account first.")
            yield "job", {"on": p["on"]}
            if p["on"] and not book.ai:
                yield "ai", {"on": True}
        return self._write(make)

    def job_begin(self, day) -> int:
        return self._write(lambda _book, _now: [("run", {"day": day})], job=True)["job"]["runs"][0]["id"]

    def job_end(self, run, state, steps):
        self._write(lambda _book, _now: [("ran", {"run": run, "state": state, "steps": steps, "plan": None})], job=True)

    def job_check(self) -> tuple:
        """Prices, dividends and due forecasts. Returns how many were scored, and a problem if some could not be."""
        def scored():
            return sum(r["result"] is not None for r in self._read().forecasts.rows.values())
        before, shown = scored(), self._managedCheck({}, job=True)
        return scored() - before, shown["note"]

    def to_ask(self, book) -> list:
        return book.status(_now())["toAsk"]

    def job_evidence(self, funds):
        self._public.load(_now())
        for fund in funds:
            self.study.load(fund, _now())

    def job_forecast(self, fund):
        self._managedForecast({"fund": fund}, job=True)

    def job_plan(self, run, steps, plain) -> int:
        """Plan and orders in one step with the end of the run, so a restart cannot write them twice."""
        found, count = self._fetch(), 0

        def make(book, now):
            nonlocal count
            self._plannable(book)
            _need(book.job.on, "The weekly work is off.")
            _need(market.is_open(now), "The market closed first.")
            yield "mark", self._look(book, now, found)
            saved, said = None, [["plan", "skipped", "Orders were already waiting, so no new plan was made."], ["orders", "skipped", ""]]
            if not self._busy(book, now):
                plan = self._propose(book, plain)
                yield from self._save_plan(book, now, plan, run)
                saved, count = max(book.plans), len(plan["orders"])
                said = [["plan", "done", ""], ["orders", "done", str(count)]]
            yield "ran", {"run": run, "state": "done", "steps": [*steps, *said], "plan": saved}
        self._write(make, job=True)
        return count

    def _managedApprove(self, p):
        _need(p["approved"] is True, "Approve this order explicitly.")

        def fits(book, now):
            book.waiting(p["id"], now)
            _need(market.is_open(now), "The market is closed. Approve this order between 9:30 AM and 4 PM New York time.")
        fits(self._read(), _now())
        found = self._fetch()

        def make(book, now):
            fits(book, now)
            yield "mark", self._look(book, now, found)
            order = book.orders[p["id"]]
            if order["state"] != "waiting":
                return  # A split or closure cancelled it.
            quote, buying = book.quotes[order["fund"]], order["side"] == "buy"
            _need(not quote["halted"], "Trading in this fund is halted. Nothing was filled.")
            _need(now - quote["time"] <= market.FRESH, "The latest price is too old to use. Nothing was filled.")
            price, size = (quote["ask"], quote["askSize"]) if buying else (quote["bid"], quote["bidSize"])
            if price > order["limit"] if buying else price < order["limit"]:
                yield "miss", {"order": p["id"], "why": "price"}
                yield from self._again(book, now, order, quote)
                return
            shares = min(order["shares"], size)
            if not shares:
                yield "miss", {"order": p["id"], "why": "size"}
                return
            yield "fill", {"order": p["id"], "approved": True, "shares": shares, "price": price,
                           "fees": 0 if buying else sale_fees(shares, shares * price, book.marks[-1]["day"])}
        return self._write(make)

    def _managedSetup(self, p):
        setup = check_setup(p["setup"])
        _need(type(p["restart"]) is bool)
        found = self._fetch(fresh=True)

        def make(book, _now):
            _need(p["restart"] == (book.setup is not None),
                  "This account is already set up. Choose Start over to replace it.")
            yield "setup", setup
            yield "mark", self._look(book, _now, found)
        return self._write(make)

    def _managedStop(self, p):
        _need(type(p["stopped"]) is bool, "Choose stop or resume.")

        def make(book, _now):
            _need(book.setup is not None, "Set up the account first.")
            yield "stop", {"stopped": p["stopped"]}
        return self._write(make)

    def _copies(self, folder=None) -> list:
        """(time, path) of every automatic copy, oldest first. The owner's own backups have another name."""
        found = []
        for path in (folder or self.path.parent / "backups").glob("Managed-real-auto-*.sqlite3"):
            made = re.fullmatch(r"Managed-real-auto-(\d{8}T\d{6}Z)-[0-9a-f]{8}\.sqlite3", path.name)
            if made and path.is_file() and not path.is_symlink():
                try:
                    at = datetime.strptime(made[1], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
                except ValueError:
                    continue  # Not a name Oracle made
                found.append((int(at.timestamp()), path))
        return sorted(found)

    def job_copy(self) -> bool:
        """Save a checked copy if there is something new, then drop the oldest automatic ones."""
        book, now = self._read(), _now()
        last = max((at for at, _ in self._copies() if at <= now), default=0)
        # A record from the same second as the copy may have come just after it, so it counts as new.
        if not self.prices.real or not (book.job.on or self.second.status()) or book.time < last or now - last < COPY_AFTER:
            return False
        self._managedBackup({}, auto=True)
        for _, path in self._copies()[:-COPIES]:
            path.unlink(missing_ok=True)
        return True

    def job_second(self) -> bool:
        """Send the newest automatic copy to the owner's second folder. A slow drive holds up nothing else."""
        return self.second.send(self._copies())

    def _managedCopyFolder(self, p):
        """The owner's choice of a second place, tried at once. An empty one ends it."""
        _need(self.prices.real, "Only the real price account has a second copy.")
        _need(isinstance(p["folder"], str) and len(p["folder"]) <= 1000 and "\0" not in p["folder"], "Enter a folder.")
        if not p["folder"].strip():
            self.second.forget()
        else:
            _need(self._read().setup is not None, "Set up the account first.")
            if not self._copies():
                self._managedBackup({}, auto=True)
            self.second.choose(p["folder"], self._copies())
        return self._managedStatus({})

    def _managedBackup(self, _, auto=False):
        with self._lock:
            db = self._open()
            _, count, head = _replay(db, self.rules)
            folder = self.path.parent / "backups"
            folder.mkdir(mode=0o700, exist_ok=True)
            stamp = datetime.fromtimestamp(_now(), timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            path = folder / f"Managed-{"real" if self.prices.real else "paper"}-{"auto-" * auto}{stamp}-{secrets.token_hex(4)}.sqlite3"
            part = path.with_suffix(".part")  # It gets its real name only once it passed the check.
            os.close(os.open(part, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600))
            try:
                copy = sqlite3.connect(part)
                try:
                    db.backup(copy)
                    _need(_replay(copy, self.rules)[1:] == (count, head))
                finally:
                    copy.close()
                os.replace(part, path)
            except BaseException:
                part.unlink(missing_ok=True)
                raise
            return {"name": path.name, "events": count}
