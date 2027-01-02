"""Alpaca's practice account: pretend money, one order at a time. Runs as a short-lived helper, like alpaca.py.

It talks only to paper-api.alpaca.markets and opens only a practice key, whose ID starts with PK. It can buy or sell
Oracle's three funds in whole shares at a limit, for today only. It never sends an order twice without looking first,
never sells more than the practice account holds, and prints fixed codes, never a key or Alpaca's own words.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
import hashlib
from http.client import HTTPException, HTTPSConnection
import json
from pathlib import Path
import re
import ssl
import sys
import time
from urllib.parse import urlencode

# Isolated mode leaves this folder off the path. Add it last so it cannot shadow a system module.
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent))

from alpaca import ERRORS as READING, FUNDS, KEY  # noqa: E402
from key_store import Failure  # noqa: E402
from price_net import MAX_BODY, run  # noqa: E402

HOST = "paper-api.alpaca.markets"  # Practice only. Alpaca's address for real money is never used.
MOST = 100_000  # Shares in one order, as in the managed account
NAME = re.compile(r"oracle-\d{1,12}-\d{1,12}")
# What Alpaca calls an order that is over, and what Oracle calls it. Anything else is still open.
OVER = {"filled": "filled", "canceled": "cancelled", "expired": "expired", "rejected": "rejected"}
OPEN = {"new", "partially_filled", "done_for_day", "pending_cancel", "pending_replace", "accepted", "pending_new",
        "accepted_for_bidding", "stopped", "suspended", "calculated"}
ERRORS = {
    **{k: READING[k] for k in ("platform", "locked", "store", "denied", "none", "id", "key", "auth", "limit", "network")},
    "response": "Alpaca sent a reply Oracle could not check.",
    "unsure": "Alpaca did not say whether it took this order. Check again before you send it once more.",
    "refused": "Alpaca refused this order.",
    "short": "The practice account at Alpaca holds too few shares to sell this many.",
    "blocked": "Alpaca says the practice account may not trade now.",
    "other": "Alpaca has a different order under this name. Nothing was sent.",
    "missing": "Alpaca has no such order.",
    "failed": "Alpaca’s practice account could not be used.",
}


def _strict(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError
    return found


def caller(key):
    """One HTTPS call at a time, direct to the practice address. No proxy, redirect or retry."""
    headers = {"Accept": "application/json", "APCA-API-KEY-ID": key["id"], "APCA-API-SECRET-KEY": key["key"]}

    def call(method, path, query=None, body=None):
        """The status and the reply. Raises `network` when there was no full reply, so nobody knows what happened."""
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_default_certs()
        conn = HTTPSConnection(HOST, timeout=6, context=context)
        data = None if body is None else json.dumps(body).encode("ascii")
        try:
            conn.request(method, path + ("?" + urlencode(query) if query else ""), body=data,
                         headers={**headers, **({"Content-Type": "application/json"} if data else {})})
            with conn.getresponse() as response:
                status, plain = response.status, response.headers.get("Content-Encoding", "identity") == "identity"
                raw = response.read(MAX_BODY + 1)
        except (HTTPException, OSError):
            raise Failure("network") from None
        finally:
            conn.close()
        if not 200 <= status < 300 or not raw:
            return status, None
        try:
            if len(raw) > MAX_BODY or not plain:
                raise ValueError
            return status, json.loads(raw.decode("utf-8"), object_pairs_hook=_strict, parse_float=Decimal)
        except (ValueError, RecursionError):
            raise Failure("response") from None
    return call


def _read(call, path, kind, query=None):
    status, value = call("GET", path, query)
    code = {401: "auth", 403: "auth", 404: "missing", 429: "limit"}.get(status)
    if code or status != 200 or type(value) is not kind:
        raise Failure(code or "response")
    return value


def _amount(text) -> Decimal:
    if type(text) is not str or not re.fullmatch(r"-?\d{1,12}(\.\d{1,12})?", text):
        raise Failure("response")
    return Decimal(text)


def _cents(text) -> int:
    return int((_amount(text) * 100).to_integral_value())


def account(call) -> dict:
    """What the practice account has. The mark tells two accounts apart without keeping Alpaca's number for either."""
    a = _read(call, "/v2/account", dict)
    flags = [a[k] for k in ("trading_blocked", "account_blocked", "trade_suspended_by_user")]
    if type(a["id"]) is not str or not a["id"] or any(type(f) is not bool for f in flags):
        raise Failure("response")
    held, roles = dict.fromkeys(FUNDS, "0"), {name: role for role, name in FUNDS.items()}
    for p in _read(call, "/v2/positions", list):
        if p["symbol"] in roles:
            held[roles[p["symbol"]]] = str(_amount(p["qty"]).normalize().__format__("f"))
    return {"mark": hashlib.sha256(a["id"].encode()).hexdigest()[:16], "cash": _cents(a["cash"]),
            "ready": a["status"] == "ACTIVE" and not any(flags), "held": held}


def _order(raw, name) -> dict:
    """The few facts Oracle needs about one of its own orders."""
    roles = {symbol: role for role, symbol in FUNDS.items()}
    state, shares, filled = raw["status"], _amount(raw["qty"]), _amount(raw["filled_qty"])
    if (raw["client_order_id"] != name or not re.fullmatch(r"[0-9a-f-]{36}", raw["id"]) or raw["symbol"] not in roles
            or raw["side"] not in ("buy", "sell") or raw["type"] != "limit" or shares != int(shares) or filled != int(filled)
            or not 0 <= filled <= shares or state not in OVER and state not in OPEN):
        raise Failure("response")
    return {"id": raw["id"], "fund": roles[raw["symbol"]], "side": raw["side"], "shares": int(shares), "limit": _cents(raw["limit_price"]),
            "state": OVER.get(state, "open"), "filled": int(filled), "price": str(_amount(raw["filled_avg_price"])) if filled else None}


def find(call, name) -> dict | None:
    """The order Alpaca has under Oracle's own name for it, or None if it has none."""
    try:
        return _order(_read(call, "/v2/orders:by_client_order_id", dict, {"client_order_id": name}), name)
    except Failure as failure:
        if str(failure) == "missing":
            return None
        raise


def look(call, *names) -> dict:
    """These orders first and then the account, so a fill in between shows up as a difference and not as agreement."""
    orders = {name: find(call, name) for name in names}
    return {**account(call), "orders": orders}


def send(call, name, fund, side, shares, limit, wait=time.sleep) -> dict:
    """Send one approved order. The same name is never filled twice, because Alpaca refuses a name it already has."""
    wanted = {"fund": fund, "side": side, "shares": shares, "limit": limit}

    def same(found):
        if {k: found[k] for k in wanted} != wanted:
            raise Failure("other")
        return found
    if found := find(call, name):
        return same(found)
    now = account(call)
    if not now["ready"]:
        raise Failure("blocked")
    if side == "sell" and Decimal(now["held"][fund]) < shares:
        raise Failure("short")
    body = {"symbol": FUNDS[fund], "qty": str(shares), "side": side, "type": "limit", "time_in_force": "day",
            "limit_price": f"{limit // 100}.{limit % 100:02}", "client_order_id": name, "extended_hours": False,
            "position_intent": "buy_to_open" if side == "buy" else "sell_to_close"}
    try:
        status, raw = call("POST", "/v2/orders", body=body)
        if status in (401, 429):
            raise Failure("auth" if status == 401 else "limit")
        if status == 200:
            return same(_order(raw, name))
        doubt = status not in (400, 403, 422)
    except (KeyError, TypeError, ValueError, ArithmeticError):
        doubt = True  # Alpaca answered, but not clearly.
    except Failure as failure:
        if str(failure) in ("auth", "limit", "other"):
            raise
        doubt = True
    # No clear yes. Alpaca may still have it, so ask under its name instead of sending again.
    wait(1)
    try:
        found = find(call, name)
    except (Failure, KeyError, TypeError, ValueError, ArithmeticError):
        raise Failure("unsure") from None
    if found:
        return same(found)
    raise Failure("unsure" if doubt else "refused")


def cancel(call, name) -> dict:
    """Ask Alpaca to cancel what is still open, then read what really happened. It may have been filled just before."""
    found = find(call, name)
    if found is None:
        raise Failure("missing")
    if found["state"] == "open":
        status, _ = call("DELETE", "/v2/orders/" + found["id"])
        if status in (401, 403, 429):
            raise Failure("limit" if status == 429 else "auth")
        found = find(call, name) or found
    return found


def checked(work, *args):
    try:
        return work(*args)
    except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError, InvalidOperation):
        raise Failure("response") from None


def _names(names):
    if len(names) > 10 or not all(NAME.fullmatch(n) for n in names):
        raise Failure("failed")
    return names


def _send(name, fund, side, shares, limit):
    if fund not in FUNDS or side not in ("buy", "sell") or not all(re.fullmatch(r"[1-9]\d{0,7}", n) for n in (shares, limit)) or int(shares) > MOST:
        raise Failure("failed")
    return checked(send, caller(KEY.read()), *_names([name]), fund, side, int(shares), int(limit))


if __name__ == "__main__":
    raise SystemExit(run({
        "look": lambda *names: checked(look, caller(KEY.read()), *_names(names)), "send": _send,
        "cancel": lambda name: checked(cancel, caller(KEY.read()), *_names([name]))}, ERRORS))
