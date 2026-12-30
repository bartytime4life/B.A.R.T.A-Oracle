"""Dated evidence for the AI analyst, and what happened afterwards.

Every item was public before the forecast, and carries its date and source. Kalshi data, the owner's
account and the sealed studies are never read here.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from fractions import Fraction
import math
import re
from statistics import stdev

import stock_prices as market

SPANS = {5: "week", 21: "month", 63: "three months", 252: "year"}
OLDEST = 45       # Days. Older rates and announcements are left out.
NEWS = 6          # Most announcements shown to the model
LATE = 10         # Later closes after which a day without one was a sudden market closing
WINDOWS = 200     # Fewest past windows for a usual rate
# Announcement titles Oracle recognizes, and the words the AI gets instead. A title could hold text aimed
# at the AI, and a small model may obey it, so the title itself is never passed on.
WHEN = r"[A-Z][a-z]+ \d{1,2}(?:[-\u2013]\d{1,2})?"  # October 27-28
TITLES = [(r"Federal Reserve issues FOMC statement", "The Federal Reserve's rate-setting committee issued its statement after a meeting."),
          (rf"Minutes of the Federal Open Market Committee, {WHEN}, \d{{4}}", "Minutes of an earlier rate-setting meeting were released."),
          (rf"Minutes of the Board['\u2019]s discount rate meetings? on {WHEN}(?:,? (?:and )?{WHEN})*, \d{{4}}", "Minutes of earlier discount rate meetings were released."),
          (rf"Federal Reserve Board and Federal Open Market Committee release economic projections from the {WHEN} FOMC meeting",
           "The Federal Reserve released new economic projections.")]
OTHER = "The Federal Reserve made another announcement about monetary policy. Its wording is not shown here."
# How often each kind of fund gained over 21 trading days, in percent, up to December 2015. One year of
# prices is too short: a single good or bad year would set the bar. scripts/usual_rates.py shows the sums.
LONG_RUN = {"us": 63, "world": 57, "bonds": 63}
SPEC = [2, SPANS, OLDEST, NEWS, WINDOWS, TITLES, OTHER, LONG_RUN]  # Raise the first number when the wording below changes.


def _step(units, paid, a):
    """Carry one starting share through a dividend, split or closure."""
    if a["kind"] == "split":
        return units * a["new"] / a["old"], paid
    paid += units * Fraction(a["micros"], 10_000)
    return (Fraction(0) if a["kind"] == "closed" else units), paid


def worth(close, actions) -> Fraction:
    """One starting share in cents, with what it paid out along the way."""
    units, paid = Fraction(1), Fraction(0)
    for a in actions:
        units, paid = _step(units, paid, a)
    return units * close + paid


def history(feed, fund, now) -> list:
    """[day, value] for finished sessions, with dividends put back in and splits removed."""
    closes = feed.closes(fund, now)
    if not closes:
        return []
    first, last = (date.fromisoformat(closes[i][0]) for i in (0, -1))
    actions, units, line = sorted(feed.actions(fund, first, last), key=lambda a: a["day"]), 1.0, []
    for day, close in closes:
        while actions and actions[0]["day"] <= day:
            a = actions.pop(0)
            units *= a["new"] / a["old"] if a["kind"] == "split" else 1 + a["micros"] / 10_000 / close
        line.append([day, units * close])
    return line


def usual(line, horizon) -> int:
    """How often the fund gained over this many sessions, in percent. Past windows overlap."""
    gains = [b[1] > a[1] for a, b in zip(line, line[horizon:])]
    if len(gains) < WINDOWS:
        raise ValueError("There is not enough price history for a forecast yet.")
    return min(95, max(5, round(100 * sum(gains) / len(gains))))


def announcement(title) -> str:
    """Oracle's own words for an announcement."""
    return next((words for known, words in TITLES if re.fullmatch(known, title)), OTHER)


def gather(feed, fund, now, rates, news, horizon) -> tuple:
    """The evidence, oldest first, and the usual rate."""
    line = history(feed, fund, now)
    rate, today = getattr(feed, "usual_rates", {}).get(fund) or usual(line, horizon), date.fromisoformat(str(market.latest(now)))
    source = feed.source
    moves = ", ".join(f"{100 * (line[-1][1] / line[-1 - n][1] - 1):+.1f}% over the past {name}"
                      for n, name in SPANS.items() if len(line) > n)
    daily = [math.log(b[1] / a[1]) for a, b in zip(line[-64:], line[-63:])]
    found = [{"kind": "prices", "date": line[-1][0], "source": source,
              "text": f"Total return: {moves}. Usual yearly swing at the recent pace: "
                      f"{100 * stdev(daily) * math.sqrt(252):.0f}%."}]
    oldest = str(today - timedelta(days=OLDEST))
    known = [r for r in rates if r["date"] < str(today)]
    if known and known[-1]["date"] >= oldest:
        row, before = known[-1], known[-22] if len(known) > 21 else None
        text = "US Treasury yields: " + ", ".join(
            f"{name} {row['values'][i]:.2f}%" + (f" ({row['values'][i] - before['values'][i]:+.2f} in a month)"
                                                 if before else "")
            for name, i in (("3-month", 3), ("2-year", 7), ("10-year", 11))) + "."
        found.append({"kind": "rates", "date": row["date"], "source": "US Treasury", "text": text})
    clock = datetime.fromtimestamp(now, timezone.utc)
    seen = [(datetime.fromisoformat(n["published"].replace("Z", "+00:00")), n["title"]) for n in news]
    for when, title in sorted(s for s in seen if clock - timedelta(days=OLDEST) <= s[0] <= clock)[-NEWS:]:
        found.append({"kind": "news", "date": str(when.date()), "source": "Federal Reserve", "text": announcement(title)})
    found.sort(key=lambda e: (e["date"], e["kind"]))
    return [{"id": f"E{i}", **e} for i, e in enumerate(found, 1)], rate


def outcome(feed, fund, start, due, now):
    """The closes on the first and the due day and everything paid between, or None if not known yet."""
    today, closes = market.latest(now), feed.closes(fund, now)
    began = [r[1] for r in closes if r[0] == start]
    rows = [r for r in closes if r[0] >= due]
    if rows and rows[0][0] != due and len(rows) < LATE:
        return None  # The due day's close is missing. Wait for it, rather than score another day.
    actions = sorted((a for a in feed.actions(fund, date.fromisoformat(start), today)), key=lambda a: a["day"])
    if rows:
        day, close = rows[0]
    else:
        closed = [a for a in actions if a["kind"] == "closed"]
        if not closed:
            return None
        day, close = closed[0]["day"], 0
    return {"start": began[0] if began else None, "day": day, "close": close,
            "actions": [a for a in actions if a["day"] <= day]}
