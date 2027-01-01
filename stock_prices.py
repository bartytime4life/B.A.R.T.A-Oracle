"""US market hours, and the price interface behind the managed account.

A price feed has `id`, `real`, `names`, `source` and `look`. A history feed, which the AI may read, has
`id`, `source`, `load`, `closes` and `actions`. `look` and `load` are called before the ledger is locked,
so that a slow reply cannot hold up the stop button. Invented is both. Real prices use their own ledger file, so that the two never mix.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
import hashlib
from statistics import NormalDist
import threading

from nyc_high import _new_york

OPEN, CLOSE, EARLY = (9, 30), (16, 0), (13, 0)
FRESH = 60  # An order fills only on a quote this recent, in seconds.


def _nth(year, month, weekday, n) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _easter(year) -> date:
    a, b, c = year % 19, year // 100, year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    month, day = divmod(h + k - 7 * m + 114, 31)
    return date(year, month, day + 1)


@lru_cache
def holidays(year) -> frozenset:
    """NYSE holidays by its standing rules. A special closing is not known here."""
    may = date(year, 5, 31)
    days = {_nth(year, 1, 0, 3), _nth(year, 2, 0, 3), _easter(year) - timedelta(days=2),
            may - timedelta(days=may.weekday()), _nth(year, 9, 0, 1), _nth(year, 11, 3, 4)}
    for month, day in ((1, 1), (6, 19), (7, 4), (12, 25)):
        found = date(year, month, day)
        if found.weekday() == 6:
            days.add(found + timedelta(days=1))
        elif found.weekday() == 5:
            if month != 1:  # A Saturday New Year's Day is not observed.
                days.add(found - timedelta(days=1))
        else:
            days.add(found)
    return frozenset(days)


def session(day: date) -> bool:
    return day.weekday() < 5 and day not in holidays(day.year)


def closing(day: date) -> tuple:
    early = (day == _nth(day.year, 11, 3, 4) + timedelta(days=1)
             or (day.month, day.day) in ((7, 3), (12, 24)) and day.weekday() < 4)
    return EARLY if early else CLOSE


def stamp(day: date, at: tuple) -> int:
    """New York clock time to seconds since 1970."""
    for offset in (4, 5):
        guess = int(datetime(day.year, day.month, day.day, *at, tzinfo=timezone.utc).timestamp()) + offset * 3600
        local = _new_york(guess)
        if (local.date(), (local.hour, local.minute)) == (day, at):
            return guess
    raise ValueError("Unknown New York time.")


def new_york_day(now: int) -> date:
    return _new_york(now).date()


def is_open(now: int) -> bool:
    day = _new_york(now).date()
    return session(day) and stamp(day, OPEN) <= now < stamp(day, closing(day))


def latest(now: int) -> date:
    """The current session, or the last one that has opened."""
    day = _new_york(now).date()
    while not session(day) or stamp(day, OPEN) > now:
        day -= timedelta(days=1)
    return day


def next_close(now: int) -> int:
    day = _new_york(now).date()
    while not session(day) or stamp(day, closing(day)) <= now:
        day += timedelta(days=1)
    return stamp(day, closing(day))


def before(day: date) -> date:
    """The session just before this one."""
    day -= timedelta(days=1)
    while not session(day):
        day -= timedelta(days=1)
    return day


def after(day: date, sessions: int) -> date:
    """The session this many trading days later."""
    while sessions:
        day += timedelta(days=1)
        sessions -= session(day)
    return day


def weekly(day: date) -> date:
    """The first trading day of that day's week."""
    first = day - timedelta(days=day.weekday())
    while not session(first):
        first += timedelta(days=1)
    return first


def next_weekly(now: int) -> date:
    """The first trading day of this week, or of the next week once it has closed."""
    day = weekly(new_york_day(now))
    return day if now < stamp(day, closing(day)) else weekly(day + timedelta(days=7))


class Invented:
    """Made-up prices for made-up funds. The same date always gives the same price."""
    id, real, source = "invented-1", False, "Oracle's invented prices"
    names = {"us": "DEMO-US", "world": "DEMO-WORLD", "bonds": "DEMO-BONDS"}
    START = date(2025, 1, 2)
    #         first price, daily drift, daily spread, quarterly payout
    SHAPE = {"us": (12_000, .0003, .010, .003), "world": (6_000, .0002, .011, .007),
             "bonds": (8_000, .0001, .003, .010)}

    def __init__(self):
        self._paths, self._busy = {role: [] for role in self.SHAPE}, threading.Lock()

    def load(self, fund, now):
        """Nothing to fetch."""

    def look(self, first, now) -> dict:
        """Quotes, plus every dividend, split or closure after the account's first day."""
        return {"quotes": self.quotes(now), "actions": [] if first is None else [
            {"fund": fund, **a} for fund in self.names for a in self.actions(fund, first, latest(now))]}

    @staticmethod
    def _draw(*parts) -> float:
        raw = hashlib.sha256(":".join(map(str, parts)).encode()).digest()
        return (int.from_bytes(raw[:6], "big") + .5) / 2 ** 48

    def _path(self, role, through) -> list:
        """[day, close in cents, payout in microdollars] for every session through that day."""
        with self._busy:
            return self._extend(role, through)

    def _extend(self, role, through) -> list:
        first, drift, spread, payout = self.SHAPE[role]
        path = self._paths[role]
        day = path[-1][0] + timedelta(days=1) if path else self.START
        while day <= through:
            if session(day):
                price = path[-1][1] if path else first
                paid = 0
                if day.month % 3 == 0 and day.day >= 20 and not any(
                        p[2] for p in path[-15:] if p[0].month == day.month):
                    paid = round(price * payout) * 10_000
                change = drift + spread * NormalDist().inv_cdf(self._draw(self.id, role, day))
                path.append([day, max(100, round(price * (1 + change)) - paid // 10_000), paid])
            day += timedelta(days=1)
        return [p for p in path if p[0] <= through]

    def quotes(self, now) -> dict:
        day = latest(now)
        begins, ends = stamp(day, OPEN), stamp(day, closing(day))
        minute = min(now, ends) // 60
        rows = {}
        for role in self.SHAPE:
            before, today = self._path(role, day)[-2:]
            start = before[1] - today[2] // 10_000
            middle = start + round((today[1] - start) * (minute * 60 - begins) / (ends - begins))
            rows[role] = {"bid": middle - 1, "ask": middle + 1, "time": min(now, ends), "halted": False,
                          **{size: 100 + int(900 * self._draw(self.id, role, size, minute))
                             for size in ("bidSize", "askSize")}}
        return rows

    def actions(self, role, after, through) -> list:
        """Dividends, splits and closures by the day they take effect."""
        return [{"kind": "dividend", "day": str(day), "micros": paid}
                for day, _, paid in self._path(role, through) if paid and day > after]

    def closes(self, role, now) -> list:
        """Finished sessions only, so today's close is never seen early."""
        day = latest(now)
        if stamp(day, closing(day)) > now:
            day -= timedelta(days=1)
        return [[str(p[0]), p[1]] for p in self._path(role, day)]
