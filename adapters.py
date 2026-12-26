"""Broker-independent snapshot contract and the sole enabled execution adapter."""
from __future__ import annotations

import threading
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Protocol, TypedDict

from core import Core


class Mode(str, Enum):
    HISTORICAL = "historical"
    OBSERVATION = "observation"
    PAPER = "paper"
    READONLY = "readonly"
    LIVE = "live"
    AUTOMATION = "automation"


class Snapshot(TypedDict):
    cash: float
    shares: int
    price: float
    equity: float
    exposure: float
    basis: float
    realized: float
    unrealized: float
    costs: float
    stopped: bool
    verified: bool


class SnapshotSource(Protocol):
    """Read-only boundary. A reader need not support orders or possess credentials."""
    @property
    def mode(self) -> Mode: ...
    def snapshot(self) -> Snapshot: ...


def _money(x: float) -> Decimal:
    if type(x) not in (float, int):
        raise ValueError("Invalid monetary value.")
    value = Decimal(str(x))
    if not value.is_finite() or value != value.quantize(Decimal("0.01")):
        raise ValueError("Expected finite whole cents.")
    return value


def reconcile(s: Snapshot, reference_price: float) -> None:
    """Independent USD arithmetic for LAB only. Its mark never changes."""
    try:
        cash, equity, price = _money(s["cash"]), _money(s["equity"]), _money(s["price"])
        basis, fees = _money(s["basis"]), _money(s["costs"])
        realized, unrealized = _money(s["realized"]), _money(s["unrealized"])
        shares = s["shares"]
        if type(shares) is not int or shares < 0 or shares > 100_000_000:
            raise ValueError("Invalid position.")
        position = price * shares
        if (s["verified"] is True and type(s["stopped"]) is bool and
                price == _money(reference_price) and price > 0 and cash >= 0 and
                equity > 0 and basis >= position and (shares > 0 or basis == 0) and
                fees >= 0 and realized <= 0 and cash + position == equity and
                equity + fees == Decimal("10000") and position - basis == unrealized and
                realized + unrealized == -fees and position * 5 <= equity and
                type(s["exposure"]) in (float, int) and
                s["exposure"] == float(position / equity)):
            return
    except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError):
        pass
    raise ValueError("LAB snapshot failed reconciliation.")


class LocalPaper:
    ACTIONS = frozenset({"status", "preview", "confirm", "stop"})

    def __init__(self, core: Core, price: float, mode: Mode = Mode.PAPER):
        if mode is not Mode.PAPER:
            raise ValueError("Only local paper simulation is enabled.")
        self._core = core
        self._price = price
        self._lock = threading.RLock()
        self._halted = False

    @property
    def mode(self) -> Mode:
        return Mode.PAPER

    def _check(self, state: Snapshot) -> Snapshot:
        try:
            reconcile(state, self._price)
        except ValueError as exc:
            self._halted = True
            # A confirmation may already have been committed. Never retry it here.
            try:
                self._core.dispatch("stop", {"stopped": True})
            except ValueError:
                pass  # The independent process latch still blocks orders.
            raise ValueError("Simulation locked. Check receipts for any committed fill "
                             "and verify the ledger before restarting.") from exc
        return state

    def snapshot(self) -> Snapshot:
        return self.dispatch("status", {})

    def dispatch(self, action: str, payload: dict) -> dict:
        with self._lock:
            if self.mode is not Mode.PAPER or action not in self.ACTIONS:
                raise ValueError("Action unavailable in local paper simulation.")
            if self._halted and action != "status" and not (
                    action == "stop" and payload.get("stopped") is True):
                raise ValueError("Simulation locked pending independent reconciliation.")
            if action in ("preview", "confirm") or (
                    action == "stop" and payload.get("stopped") is False):
                self._check(self._core.dispatch("status", {}))
            result = self._core.dispatch(action, payload)
            if action != "preview":
                self._check(result)
            return result
