"""Daily closing prices from EODHD, for the AI analyst only. Runs as a short-lived helper.

EODHD lets a person use AI tools on its data for their own analysis. These prices never fill an order.
"""
from __future__ import annotations

from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
import re
import sys
import time

# Isolated mode leaves this folder off the path. Add it last so it cannot shadow a system module.
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent))

from alpaca import FUNDS  # noqa: E402
from key_store import Failure  # noqa: E402
from price_net import Key, STORE, number, read_json, run  # noqa: E402
import stock_prices as market  # noqa: E402
from eodhd_budget import reserve  # noqa: E402

HOST = "eodhd.com"
YEAR = 364      # Days of history on the free plan
POSTED = 3600   # Seconds after the close before the day's price is expected
GAPS = 3        # Most sessions that may be missing, in all or at the end
ERRORS = {
    **STORE,
    "none": "No EODHD key is set up. The AI needs one to read real prices. Open Connections to add it.",
    "key": "That does not look like an EODHD key. Copy it again from your EODHD settings.",
    "auth": "EODHD did not accept the key. Check it in Connections.",
    "limit": "EODHD’s daily limit was reached. Try again tomorrow.",
    "budget": "Oracle could not check its saved EODHD request count. No request was sent. Check local storage.",
    "network": "Could not reach EODHD. Check the connection and try again.",
    "response": "EODHD sent a reply Oracle could not check. Nothing was saved.",
    "old": "EODHD’s closing prices are several days old. Nothing was saved.",
    "failed": "EODHD could not be read. Nothing was saved.",
}
KEY = Key("eodhd", key=(r"(?!demo$)[A-Za-z0-9.]{8,80}", "key"))


def getter(key):
    def get(path, **query):
        reserve()
        return read_json(HOST, path, {**query, "fmt": "json", "api_token": key}, {}, list)
    return get


def finished(now) -> date:
    """The last session whose closing price should be posted."""
    day = market.latest(now)
    return day if now >= market.stamp(day, market.closing(day)) + POSTED else market.before(day)


def _day(text, first, last) -> str:
    if type(text) is not str or date.fromisoformat(text).isoformat() != text or not str(first) <= text <= str(last):
        raise Failure("response")
    return text


def look(get, fund, now) -> dict:
    """A year of closing prices as traded, with every dividend and split in it."""
    try:
        last = finished(now)
        first, name = last - timedelta(days=YEAR), FUNDS[fund] + ".US"
        span = {"from": str(first), "to": str(last)}
        closes = [[_day(r["date"], first, last), round(number(r["close"]) * 100)] for r in get(f"/api/eod/{name}", **span, period="d", order="a")]
        days = [day for day, _ in closes]
        if not days or days != sorted(set(days)) or not all(price for _, price in closes) \
                or not all(market.session(date.fromisoformat(day)) for day in days):
            raise Failure("response")
        expected, day = [], date.fromisoformat(days[0])
        while day <= last:
            expected += [str(day)] * market.session(day)
            day += timedelta(days=1)
        if days[-1] < expected[-1 - GAPS:][0]:
            raise Failure("old")
        if len(expected) - len(days) > GAPS:
            raise Failure("response")
        paid, actions = {}, []
        for r in get(f"/api/div/{name}", **span):  # Amounts as paid, before any later split
            when = _day(r["date"], first, last)
            if r["currency"] != "USD":
                raise Failure("response")
            paid[when] = paid.get(when, 0) + number(r["unadjustedValue"])
        actions += [{"kind": "dividend", "day": when, "micros": int(each * 10 ** 6)}
                    for when, each in paid.items() if each * 10 ** 6 >= 1]
        for r in get(f"/api/splits/{name}", **span):
            new, old = re.fullmatch(r"(\d{1,9}(?:\.\d{1,9})?)/(\d{1,9}(?:\.\d{1,9})?)", r["split"]).groups()
            ratio = Fraction(new) / Fraction(old)
            if not ratio:
                raise Failure("response")
            actions.append({"kind": "split", "day": _day(r["date"], first, last), "new": ratio.numerator, "old": ratio.denominator})
        return {"closes": closes, "actions": sorted(actions, key=lambda a: a["day"])}
    except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError, IndexError):
        raise Failure("response") from None


def verify():
    """One small request, to learn whether EODHD accepts the key. It returns no price."""
    today = date.today()
    getter(KEY.read()["key"])(f"/api/eod/{FUNDS['us']}.US", **{"from": str(today - timedelta(days=7)), "to": str(today)})


if __name__ == "__main__":
    raise SystemExit(run({"status": KEY.status, "remove": KEY.remove, "verify": verify,
                          "look": lambda fund: look(getter(KEY.read()["key"]), fund, int(time.time()))}, ERRORS))
