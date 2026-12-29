"""Match New York daily high contracts to a locked Central Park forecast. No orders, no requests.

The forecast comes from the running weather study and is only read. See docs/KALSHI-WEATHER.md.
"""
from __future__ import annotations

from datetime import date, datetime
from functools import lru_cache
import re

SERIES = "KXHIGHNY"
VERSION = "ranges-1"
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def day_of(event: str) -> str | None:
    """KXHIGHNY-26DEC30 is the high for 2026-12-30. Anything else is not a New York high."""
    found = re.fullmatch(SERIES + r"-(\d\d)([A-Z]{3})(\d\d)", event)
    if not found or found[2] not in MONTHS:
        return None
    try:
        return str(date(2000 + int(found[1]), MONTHS.index(found[2]) + 1, int(found[3])))
    except ValueError:
        return None


def event_of(day: str) -> str:
    d = date.fromisoformat(day)
    return f"{SERIES}-{d:%y}{MONTHS[d.month - 1]}{d:%d}"


def span(strike) -> tuple[int | None, int | None]:
    """Whole degrees that pay Yes, both ends included. None is an open end."""
    kind, floor, cap = strike or (None, None, None)

    def whole(value):
        _need(type(value) in (int, float) and value == int(value) and -60 <= value <= 140,
              "Oracle cannot read this contract's temperature range.")
        return int(value)
    if kind == "greater":
        return whole(floor) + 1, None
    if kind == "less":
        return None, whole(cap) - 1
    _need(kind == "between", "Oracle cannot read this contract's temperature range.")
    low, high = whole(floor), whole(cap)
    _need(low <= high, "Oracle cannot read this contract's temperature range.")
    return low, high


@lru_cache(maxsize=1)
def _history() -> dict:
    """The study's fixed forecast errors: all of them, and each year alone."""
    import forecast55
    rows = [(r["day"][:4], r["actual"] - r["forecast"]) for r in forecast55.development()[0]]
    return {"all": tuple(e for _, e in rows),
            **{year: tuple(e for y, e in rows if y == year) for year in sorted({y for y, _ in rows})}}


def chance(high: int, low: int | None, top: int | None, history: str = "all") -> float:
    """Chance that the reported maximum is from `low` to `top`, for a forecast high.

    Differences of the study's own exceedance chances, so the ranges of one event add up to 1.
    """
    errors = _history()[history]

    def above(degree):
        return (sum(high + e > degree for e in errors) + 1) / (len(errors) + 2)
    return (1.0 if low is None else above(low - 1)) - (0.0 if top is None else above(top))


def locked_cases(home) -> dict:
    """Pending forecasts from the study's journal, checked receipt by receipt. Opens it read-only."""
    from pathlib import Path
    import sys
    path = Path(home).expanduser().absolute() / "forward55" / "public.sqlite3"
    if sys.platform != "linux" or not path.exists():
        return {}
    import field55
    with field55.database(path) as db:
        cases = field55.materialize(field55.replay(db))[0]
    return {key: row for key, row in cases.items() if row["status"] == "pending"}


def locked_at(row) -> int:
    return int(datetime.fromisoformat(row["registered"]).timestamp())
