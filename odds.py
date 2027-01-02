"""What Kalshi's traders expect, for the owner's own screen beside their own Kalshi trading.

Everything stays in memory and is gone when Oracle closes. Kalshi's agreement limits its data to a member's own trading,
so nothing here is saved, exported or sent on. No AI, forecast, arena question, plan or order reads it.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import threading
import time

import feeds
from kalshi import CANDLE_MARKETS, Unavailable
import stock_prices as market
import stock_public

INDEX, INDEX_NAME = "SPY", "S&P 500 fund (SPY)"
RECESSION = "recession"
# What to read, and which of its events: this year's, or the next one to close.
SERIES = {RECESSION: ("KXRECSSNBER", "-{yy}"), "index": ("KXINXY", "-{yy}DEC31"), "growth": ("KXGDP", ""),
          "jobs": ("KXU3", ""), "prices": ("KXCPI", ""), "rates": ("KXFED", "")}
DAY = 86400
BACK = 45 * DAY     # Enough to look a month back across a quiet week
LONG = 300 * DAY    # Hourly prices of one contract, to put beside a stock's closes
AGAIN = 600         # Seconds before the same things are asked for again
NO_PRICES = "Real prices need the Linux desktop app and its Alpaca key."


def choose(markets, ending: str) -> list:
    """The contracts of one event."""
    if ending:
        markets = [m for m in markets if ending in m["event"]]
    return [m for m in markets if m["event"] == markets[0]["event"]]  # The list starts with the first to close.


def curve(rows) -> dict:
    """The gap between ten-year and three-month Treasury yields, averaged over the last month of business days."""
    ten, three = feeds.FIELDS.index("BC_10YEAR"), feeds.FIELDS.index("BC_3MONTH")
    last = rows[-21:]
    return {"gap": round(sum(r["values"][ten] - r["values"][three] for r in last) / len(last), 3), "through": last[-1]["date"]}


def sessions(closes) -> list:
    """[day, closing price, time of the close] for every session between the first and last, with None where a price is missing."""
    known, day, last, rows = dict(closes), date.fromisoformat(closes[0][0]), date.fromisoformat(closes[-1][0]), []
    while day <= last:
        if market.session(day):
            rows.append([str(day), known.get(str(day)), market.stamp(day, market.closing(day))])
        day = date.fromordinal(day.toordinal() + 1)
    return rows


class Odds:
    ACTIONS = frozenset({"odds", "oddsLoad", "oddsFirst"})

    def __init__(self, reader, moves, prices=None, yields=stock_public.treasury):
        """`prices` gives a year of closing prices, or is None where no key can be kept."""
        self.reader, self.moves, self.prices, self.yields = reader, moves, prices, yields
        self._busy, self._kept = threading.Lock(), {}

    now = staticmethod(lambda: int(time.time()))

    def dispatch(self, action, p) -> dict:
        if action == "odds" and not p:
            return {"companies": self.moves.dispatch("moves", {})["companies"], "prices": self.prices is not None}
        first = action == "oddsFirst" and set(p) == {"cik", "optIn"} and type(p["cik"]) is str
        if not (first or action == "oddsLoad" and set(p) == {"optIn"}) or p["optIn"] is not True:
            raise ValueError("Unexpected request.")
        if first and self.prices is None:
            raise ValueError(NO_PRICES)
        if not self._busy.acquire(blocking=False):
            raise ValueError("Oracle is already asking. Try again in a moment.")
        try:
            return self._first(p["cik"]) if first else self._once("load", self._load)
        finally:
            self._busy.release()

    def _once(self, key, work):
        kept = self._kept.get(key)
        if kept is None or self.now() - kept[0] >= AGAIN:
            kept = self._kept[key] = (self.now(), work())
        return kept[1]

    def _load(self) -> dict:
        now, signals = self.now(), {}
        yy = f"{market.new_york_day(now).year % 100:02}"
        for key, (series, ending) in SERIES.items():
            found = {"series": series, "event": None, "close": None, "title": "", "rows": [], "problem": ""}
            signals[key] = found
            try:
                listed = self.reader.read({"series": series, "optIn": True})
                rows = choose(listed["markets"], ending.format(yy=yy))
                if not rows:
                    found["problem"] = "Kalshi has no open market for this now."
                elif listed["partial"]:
                    found["problem"] = "Kalshi lists too many contracts to read them all."
                else:
                    found.update(event=rows[0]["event"], close=rows[0]["close"], title=rows[0]["title"],
                                 rows=[{"past": [], **{k: m[k] for k in ("ticker", "label", "strike", "bid", "ask")}} for m in rows])
            except Unavailable as problem:
                found["problem"] = str(problem)
        if not any(s["rows"] for s in signals.values()):
            raise Unavailable(next(s["problem"] for s in signals.values()))
        every, past, problem = [r for s in signals.values() for r in s["rows"]], {}, ""
        for k in range(0, len(every), CANDLE_MARKETS):
            try:
                past.update(self.reader.past([r["ticker"] for r in every[k:k + CANDLE_MARKETS]], now - BACK, now, 1440))
            except Unavailable as found:
                problem = str(found)
                break
        for row in every:
            row["past"] = past.get(row["ticker"], [])
        try:
            bonds = curve(self.yields(datetime.fromtimestamp(now, timezone.utc).date()))
        except Exception:  # A network, format or age problem. The reason may hold the site's own text.
            bonds = None
        return {"received": now, "signals": signals, "problem": problem, "bonds": bonds}

    def _first(self, cik) -> dict:
        """The recession contract's past year beside the closes of one stock, or of the market."""
        company = None
        if cik:
            company = next((c for c in self.moves.dispatch("moves", {})["companies"] if c["cik"] == cik), None)
            if company is None:
                raise ValueError("Follow this company first.")
        rows = self._once("load", self._load)["signals"][RECESSION]["rows"]
        if len(rows) != 1:
            raise ValueError("Kalshi has no single recession contract open now.")
        ticker, now = rows[0]["ticker"], self.now()
        odds = self._once("long", lambda: self.reader.past([ticker], now - LONG, now, 60)).get(ticker, [])
        symbol = company["ticker"].replace("-", ".") if company else INDEX
        closes = self._once(("prices", symbol), lambda: self.prices([symbol]))[symbol]
        if not closes:
            raise ValueError("Alpaca has no prices for this company.")
        return {"cik": cik, "name": company["name"] if company else INDEX_NAME, "odds": odds, "days": sessions(closes)}
