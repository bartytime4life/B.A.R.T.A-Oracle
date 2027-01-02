"""On-demand Kalshi public snapshots and an isolated opt-in balance reader. No orders."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from http.client import HTTPException
import json
import re
import threading
from time import monotonic
from urllib import error, parse, request

MARKETS = "https://external-api-read.kalshi.com/trade-api/v2/markets"
SERIES_URL = "https://external-api-read.kalshi.com/trade-api/v2/series"
PAGE_SIZE = 500
MAX_PAGES = 3
MAX_BYTES = 2 * 1024 * 1024
CANDLE_BYTES = 8 * 1024 * 1024
CANDLE_MARKETS, CANDLES = 100, 10_000  # The most Kalshi gives in one reply
DEPTH = 5
DOLLAR = 10_000  # Prices in $0.0001 units. Never round to a whole cent.
SERIES = re.compile(r"[A-Z0-9][A-Z0-9_-]{0,63}")
TICKER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,159}")


class Unavailable(Exception):
    """Only fixed, operator-safe messages cross the loopback API."""


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _check(condition):
    if not condition:
        raise Unavailable("Unexpected Kalshi data. Discarded the snapshot.")


def _unique(pairs):
    obj = dict(pairs)
    _check(len(obj) == len(pairs))
    return obj


def _get(url: str, most: int = MAX_BYTES) -> dict:
    req = request.Request(url, method="GET", headers={
        "Accept": "application/json", "User-Agent": "BARTA-Oracle/1.0"})
    with request.build_opener(_NoRedirect()).open(req, timeout=8) as response:
        _check(response.status == 200 and response.geturl() == url and
               response.headers.get_content_type() == "application/json")
        data = response.read(most + 1)
    _check(0 < len(data) <= most)
    obj = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
    _check(type(obj) is dict)
    return obj


def _price(value) -> int:
    _check(isinstance(value, str) and re.fullmatch(r"[01](?:\.[0-9]{1,4})?", value))
    units = int(Decimal(value) * DOLLAR)
    _check(0 <= units <= DOLLAR)
    return units


def _quantity(value) -> str:
    _check(isinstance(value, str) and re.fullmatch(r"[0-9]{1,20}(?:\.[0-9]{1,2})?", value))
    return value


def _text(value, limit=512) -> str:
    _check(isinstance(value, str) and len(value) <= limit)
    return value


def _side(row: dict, side: str) -> int | None:
    opposite = "ask" if side == "bid" else "bid"
    price = _price(row[f"yes_{side}_dollars"])
    _check(price + _price(row[f"no_{opposite}_dollars"]) == DOLLAR)
    # The market list uses 0/1 with zero size for absent levels.
    size = row.get(f"yes_{side}_size_fp")
    if size is not None and not Decimal(_quantity(size)):
        return None
    return price if 0 < price < DOLLAR else None


def _strike(row: dict) -> list | None:
    """Comparison and bounds as Kalshi lists them, or None when there is nothing to compare."""
    kind, floor, cap = row.get("strike_type"), row.get("floor_strike"), row.get("cap_strike")
    if kind is None:
        return None
    _check(isinstance(kind, str) and len(kind) <= 64
           and all(v is None or type(v) in (int, float) and abs(v) < 1e12 for v in (floor, cap)))
    return [kind, floor, cap]


def _market(row: dict, series: str) -> dict:
    _check(type(row) is dict and row.get("market_type") == "binary"
           and row.get("status") == "active" and _price(row["notional_value_dollars"]) == DOLLAR)
    ticker, event = _text(row["ticker"]), _text(row["event_ticker"])
    _check(TICKER.fullmatch(ticker) and TICKER.fullmatch(event)
           and event.startswith(series + "-") and ticker.startswith(event + "-"))
    close = datetime.fromisoformat(_text(row["close_time"]).replace("Z", "+00:00"))
    _check(close.tzinfo is not None)
    expected = row.get("expected_expiration_time")
    if expected:
        expected = datetime.fromisoformat(_text(expected).replace("Z", "+00:00"))
        _check(expected.tzinfo is not None)
        expected = expected.astimezone(timezone.utc).isoformat()
    bid, ask = _side(row, "bid"), _side(row, "ask")
    _check(bid is None or ask is None or bid < ask)
    return {
        "ticker": ticker, "event": event, "expected": expected or None, "close": close.astimezone(timezone.utc).isoformat(),
        "title": _text(row.get("title", "")), "label": _text(row.get("yes_sub_title", "")),
        "primary": _text(row.get("rules_primary", ""), 8192),
        "secondary": _text(row.get("rules_secondary", ""), 8192),
        "strike": _strike(row),
        "bid": bid, "ask": ask, "volume24h": _quantity(row["volume_24h_fp"]),
        "openInterest": _quantity(row["open_interest_fp"]),
    }


def _listing(series: str) -> dict:
    params = {"series_ticker": series, "status": "open", "limit": PAGE_SIZE}
    markets, cursors = {}, set()
    for _ in range(MAX_PAGES):
        page = _get(MARKETS + "?" + parse.urlencode(params))
        rows = page["markets"]
        _check(type(rows) is list and len(rows) <= PAGE_SIZE)
        for row in rows:
            market = _market(row, series)
            ticker = market["ticker"]
            _check(ticker not in markets or markets[ticker] == market)
            markets[ticker] = market
        cursor = _text(page["cursor"], 2048)
        if not cursor:
            break
        _check(cursor not in cursors and rows)
        cursors.add(cursor)
        params["cursor"] = cursor
    now = _now()
    # A cached "open" listing can still contain contracts past scheduled close.
    active = [m for m in markets.values() if datetime.fromisoformat(m["close"]) > now]
    active.sort(key=lambda m: (m["close"], m["event"], m["ticker"]))
    return {"series": series, "markets": active, "partial": bool(cursor),
            "excluded": len(markets) - len(active), "received": now.isoformat()}


def _levels(rows) -> list:
    _check(type(rows) is list and len(rows) <= DEPTH)
    bids = []
    for pair in rows:
        _check(type(pair) is list and len(pair) == 2)
        price, size = _price(pair[0]), _quantity(pair[1])
        _check(0 < price < DOLLAR and Decimal(size) > 0 and
               (not bids or price > bids[-1][0]))
        bids.append([price, size])
    return bids[::-1]


def _book(ticker: str) -> dict:
    data = _get(f"{MARKETS}/{ticker}/orderbook?depth={DEPTH}")["orderbook_fp"]
    _check(type(data) is dict)
    yes, no = _levels(data["yes_dollars"]), _levels(data["no_dollars"])
    _check(not yes or not no or yes[0][0] + no[0][0] < DOLLAR)
    return {"ticker": ticker, "yes": yes, "no": no, "received": _now().isoformat()}


def _single(ticker: str) -> dict:
    row = _get(f"{MARKETS}/{ticker}")["market"]
    _check(type(row) is dict and row.get("ticker") == ticker)
    return row


def _multiplier(series: str) -> int:
    """Taker fee multiplier in hundredths. Only the general quadratic formula is modeled."""
    row = _get(f"{SERIES_URL}/{series}")["series"]
    _check(type(row) is dict and row.get("ticker") == series)
    value = row["fee_multiplier"]
    _check(type(value) in (int, float))
    scaled = Decimal(str(value)) * 100
    if (row["fee_type"] not in ("quadratic", "quadratic_with_maker_fees", "quadratic_with_combo_maker_fees")
            or scaled != scaled.to_integral_value() or not 0 <= scaled <= 1000):
        raise Unavailable("Oracle cannot model this contract's fees, so it cannot be used for paper orders.")
    return int(scaled)


def _quote(ticker: str) -> dict:
    """One contract, its fee multiplier and its book. The book is read last so it is the freshest."""
    row = _single(ticker)
    if row.get("status") != "active":
        raise Unavailable("This contract is not open for trading.")
    series = ticker.split("-")[0]
    market = _market(row, series)
    return {"market": market, "multiplier": _multiplier(series), "book": _book(ticker)}


def _series(series: str) -> dict:
    """Every open contract of one series, with its fee multiplier."""
    return {"multiplier": _multiplier(series), **_listing(series)}


def _result(ticker: str) -> dict:
    """The official result, only once Kalshi has finished settling the contract."""
    row = _single(ticker)
    status = _text(row["status"], 32)
    if status != "finalized":
        return {"ticker": ticker, "status": status, "value": None}
    _check(_price(row["notional_value_dollars"]) == DOLLAR)
    value, result = _price(row["settlement_value_dollars"]), row["result"]
    _check(result == "scalar" or (result, value) in (("yes", DOLLAR), ("no", 0)))
    return {"ticker": ticker, "status": status, "value": value}


def _chance(value) -> float | None:
    """A past price in dollars, or None where there was none."""
    if value is None:
        return None
    _check(isinstance(value, str) and re.fullmatch(r"[01](?:\.[0-9]{1,6})?", value) and float(value) <= 1)
    return float(value)


def _past(asked) -> dict:
    """Past bids and asks by contract: [end of the period, Yes bid, Yes ask], oldest first."""
    tickers, start, end, minutes = asked
    page = _get(MARKETS + "/candlesticks?" + parse.urlencode(
        {"market_tickers": ",".join(tickers), "start_ts": start, "end_ts": end, "period_interval": minutes}), CANDLE_BYTES)
    _check(type(page["markets"]) is list)
    found = {}
    for market in page["markets"]:
        ticker, rows = market["market_ticker"], []
        _check(ticker in tickers and ticker not in found and type(market["candlesticks"]) is list)
        for candle in market["candlesticks"]:
            at = candle["end_period_ts"]
            _check(type(at) is int and start <= at <= end + 60 * minutes and (not rows or at > rows[-1][0]))
            if at <= end:  # A later one is not over yet.
                rows.append([at, _chance(candle["yes_bid"]["close_dollars"]), _chance(candle["yes_ask"]["close_dollars"])])
        found[ticker] = rows
    return found


class KalshiReader:
    """One request at a time per server. Never retry in the background."""

    def __init__(self):
        self._lock = threading.Lock()
        self._next = 0.0
        self._backoff = 2

    def read(self, payload: dict) -> dict:
        if payload.get("optIn") is not True:
            raise ValueError("Explicit Kalshi request required.")
        if set(payload) == {"series", "optIn"}:
            key, pattern, fetch = "series", SERIES, _listing
        elif set(payload) == {"ticker", "optIn"}:
            key, pattern, fetch = "ticker", TICKER, _book
        else:
            raise ValueError("Choose one Kalshi series or contract.")
        value = payload[key]
        if not isinstance(value, str) or not pattern.fullmatch(value):
            raise ValueError("Invalid Kalshi ticker.")
        return self._run(fetch, value)

    def quote(self, ticker: str) -> dict:
        return self._contract(_quote, ticker)

    def series(self, series: str) -> dict:
        if not isinstance(series, str) or not SERIES.fullmatch(series):
            raise ValueError("Invalid Kalshi ticker.")
        return self._run(_series, series)

    def past(self, tickers, start: int, end: int, minutes: int) -> dict:
        """Past prices for the owner's screen. They are never saved."""
        if (not 1 <= len(tickers) <= CANDLE_MARKETS or len(set(tickers)) != len(tickers) or minutes not in (60, 1440)
                or not all(isinstance(t, str) and TICKER.fullmatch(t) for t in tickers)
                or not 0 < (end - start) // (60 * minutes) * len(tickers) <= CANDLES):
            raise ValueError("Too many past prices at once.")
        return self._run(_past, (tickers, start, end, minutes))

    def result(self, ticker: str) -> dict:
        return self._contract(_result, ticker)

    def _contract(self, fetch, ticker) -> dict:
        if not isinstance(ticker, str) or not TICKER.fullmatch(ticker):
            raise ValueError("Invalid Kalshi ticker.")
        return self._run(fetch, ticker)

    def _run(self, fetch, value) -> dict:
        if not self._lock.acquire(blocking=False):
            raise Unavailable("A Kalshi request is already in progress.")
        try:
            if monotonic() < self._next:
                raise Unavailable("Please wait before requesting another Kalshi snapshot.")
            try:
                result = fetch(value)
            except error.HTTPError as exc:
                exc.close()
                if exc.code == 429 or 500 <= exc.code < 600:
                    self._pause()
                if exc.code == 429:
                    raise Unavailable("Kalshi rate limit reached. Wait before retrying.") from None
                raise Unavailable(f"Kalshi returned HTTP {exc.code}. No data loaded.") from None
            except (OSError, HTTPException):
                self._pause()
                raise Unavailable("Could not reach Kalshi. Check the connection and try later.") from None
            except (KeyError, ValueError, TypeError, OverflowError, RecursionError):
                raise Unavailable("Invalid Kalshi response. Discarded the snapshot.") from None
            self._backoff = 2
            return result
        finally:
            self._lock.release()

    def _pause(self):
        self._next = monotonic() + self._backoff
        self._backoff = min(self._backoff * 2, 60)


class BalanceReader:
    """Opt-in Linux reader. Only the short-lived helper opens the saved key."""

    def __init__(self):
        self._lock = threading.Lock()
        self._next = 0.0

    def cooldown(self) -> int:
        import math
        return max(0, math.ceil(self._next - monotonic()))

    def read(self, payload: dict, *, verify_only: bool = False) -> dict:
        if (set(payload) != {"optIn", "readOnlyConfirmed"} or payload["optIn"] is not True
                or payload["readOnlyConfirmed"] is not True):
            raise ValueError("Confirm one read-only production balance request.")
        if not self._lock.acquire(blocking=False):
            raise Unavailable("A balance check is already in progress.")
        try:
            if monotonic() < self._next:
                raise Unavailable("Please wait before another balance check.")
            self._next = monotonic() + 2
            return self._request(verify_only)
        finally:
            self._lock.release()

    def _request(self, verify_only: bool) -> dict:
        from pathlib import Path
        import subprocess
        import sys
        from connections import helper_env
        from kalshi_balance import ERRORS, VERIFIED

        helper = Path(__file__).resolve().with_name("kalshi_balance.py")
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-B", str(helper), "--read-only-confirmed",
                 "--verify" if verify_only else "--snapshot"],
                stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=False,
                env=helper_env())
            if proc.returncode:
                code = proc.stderr.decode("ascii").strip()
                if verify_only:
                    code = next((k for k, msg in ERRORS.items() if msg == code), "failed")
                if code == "limit":
                    self._next = monotonic() + 60
                raise Unavailable(ERRORS.get(code, ERRORS["failed"]))
            if verify_only:
                if proc.stdout.decode("utf-8").strip() != VERIFIED:
                    raise Unavailable(ERRORS["failed"])
                return {"verified": True}
            result = json.loads(proc.stdout, object_pairs_hook=_unique)
            if (type(result) is not dict or set(result) != {"available", "portfolio", "updated", "received"}
                    or any(not isinstance(result[k], str) or
                           not re.fullmatch(r"-?[0-9]{1,18}\.[0-9]{2,4}", result[k])
                           for k in ("available", "portfolio"))):
                raise Unavailable(ERRORS["response"])
            for k in ("updated", "received"):
                if k == "updated" and result[k] is None:
                    continue
                dt = datetime.fromisoformat(result[k])
                if dt.tzinfo != timezone.utc or dt.isoformat() != result[k]:
                    raise Unavailable(ERRORS["response"])
            return result
        except (subprocess.SubprocessError, OSError, ValueError, TypeError, RecursionError):
            raise Unavailable(ERRORS["failed"]) from None
