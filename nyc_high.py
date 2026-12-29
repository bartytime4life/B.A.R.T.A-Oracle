"""The fixed rule of docs/NYC-HIGH-PROTOCOL.md. It picks at most one paper order and places none."""
from __future__ import annotations

import kalshi_paper as paper
import kalshi_weather as weather

VERSION = "NYH1"
COUNT = 50
EDGE = 500                    # 5 cents per contract after fees, in $0.0001 units.
CHEAPEST, DEAREST = 500, 9500  # Buy only between 5 and 95 cents.
HISTORIES = ("all", "2014", "2015")


def _covers(spans) -> bool:
    """The ranges take in every whole degree exactly once."""
    spans = sorted(spans, key=lambda s: (s[0] is not None, s[0] or 0))
    return (len(spans) > 1 and spans[0][0] is None and spans[-1][1] is None
            and all(a[1] is not None and b[0] == a[1] + 1 for a, b in zip(spans, spans[1:])))


def decide(high: int, contracts: list, multiplier: int) -> dict:
    """`contracts` are all of one event's contracts, each with ticker, strike, bid and ask."""
    try:
        spans = [weather.span(c["strike"]) for c in contracts]
    except ValueError:
        return {"order": None, "why": "A contract's range could not be read."}
    if not _covers(spans):
        return {"order": None, "why": "The contracts do not cover every degree exactly once."}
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
