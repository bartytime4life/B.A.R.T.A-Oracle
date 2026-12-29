"""The fixed rule of docs/NYC-HIGH-PROTOCOL.md. It picks at most one paper order and places none."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import kalshi_paper as paper
import kalshi_weather as weather

VERSION = "NYH1"
STRATEGY = "NYC high NYH1"
OPENS, LAST = 14, 20             # New York hours: the afternoon forecast can lock, the rule stops.
FORECAST_ENDS = 18
COUNT = 50
EDGE = 500                    # 5 cents per contract after fees, in $0.0001 units.
CHEAPEST, DEAREST = 500, 9500  # Buy only between 5 and 95 cents.
HISTORIES = ("all", "2014", "2015")


def _new_york(now: int) -> datetime:
    """New York clock time by the US rule since 2007. Windows has no time zone database to ask."""
    moment = datetime.fromtimestamp(now, timezone.utc)

    def sunday(month, nth, hour):
        first = datetime(moment.year, month, 1, hour, tzinfo=timezone.utc)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (nth - 1))
    summer = sunday(3, 2, 7) <= moment < sunday(11, 1, 6)  # 2 AM local time on both Sundays.
    return moment + timedelta(hours=-4 if summer else -5)


def when(now: int) -> dict:
    """Tomorrow's event, and whether the rule may be applied at this moment."""
    local = _new_york(now)
    day = str(local.date() + timedelta(days=1))
    state = "early" if local.hour < OPENS else "late" if local.hour >= LAST else "open"
    return {"event": weather.event_of(day), "case": f"CP55-{day}-afternoon", "day": day, "state": state,
            "forecastOver": local.hour >= FORECAST_ENDS}


def _covers(spans) -> bool:
    """The ranges take in every whole degree exactly once."""
    spans = sorted(spans, key=lambda s: (s[0] is not None, s[0] or 0))
    return (len(spans) > 1 and spans[0][0] is None and spans[-1][1] is None
            and all(a[1] is not None and b[0] == a[1] + 1 for a, b in zip(spans, spans[1:])))


def decide(high: int, contracts: list, multiplier: int) -> dict:
    """`contracts` are all of one event's contracts, each with ticker, strike, primary, bid and ask."""
    try:
        spans = [weather.span(c["strike"]) for c in contracts]
    except ValueError:
        return {"order": None, "why": "A contract's range could not be read."}
    if not _covers(spans):
        return {"order": None, "why": "The contracts do not cover every degree exactly once."}
    if not all("(CLINYC)" in c["primary"] and "The Weather Company" in c["primary"] for c in contracts):
        return {"order": None, "why": "Kalshi changed the settlement station or source."}
    rows = []
    for contract, (low, top) in zip(contracts, spans):
        chances = [weather.chance(high, low, top, name) for name in HISTORIES]
        for side, worst, price in (("yes", min(chances), contract["ask"]),
                                   ("no", 1 - max(chances),
                                    None if contract["bid"] is None else paper.DOLLAR - contract["bid"])):
            if price is None or not CHEAPEST <= price <= DEAREST:
                continue
            cost = paper.charge([[price, COUNT * 100]], COUNT, multiplier)["paid"] / COUNT / 100
            rows.append({"ticker": contract["ticker"], "side": side, "limit": price, "count": COUNT,
                         "chance": worst, "edge": worst * paper.DOLLAR - cost})
    # Ties go to the cheaper order, then to the ticker, so the choice never depends on list order.
    rows.sort(key=lambda r: (-round(r["edge"], 6), r["limit"], r["ticker"], r["side"]))
    if not rows or rows[0]["edge"] < EDGE:
        return {"order": None, "why": "No contract has an edge of 5 cents after fees."}
    return {"order": rows[0], "why": ""}
