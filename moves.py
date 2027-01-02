"""News beside stock prices: what the owner's own screen needs to draw both, and nothing else.

Prices come from Alpaca with the owner's key and news from the SEC, the Federal Reserve and the articles already kept in
Reading. Both stay in memory. No AI, forecast, plan, order or arena question reads any of this, and the page that draws
it says what happened after the news, never that the news caused it.
"""
from __future__ import annotations

from datetime import date
import re
import threading
import time
from urllib.error import HTTPError

import reading_sources as sources
import stock_prices as market

INDEX, INDEX_NAME = "SPY", "S&P 500 fund (SPY)"
FED_FEED = sources.FED + "feeds/press_monetary.xml"
DECISION = re.compile(r"issues FOMC statement|^Minutes of the Federal Open Market Committee", re.I)
YEAR = 365 * 86400
AGAIN = 600     # Seconds before the same news or prices are asked for again
MOST = 5000     # Far more than a year holds. A news day that was left out would count as a day without news.
NO_PRICES = "Real prices need the Linux desktop app and its Alpaca key."


def _now() -> int:
    return int(time.time())


def traded(at: int) -> date:
    """The first session whose closing price could know about news from this moment."""
    day = market.new_york_day(at)
    return day if market.session(day) and at < market.stamp(day, market.closing(day)) else market.after(day, 1)


class Moves:
    ACTIONS = frozenset({"moves", "movesLoad"})

    def __init__(self, desk, reading, prices=None):
        """`prices` gives the closing prices of some symbols, or is None where no key can be kept."""
        self.desk, self.reading, self.prices = desk, reading, prices
        self._busy, self._kept = threading.Lock(), {}

    def dispatch(self, action, p) -> dict:
        if action == "moves" and not p:
            return {"companies": [{k: c[k] for k in ("cik", "ticker", "name")} for c in self.desk.dispatch("news", {})["companies"]], "prices": self.prices is not None}
        if action != "movesLoad" or set(p) != {"cik", "optIn"} or p["optIn"] is not True or type(p["cik"]) is not str:
            raise ValueError("Unexpected request.")
        if self.prices is None:
            raise ValueError(NO_PRICES)
        if not self._busy.acquire(blocking=False):
            raise ValueError("Oracle is already loading a chart. Try again in a moment.")
        try:
            return self._load(p["cik"])
        finally:
            self._busy.release()

    def _once(self, key, work):
        """What was loaded a moment ago is not asked for again."""
        kept = self._kept.get(key)
        if kept is None or _now() - kept[0] >= AGAIN:
            kept = self._kept[key] = (_now(), work())
        return kept[1]

    def _load(self, cik) -> dict:
        now, company = _now(), None
        if cik:
            company = next((c for c in self.desk.dispatch("news", {})["companies"] if c["cik"] == cik), None)
            if company is None:
                raise ValueError("Follow this company first.")
        symbols = ([company["ticker"].replace("-", ".")] if company else []) + [INDEX]
        problem = ""
        try:
            events = self._once(("news", cik), lambda: self._filings(cik) if cik else self._fed())
        except (self.desk.Unavailable, sources.Changed) as found:  # The prices are still worth seeing.
            events, problem = [], str(found)
        closes = self._once(("prices", *symbols), lambda: self.prices(symbols))
        if not closes[symbols[0]]:
            raise ValueError("Alpaca has no prices for this company.")
        events = self._articles([dict(e) for e in events], cik, now)
        rows = [{**e, "day": str(traded(e["at"]))} for e in sorted(events, key=lambda e: -e["at"]) if now - YEAR <= e["at"] <= now]
        return {"cik": cik, "name": company["name"] if company else INDEX_NAME, "days": closes[symbols[0]], "base": closes[INDEX] if company else None,
                "events": rows, "problem": problem, "received": self._kept["prices", *symbols][0], "index": INDEX_NAME}

    def _filings(self, cik) -> list:
        return [{"at": f["accepted"], "title": " · ".join(f["items"]) or "Other event", "kind": f["items"][0] if f["items"] else "Other event",
                 "link": f["indexUrl"], "folder": f["folder"]} for f in self.desk.year(cik)]

    def _fed(self) -> list:
        """The Federal Reserve's decisions and minutes. Its own list reaches back about six months."""
        try:
            listed = sources.feed(self.reading.get(FED_FEED, sources.FEED_BYTES), "fed-news")
        except HTTPError as problem:
            problem.close()
            raise sources.Changed("The Federal Reserve’s site refused the request.") from None
        except OSError:
            raise sources.Changed("The Federal Reserve’s site could not be reached.") from None
        return [{"at": r["published"], "title": r["titles"][0], "kind": "Decision" if "statement" in r["titles"][0] else "Minutes", "link": r["link"], "folder": r["link"]}
                for r in listed if DECISION.search(r["titles"][0])]

    def _articles(self, events, cik, now) -> list:
        """Join each event to its article in Reading, and add the other articles that name the company."""
        where, args = self.reading._visible()
        where += " AND a.published>?" + (" AND v.facts LIKE ?" if cik else " AND a.source='fed-news'")
        found = self.reading.articles(where, (*args, now - YEAR, *([f'%"cik": "{cik}"%'] if cik else [])), MOST)
        for event in events:
            event["article"] = next((a["id"] for a in found if a["link"] and a["link"].startswith(event["folder"])), None)
        known = tuple(e.pop("folder") for e in events)
        for a in found:
            if known and (a["link"] or "").startswith(known) or not cik and not DECISION.search(a["title"]):
                continue
            kind = "Article" if cik else "Decision" if "statement" in a["title"] else "Minutes"
            events.append({"at": a["published"], "title": a["title"], "kind": kind, "link": a["link"], "article": a["id"]})
        return events
