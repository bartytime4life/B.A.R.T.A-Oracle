"""Sends orders the owner approved on to Alpaca's practice account, and compares what both sides hold.

Off until the owner turns it on. It follows only the real-price account, whose own ledger still keeps the score: nothing
here can write to that ledger, approve an order or make one up. Every order is noted before it is sent, so after a lost
reply or a crash Oracle asks Alpaca about it instead of sending it again. Pretend money only.
"""
from __future__ import annotations

from contextlib import closing
from decimal import Decimal
import json
import os
from pathlib import Path
import sqlite3
import threading
import time

from alpaca_orders import ERRORS
import stock_feed
import stock_prices as market

NAME = "alpaca-practice.sqlite3"
WAITING = ("sending", "unsure", "open")  # Alpaca may still fill these
LATE = 60  # Seconds in which an order without a reply could still be on its way
WORTH = ("fund", "side", "shares", "limit")
PAUSED = "The practice account at Alpaca no longer matches what Oracle sent. Nothing more is sent until you start the connection again."
OTHER = "The key now opens a different practice account. Nothing more is sent until you start the connection again."


def _now() -> int:
    return int(time.time())


def _need(ok, problem):
    if not ok:
        raise ValueError(problem)


class Practice:
    FIELDS = {"practice": set(), "practiceSwitch": {"on"}, "practiceCheck": set(), "practiceSend": {"id"}, "practiceCancel": {"id"}}
    ACTIONS = frozenset(FIELDS)

    def __init__(self, home, ledger, ask=None, env=dict):
        """`ledger()` is the managed account as the page sees it. `ask(command, *args)` runs the helper once."""
        self.path, self._ledger = Path(home) / NAME, ledger
        self._ask = ask or (lambda *command: stock_feed.ask("alpaca_orders", *command, env=env()))
        self._lock = threading.RLock()

    # The notes. Each is added and never changed.

    def _db(self):
        fresh = not self.path.exists()
        if fresh:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.close(os.open(self.path, os.O_CREAT | os.O_WRONLY, 0o600))
        db = sqlite3.connect(self.path, isolation_level=None)
        try:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, at INTEGER NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL)")
        except sqlite3.Error:
            db.close()
            raise
        return db

    def _note(self, kind, **data):
        with closing(self._db()) as db:
            db.execute("INSERT INTO notes(at, kind, data) VALUES(?,?,?)", (_now(), kind, json.dumps(data)))

    def _state(self) -> dict:
        """Everything since the connection was last turned on. Older orders stay in the file."""
        s = {"on": False, "since": None, "start": None, "orders": {}, "paused": "", "checked": None, "held": None, "cash": None}
        if not self.path.exists():
            return s
        with closing(self._db()) as db:
            rows = db.execute("SELECT at, kind, data FROM notes ORDER BY id").fetchall()
        for at, kind, data in rows:
            d = json.loads(data)
            if kind == "on":
                s.update(on=True, since=at, start=d, orders={}, paused="", checked=at, held=d["held"], cash=d["cash"])
            elif kind == "off":
                s["on"] = False
            elif kind == "sending":
                s["orders"][d["id"]] = {**d, "state": "sending", "filled": 0, "price": None, "note": "", "sent": at}
            elif kind == "answer":
                s["orders"][d["id"]].update(state=d["state"], filled=d["filled"], price=d["price"], note="")
            elif kind == "problem":
                s["orders"][d["id"]].update(state=d["state"], note=d["note"])
            elif kind == "seen":
                s.update(checked=at, held=d["held"], cash=d["cash"])
            elif kind == "paused":
                s["paused"] = d["why"]
        return s

    @staticmethod
    def _expected(s) -> dict:
        """What Alpaca should hold: what it held at the start, plus what it filled for Oracle."""
        held = {fund: Decimal(n) for fund, n in s["start"]["held"].items()}
        for o in s["orders"].values():
            held[o["fund"]] += o["filled"] * (1 if o["side"] == "buy" else -1)
        return held

    def _unsent(self, s, ledger) -> list:
        """Orders Oracle filled today that Alpaca does not have. Older ones are not offered, because the price is long gone."""
        if not s["on"] or ledger["stopped"]:
            return []
        today = market.new_york_day(_now())
        return [o for o in ledger["history"] if o["state"] == "filled" and o["approved"] >= max(s["since"], ledger["started"]) and market.new_york_day(o["approved"]) == today
                and s["orders"].get(o["id"], {}).get("state", "unsent") == "unsent"]

    def status(self) -> dict:
        s, ledger = self._state(), self._ledger()
        expected = self._expected(s) if s["on"] else {}
        return {"on": s["on"], "left": self._left(), "since": s["since"], "paused": s["paused"], "checked": s["checked"],
                "holdings": [{"fund": f, "oracle": next((p["shares"] for p in ledger["positions"] if p["fund"] == f), 0),
                              "expected": str(n), "alpaca": s["held"][f]} for f, n in expected.items()],
                "cash": s["cash"] if s["on"] else None, "open": market.is_open(_now()),
                "orders": [{k: o[k] for k in ("id", *WORTH, "state", "filled", "price", "note", "sent")} for o in reversed(s["orders"].values())][:50],
                "unsent": [{"id": o["id"], "fund": o["fund"], "side": o["side"], "shares": o["filled"], "limit": o["limit"]} for o in self._unsent(s, ledger)]}

    # Talking to Alpaca. Only these lines start the helper.

    def _answer(self, number, found):
        self._note("answer", id=number, state=found["state"], filled=found["filled"], price=found["price"])

    def _check(self):
        """Ask about every order that is not over, then compare the holdings."""
        s = self._state()
        ours = {o["name"]: o for o in s["orders"].values() if o["state"] in WAITING}
        names = list(ours)
        for some in (names[i:i + 10] for i in range(0, max(len(names), 1), 10)):
            found = self._ask("look", *some)
            if found["mark"] != s["start"]["mark"]:
                self._note("paused", why=OTHER)
                return
            for name, order in found["orders"].items():
                if order is None and _now() - ours[name]["sent"] < LATE:
                    self._note("problem", id=ours[name]["id"], state="unsure", note=ERRORS["unsure"])
                elif order is None:
                    self._note("problem", id=ours[name]["id"], state="unsent", note="Alpaca never got this order.")
                elif {k: order[k] for k in WORTH} != {k: ours[name][k] for k in WORTH}:
                    self._note("problem", id=ours[name]["id"], state="unsure", note=ERRORS["other"])
                    self._note("paused", why=PAUSED)
                else:
                    self._answer(ours[name]["id"], order)
        self._note("seen", held=found["held"], cash=found["cash"])
        s = self._state()
        # An order that is still open can be filled between the two readings, so holdings are compared only once all are over.
        if not s["paused"] and not any(o["state"] in WAITING for o in s["orders"].values()) and self._expected(s) != {f: Decimal(n) for f, n in s["held"].items()}:
            self._note("paused", why=PAUSED)

    def _send(self, number):
        ledger, now = self._ledger(), _now()
        s = self._state()
        order = next((o for o in self._unsent(s, ledger) if o["id"] == number), None)
        _need(order is not None, "This order cannot be sent now.")
        _need(market.is_open(now), "The market is closed, so nothing was sent to Alpaca.")
        self._check()
        s = self._state()
        _need(not s["paused"], s["paused"])
        # Oracle's ledger may have filled less than was approved. Alpaca gets that part, never more.
        name, what = f"oracle-{number}-{order['approved']}", {"fund": order["fund"], "side": order["side"], "shares": order["filled"], "limit": order["limit"]}
        self._note("sending", id=number, name=name, **what)
        try:
            found = self._ask("send", name, *map(str, what.values()))
        except ValueError as problem:
            # Only these say for certain that Alpaca took nothing. Any other ending must be looked up first.
            sure = str(problem) in [ERRORS[k] for k in ("refused", "short", "blocked", "auth", "limit", "none", "locked")]
            self._note("problem", id=number, state="unsent" if sure else "unsure", note=str(problem))
            raise
        self._answer(number, found)

    def _cancel(self, number):
        order = self._state()["orders"].get(number)
        _need(order is not None and order["state"] in WAITING, "This order is over at Alpaca.")
        try:
            found = self._ask("cancel", order["name"])
        except ValueError as problem:
            if str(problem) != ERRORS["missing"] or _now() - order["sent"] < LATE:
                raise
            self._note("problem", id=number, state="unsent", note="Alpaca never got this order.")
            return
        self._answer(number, found)

    def _left(self) -> int:
        return sum(o["state"] in WAITING for o in self._state()["orders"].values())

    def _cancel_all(self) -> str:
        """Also after the connection was turned off, because an order Alpaca still has can be filled without it."""
        problem = ""
        for o in list(self._state()["orders"].values()):
            if o["state"] in WAITING:
                try:
                    self._cancel(o["id"])
                except ValueError as found:
                    problem = str(found)
        return problem

    # What the server calls

    def after(self, action, payload, result):
        """The owner approved an order or stopped the account, and the ledger has it. A problem here never undoes that."""
        if action not in ("managedApprove", "managedStop"):
            return result
        state = None
        try:
            with self._lock:
                if not self._state()["on"] and not (action == "managedStop" and self._left()):
                    return result
                if action == "managedStop":
                    said = self._cancel_all() if payload["stopped"] else ""
                else:
                    filled = any(o["id"] == payload["id"] and o["state"] == "filled" for o in result["history"])
                    if filled:
                        self._send(payload["id"])
                    said = ""
                    state = self._state()["orders"].get(payload["id"], {}).get("state") if filled else None
        except (ValueError, sqlite3.Error, OSError) as problem:
            said = str(problem) if type(problem) is ValueError else ERRORS["failed"]
        return {**result, "practice": {"problem": said, "order": state}}

    def dispatch(self, action, p) -> dict:
        _need(set(p) == self.FIELDS[action], "Unexpected request.")
        note = ""
        try:
            with self._lock:
                on = self._state()["on"]
                if action == "practiceSwitch":
                    _need(type(p["on"]) is bool, "Choose on or off.")
                    if p["on"]:
                        _need(not on or self._state()["paused"], "The connection is already on.")
                        _need(self._ledger()["setup"] is not None, "Set up the real-price account first.")
                        # A new start forgets the old orders, so none of them may still be open.
                        note = self._cancel_all()
                        _need(not note, note)
                        _need(not self._left(), "An earlier order is still open at Alpaca. Try again in a moment.")
                        found = self._ask("look")
                        _need(found["ready"], ERRORS["blocked"])
                        self._note("on", mark=found["mark"], held=found["held"], cash=found["cash"])
                    else:
                        note = self._cancel_all()  # Turning it off always works, even when Alpaca cannot be reached.
                        if on:
                            self._note("off")
                elif action != "practice":
                    _need(on, "The connection is off.")
                    if action == "practiceCheck":
                        self._check()
                    else:
                        _need(type(p["id"]) is int, "Choose an order.")
                        (self._send if action == "practiceSend" else self._cancel)(p["id"])
                return {**self.status(), "problem": note}
        except (sqlite3.Error, OSError):
            raise ValueError("The notes about Alpaca’s practice account could not be read or saved.") from None
