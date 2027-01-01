"""Fresh public evidence for the AI analyst: Treasury yields and Federal Reserve announcements.

Both are loaded from their official sites when the owner asks the AI. If either fails, no forecast is
made. Nothing is written to disk here: the evidence behind a forecast is saved with the forecast, and
the yields shipped with the app stay as they are, so an update never meets a changed file.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import threading
from urllib.error import HTTPError

import feeds

AGAIN = 1800   # Seconds one load serves. The funds are asked one after another, and the AI can be slow.
OLDEST = 7     # Days. Treasury posts every business day, so an older last yield means the feed is behind.
MONTHS = 3     # Enough for a change over a month, even early in one


def treasury(today) -> list:
    """This month's yields and those of the two months before, from the official feed."""
    rows, first = [], today.replace(day=1)
    for _ in range(MONTHS):
        month = first.strftime("%Y%m")
        # On the first business day of a month, its list is missing (404) or empty until the afternoon.
        current = first.month == today.month
        try:
            rows = feeds.parse_month(feeds.fetch(month, today), month, today, empty=current) + rows
        except HTTPError as problem:
            if problem.code != 404 or not current:
                raise
        first = (first - timedelta(days=1)).replace(day=1)
    if date.fromisoformat(rows[-1]["date"]) < today - timedelta(days=OLDEST):
        raise ValueError("The latest yields are too old.")
    return rows


class Public:
    def __init__(self, fed, yields=treasury):
        self._sources = (("US Treasury yields", lambda today: yields(today)),
                         ("Federal Reserve announcements", lambda _today: fed()))
        self._busy, self._kept = threading.Lock(), None

    def load(self, now) -> tuple:
        """(yields, announcements). Both must load, or neither is used."""
        with self._busy:
            if self._kept is None or not 0 <= now - self._kept[0] < AGAIN:
                self._kept, found, today = None, [], datetime.fromtimestamp(now, timezone.utc).date()
                for name, read in self._sources:
                    try:
                        found.append(read(today))
                    except Exception:  # A network, format or age problem. The reason may hold the site's own text.
                        raise ValueError(f"{name} could not be loaded, so no forecast was saved. "
                                         "Check the connection and ask again.") from None
                self._kept = (now, tuple(found))
            return self._kept[1]
