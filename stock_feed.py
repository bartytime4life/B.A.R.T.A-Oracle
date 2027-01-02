"""Real stock prices for the managed account, read by helpers that alone can open the keys."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import threading

import alpaca
import alpaca_orders
import eodhd
from stock_evidence import LONG_RUN

ROOT = Path(__file__).resolve().parent
HELPERS = {"alpaca": alpaca.ERRORS, "alpaca_orders": alpaca_orders.ERRORS, "eodhd": eodhd.ERRORS}


def heard(service, problem=""):
    """The desktop app listens here, so the first page can show a key that was refused until one is accepted."""


def ask(service, *command, env) -> dict:
    """Run one helper once. Only its fixed codes come back as messages."""
    errors = HELPERS[service]
    try:
        done = subprocess.run([sys.executable, "-I", "-B", str(ROOT / f"{service}.py"), *command],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=40, check=False, env=env)
        if done.returncode:
            said = errors.get(done.stderr.decode("ascii", "replace").strip(), errors["failed"])
            if said == errors["auth"]:
                heard(service.split("_")[0], said)
            raise ValueError(said)
        result = json.loads(done.stdout)
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError(errors["failed"]) from None
    if type(result) is not dict:
        raise ValueError(errors["failed"])
    if command[0] != "status":  # That only looks whether a key is saved.
        heard(service.split("_")[0])
    return result


def history(symbols, env, longer=False) -> dict:
    """Closing prices for the owner's charts. The AI never sees these either."""
    return ask("alpaca", "longer" if longer else "history", *symbols, env=env())


class Alpaca:
    """What the account pays and gets. The AI never sees these, because Alpaca's terms may not allow it.

    Raise the number in `id`, and start a new ledger, if the funds or the way prices are read change.
    """
    id, real, names = "alpaca-iex-1", True, alpaca.FUNDS
    source = "Alpaca, from the IEX exchange"

    def __init__(self, env):
        self._env, self._busy = env, threading.Lock()

    def look(self, first, now) -> dict:
        if not self._busy.acquire(blocking=False):
            raise ValueError("Oracle is already reading prices. Try again in a moment.")
        try:
            return ask("alpaca", "look", str(first) if first else "new", env=self._env())
        finally:
            self._busy.release()


class Eodhd:
    """What the AI reads and is scored on. Kept in memory only, three requests per fund a day."""
    id, source = "eodhd-eod-1", "EODHD daily closing prices"
    usual_rates = LONG_RUN
    AGAIN = 3600  # Seconds before asking again for a day that was not posted yet

    def __init__(self, env):
        self._env, self._busy, self._kept = env, threading.Lock(), {}

    def load(self, fund, now):
        with self._busy:
            kept, last = self._kept.get(fund), str(eodhd.finished(now))
            if kept and (kept["closes"][-1][0] >= last or now - kept["asked"] < self.AGAIN):
                return
            self._kept[fund] = {**ask("eodhd", "look", fund, env=self._env()), "asked": now}

    def closes(self, fund, now) -> list:
        return self._kept[fund]["closes"] if fund in self._kept else []

    def actions(self, fund, after, through) -> list:
        return [a for a in self._kept[fund]["actions"] if str(after) < a["day"] <= str(through)] if fund in self._kept else []
