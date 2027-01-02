"""What four simple, published investing rules say this month, for the owner's own screen.

They are the rules of the finished allocation study, unchanged: each looks only at prices through the end of the month
before last and picks a share for stocks. They make no forecast and no order. Prices come from Alpaca with the owner's
key and stay in memory. No AI, forecast, arena question or test reads this, and Alpaca's prices are never used on an AI.
"""
from __future__ import annotations

from datetime import date, timedelta
import threading
import time

import allocation
import stock_prices as market

STOCKS, BILLS = "SPY", "BIL"  # An S&P 500 fund, and a fund of one to three month US Treasury bills
RULES = ("Trend", "Momentum", "Volatility", "Blend")
AGAIN = 600  # Seconds before the same prices are asked for again
SHORT = "Alpaca has too few months of prices for these rules."


def month_ends(rows) -> dict:
    """The last closing price of each month that is over, by month."""
    last = {}
    for day, price in rows:
        last[int(day[:4]) * 100 + int(day[5:7])] = price
    return dict(list(last.items())[:-1])


def today(stocks, bills, now: int) -> dict:
    """The share each rule gives to stocks for the current month, with the facts it used."""
    day = market.new_york_day(now)
    this = day.year * 100 + day.month
    ends = [{m: p for m, p in month_ends(rows + [[str(day), 0]]).items() if m < this} for rows in (stocks, bills)]
    months = list(allocation.months(*_span(this)))  # Fourteen months, ending with the month before last, plus the last one
    if any(m not in e for m in months[:-1] for e in ends):
        raise ValueError(SHORT)
    level = [ends[0][m] for m in months[:-1]]
    change = [[e[b] / e[a] - 1 for a, b in zip(months[:-2], months[1:-1])] for e in ends]
    # The study's own function picks the shares. The last two months are fillers it never looks at.
    series = {m: pair for m, pair in zip([*months[1:-1], months[-1], this], [*zip(*change), (0., 0.), (0., 0.)])}
    picks = dict(zip(allocation.RULES, allocation.signals(series)[this]))
    average, year = sum(level[-10:]) / 10, level[-1] / level[-13] - 1
    cash = 1.
    for r in change[1][-12:]:
        cash *= 1 + r
    swing = allocation.stdev(change[0][-12:]) * 12 ** .5
    return {"month": this, "through": months[-2], "rules": {r: round(picks[r], 4) for r in RULES},
            "levels": [[m, round(100 * p / level[0], 2)] for m, p in zip(months[-12:-1], level[-11:])],
            "average": round(100 * average / level[0], 2), "year": round(year, 4), "cash": round(cash - 1, 4), "swing": round(swing, 4)}


def _span(this: int):
    def back(m, n):
        whole = m // 100 * 12 + m % 100 - 1 - n
        return whole // 12 * 100 + whole % 12 + 1
    return back(this, 14), back(this, 1)


class Strategies:
    ACTIONS = frozenset({"strategyToday"})

    def __init__(self, prices=None):
        """`prices` gives about fifteen months of closing prices, or is None where no key can be kept."""
        self.prices, self._busy, self._kept = prices, threading.Lock(), None

    now = staticmethod(lambda: int(time.time()))

    def dispatch(self, action, p) -> dict:
        if action not in self.ACTIONS or p != {"optIn": True}:
            raise ValueError("Unexpected request.")
        if self.prices is None:
            raise ValueError("Real prices need the Linux desktop app and its Alpaca key.")
        if not self._busy.acquire(blocking=False):
            raise ValueError("Oracle is already reading prices. Try again in a moment.")
        try:
            now = self.now()
            if self._kept is None or now - self._kept[0] >= AGAIN:
                rows = self.prices([STOCKS, BILLS])
                self._kept = now, today(rows[STOCKS], rows[BILLS], now)
            return self._kept[1]
        finally:
            self._busy.release()
