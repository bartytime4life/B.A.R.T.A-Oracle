"""One list of what needs the owner. It asks each part of Oracle how it stands and starts nothing itself.

Every part answers on its own thread, so one that is slow or broken is named and hides none of the others.
Looking reads saved records, the state of the weather timer, which keys are saved, and whether the local AI is
there. It never asks a price service, Kalshi, the SEC or the Weather Service, and it writes to no record.
The desktop notes come from the same list, at most one a day for each problem.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import threading
import time

import alpaca
import eodhd
import field55
from kalshi_paper import _seconds
import key_store
import station58
import stock_job
import stock_prices as market
from stock_second import EMPTY

GAP = 65 * 60          # Seconds. A longer gap between good weather checks leaves a day without a score.
SOON = 3 * 86400       # How long before the weekly work a missing part is shown
LAST_CALL = (19, 0)    # New York time. The evening rule ends at 8 PM.
ENDED = 86400          # A contract that closed this long ago should have a result.
REFUSED = {"alpaca": alpaca.ERRORS["auth"], "eodhd": eodhd.ERRORS["auth"], "kalshi": key_store.ERRORS["auth"]}
NAMES = {"alpaca": "Alpaca", "eodhd": "EODHD", "kalshi": "Kalshi"}
PARTS = {"weather": "the weather checks", "kalshi": "the Kalshi paper orders", "week": "the weekly work",
         "soon": "what the next weekly work needs", "keys": "the keys", "copies": "the copies of your records",
         "arena": "the practice arena", "version": "new versions"}
ORDER = ("weather", "order", "rule", "week", "keys", "soon", "copies", "ended", "arena", "nocopies", "version")  # Most urgent first
NOTES = {  # Fixed words without amounts. The weekly work sends its own notes.
    "weather": "Oracle’s weather checks have stopped", "order": "A Kalshi paper order waits for you",
    "rule": "Tonight’s Kalshi paper order is not prepared", "keys": "A key was refused",
    "soon": "Something is missing for Oracle’s weekly work", "copies": "Oracle could not copy your records"}


def row(kind, text, button, do, cost="", **more) -> dict:
    return {"kind": kind, "text": text, "cost": cost, "button": button, "do": do, **more}


def named(day) -> str:
    return f"{day:%B} {day.day}"


class Needs:
    WAIT = 3       # Seconds the page waits for a slow part
    KEEP = 15      # Seconds an answer is used again
    SLOW = 120     # The same for the part that opens the password store and asks for the AI
    WAKE = 300

    def __init__(self, server, tell=lambda title: None):
        self.server, self.home, self.tell = server, Path(server.fleet_home), tell
        self._found, self._busy = {}, {}  # part: (time, rows, next) and part: thread
        self._lock, self._file = threading.Lock(), threading.Lock()
        self._journal, self._stop = (None, None), threading.Event()

    def start(self):
        threading.Thread(target=self._loop, name="oracle-needs", daemon=True).start()

    def close(self):
        self._stop.set()

    def now(self) -> int:
        return self.server.market.now()

    # What the owner has seen, which notes were shown, and which keys were refused. No record holds these.

    def _saved(self) -> dict:
        try:
            d = json.loads((self.home / "needs.json").read_text(encoding="utf-8"))
            return {k: dict(d[k]) for k in ("refused", "seen", "told")}
        except (OSError, ValueError, KeyError, TypeError):
            return {"refused": {}, "seen": {}, "told": {}}

    def _save(self, group, key, value):
        with self._file:
            d = self._saved()
            if d[group].get(key) == value:
                return
            d[group][key] = value
            if value is None:
                del d[group][key]
            path = self.home / "needs.json"
            part = path.with_suffix(".part")
            with os.fdopen(os.open(part, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(part, path)

    def heard(self, service, problem=""):
        """What a service said about its key, or that the owner replaced it. Other problems say nothing about the key."""
        if problem not in ("", REFUSED[service]):
            return
        try:
            self._save("refused", service, self.now() if problem else None)
        except OSError:
            pass  # At worst the next refusal is noted again.
        self._found.pop("keys", None)

    # The parts. Each returns its rows and, if it has one, the next thing it will do as (time, words).

    def _weather(self, now):
        path = self.home / "forward55" / "public.sqlite3"
        if not path.exists():
            return [], None  # The study never started here.
        timer = "active" if field55.watching(path.parent) else field55.scheduler(self.home)
        state = path.stat()
        mark = state.st_mtime_ns, state.st_size
        if self._journal[0] != mark:
            with field55.database(path) as db:
                runs = field55.materialize(field55.replay(db))[2]
            self._journal = mark, runs
        moment = datetime.fromtimestamp(now, timezone.utc)
        good = station58.describe(moment, self._journal[1], None, 0)["feeds"]["climate"]["success"]
        good = good and int(datetime.fromisoformat(good).timestamp())
        late = good is None or now - good > GAP
        cost = "Tonight’s weather forecast can’t be scored after a gap of more than 65 minutes."
        if timer == "off" or timer == "unavailable" and late:
            return [row("weather", "The weather checks have stopped.", "Turn checks back on", "weatherOn", cost, at=good)], None
        rows = [row("weather", "The weather checks run, but the last good one is more than 65 minutes old.", "Check now", "weatherNow", cost, at=good)] if late else []
        tick = station58.next_tick(moment) if timer == "active" else None
        return rows, tick and (int(datetime.fromisoformat(tick).timestamp()), "Weather check")

    def _kalshi(self, now):
        orders = self.server.orders
        if not orders.path.exists():
            return [], None
        s = orders._read().status(now)
        rows, rule = [], s["rule"]
        if s["waiting"]:
            n = len(s["waiting"])
            rows.append(row("order", f"{n} Kalshi paper order{'s wait' if n > 1 else ' waits'} for your answer.", "Look at the order" + "s" * (n > 1), "paperOrders",
                            "It expires without your answer. Nothing is bought.", at=min(t["expires"] for t in s["waiting"]), when="Expires"))
        # The evening switch gets its one attempt first. An hour before the end, the button shows in any case.
        waits = self.server.evening.pending(rule["event"]) and now < market.stamp(market.new_york_day(now), LAST_CALL)
        if rule["locked"] and rule["state"] == "open" and not waits and (rule["forecastOver"] or orders._forecasts.weather_case(rule["case"])):
            rows.append(row("rule", "Tonight’s order for the New York high is not prepared.", "Prepare tonight’s order", "paperRule",
                            "After 8 PM New York time, this evening no longer counts and the test takes a day longer."))
        ended = sum(_seconds(p["close"]) + ENDED < now for p in s["positions"])
        if ended:
            rows.append(row("ended", f"{ended} finished Kalshi contract{'s have' if ended > 1 else ' has'} no result here yet.", "Look up the result" + "s" * (ended > 1), "paperOrders",
                            "Until then, it does not count in the test."))
        return rows, None

    def _book(self):
        desk = self.server.market
        book = desk._read() if desk.path.exists() else None
        return book if book and book.setup else None

    def _week(self, now):
        book = self._book()
        if book is None:
            return [], None
        book.pass_weeks(now)
        job, seen = book.job, self._saved()["seen"].get("week", "")
        finished = max((r["day"] for r in job.rows.values() if r["state"] == "done"), default="")
        rows, after = [], max(seen, finished)
        missed = next((m["day"] for m in reversed(job.missed) if m["why"] != "stopped"), "")
        try:
            failed = json.loads((self.home / "managed-notes.json").read_text(encoding="utf-8")).get("failed", "")
        except (OSError, ValueError, AttributeError):
            failed = ""
        if missed and missed >= failed and missed > after:
            rows = [row("week", f"The week of {named(date.fromisoformat(missed))} was missed.", "Open what happened", "week",
                        "A missed week is never filled in, so the AI’s test takes a week longer.", day=missed)]
        elif isinstance(failed, str) and failed > after:
            day, last = date.fromisoformat(failed), next((r for r in reversed(job.rows.values()) if r["day"] == failed), None)
            why = next((words for _, result, words in (last or {"steps": []})["steps"] if result == "failed"), "")
            if why not in REFUSED.values():  # Then the refused key is the problem, and it has its own row.
                rows = [row("week", f"Oracle’s work on {named(day)} did not finish.", "Open what happened", "week",
                            "A week that does not finish on its day is lost, and the AI’s test takes a week longer." if market.weekly(day) == day
                            else "Your account shows older prices until the next check.", day=failed)]
        following = None
        if job.on and not book.stopped:
            day = market.new_york_day(now)
            while not market.session(day) or market.stamp(day, stock_job.START) <= now:
                day += timedelta(days=1)
            following = market.stamp(day, stock_job.START), "Weekly work" if market.weekly(day) == day else "Daily price check"
        return rows, following

    def _soon(self, now):
        book = self._book()
        if book is None or book.stopped or not book.job.on and book.job.rows:  # The owner turned it off, or it never ran.
            return [], None
        day = date.fromisoformat(book.job.status(now)["next"])
        if market.stamp(day, stock_job.START) - now > SOON:
            return [], None
        rows, cost = [], f"Without it, the week of {named(day)} has no answer from the AI or is missed."
        for service in ("alpaca", "eodhd"):
            key = self.server.connections._stock_key(service)
            if key["state"] == "none":
                rows.append(row("soon", f"The {NAMES[service]} key is missing.", "Add the key", "key", cost, service=service, step=service))
            elif key["state"] != "saved":
                rows.append(row("soon", key["message"], "Open Connections", "connections", cost, step=service))
        ai = self.server.market.dispatch("managedAI", {})
        if ai["problem"]:
            rows.append(row("soon", ai["problem"], "Check again", "again", cost, step="model"))
        elif not book.tests or ai["changed"] or not book.job.on:
            rows.append(row("soon", "The setup for the weekly work is not finished.", "Open the setup", "setup", cost, step="setup"))
        return rows, None

    def _keys(self, _now):
        """A refusal is remembered until the service accepts a key again or the owner replaces it."""
        return [row("keys", REFUSED[service], "Connections", "connections",
                    "Until then, Oracle cannot show your Kalshi balance." if service == "kalshi" else "Until then, the weekly work cannot finish."
                    if service == "alpaca" else "Until then, the AI cannot answer.", at=at, when="Refused")
                for service, at in self._saved()["refused"].items() if service in REFUSED], None

    def _copies(self, _now):
        d = self.server.copies.status()
        if d["state"] == "ok":
            return [], None
        if d["state"] == "none":
            return [row("nocopies", "Your records have no second copy.", "Choose the folder", "folder", "If this computer’s disk fails, every record is lost.")], None
        behind = d["behind"] or {"name": "newest entries", "at": None}
        choose = d["problem"].startswith((EMPTY, "This folder already holds"))
        return [row("copies", d["problem"] or "The second copies are more than a day old.", "Choose the folder" if choose else "Try again", "folder" if choose else "copyAgain",
                    f"If this computer’s disk fails now, the latest entries are lost, from the {behind['name']} first.", at=behind["at"], when="Newest copy there")], None

    def _arena(self, now):
        found = self.server.arena and self.server.arena.stalled(now)
        if not found:
            return [], None
        text, cost, last = {
            "rules": ("The practice arena has asked nothing for two evenings.", "An update changed its rules. Lock the new ones, or turn the arena off.", "Last question"),
            "questions": ("The practice arena has asked nothing for two evenings.", "Missed evenings are never filled in, so its result comes later.", "Last question"),
            "answers": ("The AI has answered nothing in the practice arena for two evenings.", "A question without an answer scores the usual rate.", "Last answer")}[found[0]]
        return [row("arena", text, "Open the arena", "arena", cost, at=found[1], when=last)], None

    def _version(self, _now):
        new = self.server.app and self.server.app.status()["new"]
        if not new or new["later"]:
            return [], None
        return [row("version", f"Oracle {new['name']} is ready.", "Look at the update", "version")], None

    # Asking them all

    def _ask(self, part):
        try:
            rows, following = getattr(self, "_" + part)(self.now())
            found = time.monotonic(), rows, following
        except Exception as problem:  # Say what kind, never the details. The page names the part.
            print(f"The list could not check {PARTS[part]} ({type(problem).__name__}).", file=sys.stderr)
            found = time.monotonic(), None, None
        with self._lock:
            self._found[part] = found

    def look(self, fresh=False) -> dict:
        """The list now. A part that does not answer in time is unknown, which is not the same as fine."""
        asked, started = {}, time.monotonic()
        with self._lock:
            for part in PARTS:
                last, busy = self._found.get(part), self._busy.get(part)
                if not fresh and last and started - last[0] < (self.SLOW if part == "soon" else self.KEEP) and last[1] is not None:
                    continue
                if busy is None or not busy.is_alive():
                    busy = self._busy[part] = threading.Thread(target=self._ask, args=(part,), name=f"oracle-needs-{part}", daemon=True)
                    busy.start()
                asked[part] = busy
        for thread in asked.values():
            thread.join(max(0, started + self.WAIT - time.monotonic()))
        rows, unknown, following = [], [], []
        for part, words in PARTS.items():
            found = self._found.get(part)
            if found is None or found[1] is None or part in asked and asked[part].is_alive():
                unknown.append(words)
                continue
            rows += found[1]
            following += [found[2]] if found[2] else []
        rows.sort(key=lambda r: ORDER.index(r["kind"]))
        first = min(following, default=None)
        return {"rows": rows, "unknown": unknown, "next": first and {"at": first[0], "what": first[1]}}

    def dispatch(self, action, payload) -> dict:
        if action == "needsSeen":
            day = payload.get("day")
            if set(payload) != {"day"} or not isinstance(day, str) or not market.session(date.fromisoformat(day)) or day > str(market.new_york_day(self.now())):
                raise ValueError("Unknown day.")
            self._save("seen", "week", day)
        elif action != "needs" or payload not in ({}, {"fresh": True}):
            raise ValueError("Unknown request.")
        return self.look(fresh=bool(payload))

    # Desktop notes

    def _loop(self):
        while not self._stop.wait(self.WAKE):
            try:
                self.notes()
            except Exception as problem:
                print(f"The desktop notes were interrupted ({type(problem).__name__}).", file=sys.stderr)

    def notes(self):
        """One note a day for each problem in the list, also when Oracle is closed and opened again."""
        today, told = str(datetime.fromtimestamp(self.now()).date()), self._saved()["told"]
        for kind in dict.fromkeys(r["kind"] for r in self.look()["rows"]):
            if kind in NOTES and told.get(kind) != today:
                self._save("told", kind, today)  # First, so a full disk means no note instead of one every five minutes.
                self.tell(NOTES[kind])
