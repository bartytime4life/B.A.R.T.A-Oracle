"""Real stock prices for the managed account, read by a helper that alone can open the key."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import threading

import alpaca

ROOT = Path(__file__).resolve().parent


def ask(*command, env) -> dict:
    """Run the helper once. Only its fixed codes come back as messages."""
    try:
        done = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "alpaca.py"), *command],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=40, check=False, env=env)
        if done.returncode:
            raise ValueError(alpaca.ERRORS.get(done.stderr.decode("ascii", "replace").strip(), alpaca.ERRORS["failed"]))
        result = json.loads(done.stdout)
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError(alpaca.ERRORS["failed"]) from None
    if type(result) is not dict:
        raise ValueError(alpaca.ERRORS["failed"])
    return result


class Alpaca:
    """Raise the number in `id`, and start a new ledger, if the funds or the way prices are read change."""
    id, real, names = "alpaca-iex-1", True, alpaca.FUNDS
    ai = False  # Alpaca's terms may not allow an AI tool to read or be scored on its prices.
    source = "Alpaca, from the IEX exchange"

    def __init__(self, env):
        self._env, self._busy = env, threading.Lock()

    def look(self, first, now) -> dict:
        if not self._busy.acquire(blocking=False):
            raise ValueError("Oracle is already reading prices. Try again in a moment.")
        try:
            return ask("look", str(first) if first else "new", env=self._env())
        finally:
            self._busy.release()
