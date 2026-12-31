"""The evening switch: apply the fixed New York high rule once each evening, so the owner only approves or rejects.

It is off until the owner turns it on, and works only after the owner locked the rules. It calls the same step
as the button, once an evening, after the afternoon forecast has locked. That is one read of the open contracts
and, if there is an order, one of its price. If that fails, it does not try again. The first page then shows the button.
It approves nothing.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import threading

import kalshi_paper
from stock_job import quiet

SETTING = "kalshi-evening.json"


class Evening:
    WAKE = 60
    LOOK = 300  # Seconds between looks at the local forecast journal

    def __init__(self, server):
        self.orders, self.path = server.orders, Path(server.fleet_home) / SETTING
        self._lock, self._stop, self._wait = threading.Lock(), threading.Event(), 0

    def start(self):
        threading.Thread(target=self._loop, name="oracle-evening", daemon=True).start()

    def close(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.wait(self.WAKE):
            try:
                self.tick()
            except Exception as problem:  # Say what kind, never the details. The first page shows the button.
                print(f"Tonight's order was not prepared ({type(problem).__name__}).", file=sys.stderr)

    def _saved(self) -> dict:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"on": False, "tried": ""}
        good = isinstance(d, dict) and set(d) == {"on", "tried"} and type(d["on"]) is bool and isinstance(d["tried"], str)
        return d if good else {"on": False, "tried": ""}

    def _save(self, **changes):
        part = self.path.with_suffix(".part")
        with os.fdopen(os.open(part, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump({**self._saved(), **changes}, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(part, self.path)

    def pending(self, event) -> bool:
        """Whether the switch still has this evening's one attempt."""
        d = self._saved()
        return d["on"] and d["tried"] != event

    def tick(self) -> bool:
        now = kalshi_paper._now()
        if not self._saved()["on"] or now < self._wait or quiet(now) or not self.orders.path.exists():
            return False
        rule = self.orders._read().rule(now)
        if not rule["locked"] or rule["state"] != "open" or not self.pending(rule["event"]):
            return False
        self._wait = now + self.LOOK
        if not rule["forecastOver"] and self.orders._forecasts.weather_case(rule["case"]) is None:
            return False
        with self._lock:
            if not self.pending(rule["event"]):
                return False  # Turned off just now
            self._save(tried=rule["event"])  # Before Kalshi is asked, so a restart in between never asks twice.
        self.orders.dispatch("paperRule", {"optIn": True})
        return True

    def dispatch(self, action, payload) -> dict:
        locked = self.orders._read().rule(kalshi_paper._now())["locked"] is not None
        if action == "eveningSwitch" and set(payload) == {"on"} and type(payload["on"]) is bool:
            if payload["on"] and not locked:
                raise ValueError("Lock the rules first. Then Oracle can apply them each evening.")
            with self._lock:
                self._save(on=payload["on"])
        elif action != "evening" or payload != {}:
            raise ValueError("Unknown request.")
        return {"on": self._saved()["on"], "locked": locked}
