"""The AI's locked test: has it beaten the usual rate and the plain mix by more than luck?

The terms are saved when the owner locks them, and are read from that record from then on. The result
is read once, after the last period, so a good run along the way proves nothing. Passing approves no order.
"""
from __future__ import annotations

from datetime import date, timedelta
import math
from statistics import NormalDist, mean, stdev

import baseline
import stock_evidence as evidence
from stock_forecasts import apart, over_mix
import stock_prices as market

PERIODS = 52   # Separate 21-day periods, about five years. Chosen by the owner on December 30, 2026.
SURE = 95      # Percent. The low end of this range must be above zero for both measures.


def terms(tries, by, horizon) -> dict:
    """What the owner locks. Every further try, with any model or instructions, makes it stricter."""
    return {"periods": PERIODS, "sure": SURE, "tries": tries, "horizon": horizon, "costPct": baseline.COST,
            "usual": evidence.LONG_RUN, "by": by}


def _t(chance, free) -> float:
    """The t value below which this chance lies. A series that is accurate for 20 or more periods."""
    z = NormalDist().inv_cdf(chance)
    return (z + (z ** 3 + z) / (4 * free) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * free ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * free ** 3))


def low(values, sure, tries) -> float:
    """The low end of the range around the average.

    The first try may be wrong half as often as the range allows, and each further try half as often as the
    one before. So the chance that any try ever passes by luck stays below that allowance.
    """
    wrong = (1 - sure / 100) / 2 ** min(tries, 900)  # Any more would round to zero.
    return mean(values) + _t(wrong, len(values) - 1) * stdev(values) / math.sqrt(len(values))


def edge(group) -> float:
    """How much smaller the AI's squared miss was than the usual rate's, averaged over one day's views."""
    return mean((r["usual"] / 100 - r["result"]["up"]) ** 2 - (r["probability"] / 100 - r["result"]["up"]) ** 2
                for r in group if r["probability"] is not None) * 100


def passed(edges, gains, sure, tries) -> bool:
    return low(edges, sure, tries) > 0 and low(gains, sure, tries) > 0


def _whole(rows) -> list:
    """Only days on which every fund was asked under one setup can start a period."""
    days = {}
    for r in rows:
        days.setdefault(r["day"], []).append(r)
    return [r for g in days.values() if all(r["setup"] == g[0]["setup"] for r in g)
            and {r["fund"] for r in g} >= set(g[0]["setup"]["funds"]) for r in g]


def _chance(day) -> date:
    """The first asking day on or after this one."""
    first = market.weekly(day)
    return first if first >= day else market.weekly(day + timedelta(days=7))


def earliest(start, left, horizon) -> str | None:
    """The day the last period could end if one starts at every chance from this asking day on."""
    for _ in range(left):
        end = market.after(start, horizon)
        start = _chance(end)
    return str(end) if left else None


def progress(lock, rows, falls, turn, until=None) -> dict:
    """Where one locked test stands. Its first periods count, in order, and none can be left out.

    A test ends for good at `until`, the record of the next lock, even if the owner returns to its version.
    """
    mine = [r for r in rows if lock["id"] < r["id"] < (until or math.inf) and r["by"] == lock["by"]]
    periods = apart(_whole(mine))[:lock["periods"]]
    ended = [g for g in periods if all(r["result"] for r in g)]
    edges, gains = [edge(g) for g in ended], [over_mix(g, falls, lock["costPct"]) for g in ended]
    over = len(ended) == lock["periods"]
    state = "running" if not over else "passed" if passed(edges, gains, lock["sure"], lock["tries"]) else "failed"
    waiting = [max(r["due"] for r in g) for g in periods if g not in ended]
    begin = max(turn, _chance(date.fromisoformat(waiting[-1]))) if waiting else turn
    left = lock["periods"] - len(periods)
    return {**lock, "state": state, "done": len(ended), "open": len(waiting),
            "edge": round(mean(edges), 2) if edges else None, "gain": round(mean(gains), 3) if gains else None,
            "earliest": earliest(begin, left, lock["horizon"]) if left else waiting[-1] if waiting else None}
