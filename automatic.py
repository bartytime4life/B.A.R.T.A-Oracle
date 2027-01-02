"""One page for everything Oracle does by itself, and the owner's choice of menu.

Each row says what a part does, when it last ran, when it runs next and whom it contacts. It reads saved state and
starts nothing. A switch on the page sends the same request as the switch on the part's own page. The first time,
each part still has its own setup, and the weather checks can only be looked at here.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import sys
import threading

import arena
import kalshi_paper
import stock_job
import stock_prices as market

MENU = "menu.json"


def row(key, name, what, contacts, state, last=None, following=None, switch="", link=None, **more) -> dict:
    """`state`: on, off, setup (the owner has to finish something first), or always."""
    return {"key": key, "name": name, "what": what, "contacts": contacts, "state": state, "last": last, "next": following,
            "switch": switch, "link": link, **more}


class Automatic:
    ACTIONS = frozenset({"automatic", "menuFull"})
    PARTS = ("week", "reading", "arena", "evening", "copies", "weather", "updates", "notes")
    NAMES = {"week": "the weekly work", "reading": "the articles", "arena": "the practice arena", "evening": "the evening rule",
             "copies": "the copies of your records", "weather": "the weather checks", "updates": "new versions", "notes": "the desktop notes"}

    def __init__(self, server):
        self.server, self.path, self._file = server, Path(server.fleet_home) / MENU, threading.Lock()

    def full(self) -> bool:
        """Whether the owner prefers the full menu."""
        try:
            return json.loads(self.path.read_text(encoding="utf-8")) == {"full": True}
        except (OSError, ValueError):
            return False

    def dispatch(self, action, payload) -> dict:
        if action == "menuFull" and set(payload) == {"full"} and type(payload["full"]) is bool:
            with self._file:
                part = self.path.with_suffix(".part")
                with os.fdopen(os.open(part, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                    json.dump(payload, f)
                os.replace(part, self.path)
            return {"full": self.full()}
        if action != "automatic" or payload != {}:
            raise ValueError("Unknown request.")
        rows, unknown = [], []
        for part in self.PARTS:
            try:
                rows.append(getattr(self, "_" + part)(self.server.market.now()))
            except Exception as problem:  # Name the part. The others are still shown.
                print(f"The list could not read {self.NAMES[part]} ({type(problem).__name__}).", file=sys.stderr)
                unknown.append(self.NAMES[part])
        return {"rows": rows, "unknown": unknown}

    def _week(self, now):
        s = self.server.market.dispatch("managedStatus", {})
        job = s["job"]
        ready = s["setup"] and s["weekly"]["tests"] and not s["weekly"]["changed"] and (job["runs"] or job["missed"] or job["on"])
        last = max((r["ended"] or r["started"] for r in job["runs"]), default=None)
        on = job["on"] and not s["stopped"]
        return row("week", "Weekly work", "Loads prices and evidence, asks the AI, makes a plan and writes orders for you to decide. On other trading days it checks prices. It approves nothing.",
                   "Alpaca and EODHD with your keys, the U.S. Treasury and the Federal Reserve. The AI runs on this computer.",
                   "on" if on else "off" if ready else "setup", last, market.stamp(date.fromisoformat(job["next"]), stock_job.START) if on else None,
                   "week" if ready and not s["stopped"] else "", {"page": "decisions", "label": "Decisions"})

    def _reading(self, now):
        s = self.server.reading.state()
        contacts = ", ".join(s["contacts"]["sites"]) or "No site, because every source is hidden"
        if s["contacts"]["sec"] and s["contacts"]["companies"]:
            contacts += ". The SEC also receives your saved contact, and learns which companies you follow"
        elif s["contacts"]["sec"]:
            contacts += ". The SEC only once its contact is saved and you follow a company"
        return row("reading", "Articles", "Loads new articles each weekday morning from 7 AM New York time, and once after Oracle was closed. They are only for you to read.",
                   contacts + ".", "on" if s["on"] else "off", max((r["at"] for r in s["sources"] if r["at"]), default=None), s["next"] if s["on"] else None,
                   "reading", {"page": "reading", "label": "Reading"}, problems=[f"{r['name']}: {r['problem']}" for r in s["sources"] if r["problem"] and not r["hidden"]])

    def _arena(self, now):
        practice = self.server.arena
        book = practice.read()
        last = max((last for _, last, _ in practice._worked().values()), default=None)
        day = market.new_york_day(now)
        following = market.stamp(day if now < market.stamp(day, arena.OPEN) else day + timedelta(days=1), arena.OPEN)
        return row("arena", "Practice arena", "Asks the AI small questions each evening and looks up the answers, to measure its skill. It never touches an order.",
                   "The National Weather Service, the U.S. Treasury, the Department of Labor and the Energy Information Administration. The AI runs on this computer.",
                   "on" if book.on else "off" if book.counts else "setup", last, following if book.on else None, "arena" if book.counts else "", {"page": "arena", "label": "Practice arena"})

    def _evening(self, now):
        d = self.server.evening.dispatch("evening", {})
        event, last = self.server.evening._saved()["tried"], None
        try:
            last = str(datetime.strptime(event.rpartition("-")[2].title(), "%y%b%d").date())
        except ValueError:
            pass
        return row("evening", "Evening rule for Kalshi paper orders", "Applies your locked rule to the New York high once each evening and writes a pretend order if it fits. You approve or reject it.",
                   "Kalshi’s public prices, without a key.", "on" if d["on"] else "off" if d["locked"] else "setup", switch="evening" if d["locked"] else "",
                   link={"page": "paperOrders", "label": "Kalshi paper orders"}, lastWords=f"Last tried for the high of {date.fromisoformat(last):%B} {date.fromisoformat(last).day}." if last else "",
                   nextWords="Each evening, after the afternoon forecast is locked." if d["on"] else "")

    def _copies(self, now):
        d = self.server.copies.status()
        times = [r["at"] for r in d["records"] if r["at"]]
        return row("copies", "Copies of your records", "Copies every record that changed to the folder you chose, at most every six hours.",
                   "No site. Only the folder you chose.", "setup" if d["folder"] is None else "always", max(times, default=None),
                   link={"page": "decisions", "label": "Choose or stop the folder on Decisions"}, problems=[d["problem"]] if d["problem"] else [],
                   nextWords="Looks every half hour while Oracle is open." if d["folder"] else "")

    def _weather(self, now):
        found, following = self.server.needs._weather(now)
        journal = Path(self.server.fleet_home) / "forward55" / "public.sqlite3"
        return row("weather", "Weather checks", "Collects public weather forecasts for the locked weather study, also when Oracle is closed. This page only shows its state.",
                   "The National Weather Service and the other public sources of the study.", "on" if following else "off",
                   int(journal.stat().st_mtime) if journal.exists() else None, following and following[0], link={"page": "forward55", "label": "Forecast center"},
                   problems=[r["text"] for r in found])

    def _updates(self, now):
        app = self.server.app
        if app is None:
            return row("updates", "Looking for new versions", "This copy runs from a folder, so it does not look for updates.", "No site.", "off")
        s = app.status()
        checked = s["checked"]
        return row("updates", "Looking for new versions", "Asks once a day whether a newer Oracle exists. It never installs one by itself.", "GitHub. It sends nothing about you.",
                   "always", checked, checked and checked + 86400, problems=[s["checkProblem"]] if s["checkProblem"] else [])

    def _notes(self, now):
        told = [d for d in self.server.needs._saved()["told"].values() if isinstance(d, str)]
        last = max(told, default="")
        return row("notes", "Desktop notes", "Shows a short note when something needs you, at most one a day for each problem. Notes hold no amounts.", "No site.", "always",
                   lastWords=f"Last note on {date.fromisoformat(last):%B} {date.fromisoformat(last).day}." if last else "")
