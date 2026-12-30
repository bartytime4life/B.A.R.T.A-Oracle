"""Alpaca paper key and stock prices. Runs as a short-lived helper, apart from the server and the page.

It reads one address, data.alpaca.markets, and has no order route. It prints fixed codes, or prices
and fund events reduced to the fields Oracle uses. It never prints a key.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal, InvalidOperation
from fractions import Fraction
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

from key_store import Failure, PasswordStore, require_desktop_user  # noqa: E402
import stock_prices as market  # noqa: E402

HOST = "data.alpaca.markets"
MAX_BODY = 2 ** 20
FUNDS = {"us": "SPYM", "world": "VXUS", "bonds": "BND"}
SETTLED = 20 * 60   # Seconds after the close before the free plan has the closing price
AHEAD = 120         # Days. Events are listed by processing date, which can follow the day they take effect.
WIDEST = 100        # A gap over 1% of the price (100 in 10,000) is not a fair price.
ERRORS = {
    "platform": "Run Oracle as your normal Linux desktop user.",
    "none": "No Alpaca paper key is set up. Open Connections to add one.",
    "locked": "Your desktop password store is locked. Unlock it, then try again.",
    "store": "Could not reach the desktop password store. Check that it is running and the "
             "python3-gi and gir1.2-secret-1 packages are installed.",
    "id": "That is not a paper key ID. Paper key IDs start with PK. Never use a live trading key here.",
    "key": "That does not look like an Alpaca secret key. Copy it again, or make a new paper key.",
    "auth": "Alpaca did not accept the key. Make a new paper key, then replace it in Connections.",
    "limit": "Alpaca’s rate limit was reached. Wait a minute, then try again.",
    "network": "Could not reach Alpaca. Check the connection and try again.",
    "response": "Alpaca sent a reply Oracle could not check. Nothing was saved.",
    "quote": "Alpaca has no usable price for one of the funds. Trading may be halted. Nothing was saved.",
    "old": "Alpaca’s latest price for one of the funds is over a minute old. Trading may be halted. Nothing was saved.",
    "wide": "The gap between buying and selling prices is too wide to be fair. Nothing was saved. Try again soon.",
    "clock": "Alpaca’s prices are ahead of this computer’s clock. Check the clock.",
    "closing": "The free plan has closing prices about 20 minutes after the close. Try again then.",
    "event": "A fund had an event Oracle cannot handle, such as a merger into another fund. Nothing was saved.",
    "failed": "Alpaca could not be read. Nothing was saved.",
}


# The key. It is kept only in the desktop password store.

def check_key(ident: str, secret: str) -> tuple[str, str]:
    if not re.fullmatch(r"PK[A-Z0-9]{10,40}", ident):
        raise Failure("id")
    if not re.fullmatch(r"[A-Za-z0-9/+=_-]{30,100}", secret):
        raise Failure("key")
    return ident, secret


def credentials() -> tuple[str, str]:
    raw = PasswordStore("alpaca").read()
    try:
        value = json.loads(raw)
        if type(value) is not dict or set(value) != {"id", "key"}:
            raise Failure("key")
        return check_key(value["id"], value["key"])
    except (ValueError, TypeError, RecursionError):
        raise Failure("key") from None


def save(ident: str, secret: str):
    require_desktop_user()
    ident, secret = check_key(ident.strip(), secret.strip())
    data = json.dumps({"id": ident, "key": secret}).encode("ascii")
    PasswordStore("alpaca").write(data)
    if PasswordStore("alpaca").read() != data:
        raise Failure("store")


def status() -> dict:
    """Describe the key without revealing any part of it."""
    state = PasswordStore("alpaca").state()
    if state != "saved":
        raise Failure("none" if state == "absent" else "locked")
    credentials()
    return {"code": "saved"}


def remove():
    PasswordStore("alpaca").delete()


# Prices

def _object(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError
    return found


def getter(ident, secret):
    """Direct TLS to one address. No proxy, URL input, redirects or retries."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()

    def get(path, **query) -> dict:
        conn = HTTPSConnection(HOST, timeout=8, context=context)
        try:
            conn.request("GET", f"{path}?{urlencode(query)}", headers={
                "Accept": "application/json", "APCA-API-KEY-ID": ident, "APCA-API-SECRET-KEY": secret})
            with conn.getresponse() as response:
                if response.status in (401, 403):
                    raise Failure("auth")
                if response.status == 429:
                    raise Failure("limit")
                if response.status != 200 or response.headers.get("Content-Encoding", "identity") != "identity":
                    raise Failure("response")
                raw = response.read(MAX_BODY + 1)
        except (HTTPException, OSError):
            raise Failure("network") from None
        finally:
            conn.close()
        try:
            if len(raw) > MAX_BODY:
                raise ValueError
            value = json.loads(raw.decode("utf-8"), object_pairs_hook=_object, parse_float=Decimal)
            if type(value) is not dict:
                raise ValueError
            return value
        except (ValueError, RecursionError):
            raise Failure("response") from None
    return get


def _number(value) -> Decimal:
    if type(value) not in (int, Decimal) or not 0 <= value < 10 ** 9:
        raise Failure("response")
    return Decimal(value)


def _seconds(text) -> int:
    """RFC 3339 in UTC. Parts of a second are dropped, so a price never looks newer than it is."""
    found = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d{1,9})?Z", text if type(text) is str else "")
    if not found:
        raise Failure("response")
    return int(datetime.fromisoformat(found[1] + "+00:00").timestamp())


def _whole(price, rounding) -> int:
    return int((price * 100).to_integral_value(rounding))


def live(get, now, funds) -> dict:
    """The latest quote on IEX, one exchange. Prices are rounded against the account."""
    data, rows = get("/v2/stocks/snapshots", symbols=",".join(funds.values()), feed="iex", currency="USD"), {}
    for role, name in funds.items():
        quote = data[name]["latestQuote"]
        bid, ask = (_whole(_number(quote[k]), r) for k, r in (("bp", ROUND_FLOOR), ("ap", ROUND_CEILING)))
        sizes, when = [int(_number(quote[k])) for k in ("bs", "as")], _seconds(quote["t"])
        if when > now + 5:
            raise Failure("clock")
        if not bid or not ask or bid > ask:
            raise Failure("quote")
        if now - when > market.FRESH:
            raise Failure("old")
        if (ask - bid) * 10_000 > ask * WIDEST:
            raise Failure("wide")
        rows[role] = {"bid": bid, "ask": ask, "bidSize": sizes[0], "askSize": sizes[1], "time": when, "halted": False}
    return rows


def closed(get, now, funds) -> dict:
    """The last session's closing price from all US exchanges. Nothing is on offer, so nothing can fill."""
    day = market.latest(now)
    end = market.stamp(day, market.closing(day))
    if now < end + SETTLED:
        raise Failure("closing")
    # The free plan has this feed only up to 15 minutes ago.
    until = datetime.fromtimestamp(now - 16 * 60, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = get("/v2/stocks/bars", symbols=",".join(funds.values()), timeframe="1Day", start=str(day), end=until,
               adjustment="raw", feed="sip", currency="USD", limit=100)
    if data.get("next_page_token"):
        raise Failure("response")
    rows = {}
    for role, name in funds.items():
        found = [bar for bar in data["bars"].get(name, ()) if market.new_york_day(_seconds(bar["t"])) == day]
        if len(found) != 1:
            raise Failure("quote")
        price = _whole(_number(found[0]["c"]), ROUND_FLOOR)
        if not price:
            raise Failure("quote")
        rows[role] = {"bid": price, "ask": price, "bidSize": 0, "askSize": 0, "time": end, "halted": False}
    return rows


def _day(text) -> str:
    if type(text) is not str or date.fromisoformat(text).isoformat() != text:
        raise Failure("response")
    return text


def events(get, first: date, today: date) -> list:
    """Dividends, splits and closures that took effect after the first day, up to today."""
    data = get("/v1/corporate-actions", symbols=",".join(FUNDS.values()), start=str(first),
               end=str(today + timedelta(days=AHEAD)), limit=1000)
    if data.get("next_page_token"):
        raise Failure("response")
    roles, paid, rows = {name: role for role, name in FUNDS.items()}, {}, []
    for kind, found in data["corporate_actions"].items():
        for a in found:
            # In a merger only the fund that disappears matters here.
            name = next((a[k] for k in ("symbol", "old_symbol", "acquiree_symbol", "source_symbol") if k in a), None)
            if name not in roles:
                continue
            role = roles[name]
            day = _day(a.get("ex_date") or a.get("effective_date") or a["process_date"])
            if not str(first) < day <= str(today):
                continue
            if kind == "cash_dividends":  # A fund can pay income and gains on the same day.
                paid[role, day] = paid.get((role, day), 0) + _number(a["rate"])
            elif kind in ("forward_splits", "reverse_splits"):
                ratio = Fraction(_number(a["new_rate"])) / Fraction(_number(a["old_rate"]))
                if not ratio:
                    raise Failure("response")
                rows.append({"fund": role, "kind": "split", "day": day, "new": ratio.numerator, "old": ratio.denominator})
            elif kind in ("cash_mergers", "redemptions", "worthless_removals"):
                each = 0 if kind == "worthless_removals" else int(_number(a["rate"]) * 10 ** 6)
                rows.append({"fund": role, "kind": "closed", "day": day, "micros": each})
            else:
                raise Failure("event")
    rows += [{"fund": role, "kind": "dividend", "day": day, "micros": int(rate * 10 ** 6)}
             for (role, day), rate in paid.items() if rate * 10 ** 6 >= 1]
    return rows


def look(get, first, now) -> dict:
    """Everything one price check needs. `first` is the account's first day, or None for a new account."""
    try:
        actions = events(get, first, market.latest(now)) if first else []
        gone = {a["fund"] for a in actions if a["kind"] == "closed"}
        funds = {role: name for role, name in FUNDS.items() if role not in gone}
        quotes = (live if market.is_open(now) else closed)(get, now, funds) if funds else {}
        return {"quotes": quotes, "actions": actions}
    except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError, InvalidOperation):
        raise Failure("response") from None


def verify(get):
    """One small request, to learn whether Alpaca accepts the key. It returns no price."""
    if type(get("/v2/stocks/snapshots", symbols=FUNDS["us"], feed="iex").get(FUNDS["us"])) is not dict:
        raise Failure("response")


def main() -> int:
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        require_desktop_user()
        command, *rest = sys.argv[1:] or [""]
        if command in ("status", "remove", "verify") and not rest:
            result = verify(getter(*credentials())) if command == "verify" else {"status": status, "remove": remove}[command]()
        elif command == "look" and len(rest) == 1:
            first = None if rest[0] == "new" else date.fromisoformat(rest[0])
            result = look(getter(*credentials()), first, int(time.time()))
        else:
            raise Failure("failed")
        print(json.dumps(result or {}))
        return 0
    except Exception as exc:
        code = str(exc) if isinstance(exc, Failure) and str(exc) in ERRORS else "failed"
        print(code, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
