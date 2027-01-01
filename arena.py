"""The practice arena: many small forecasts about public facts, each saved before the answer can be known.

It holds no money, and nothing here can write an order or reach the managed account. Code writes every question by
a fixed rule and gives the local AI only numbers and dates it read from public agencies. The record is its own
append-only file. The owner locks the rules and turns the arena on. Both are off at first.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from statistics import fmean
import sys
import threading
import time

import analyst
import arena_questions as questions
import arena_score as score
import arena_sources
from kalshi_paper import SCHEMA, ZERO, _encode, _receipt
from stock_job import quiet
import stock_prices as market

NAME = "arena.sqlite3"
EVENINGS = "arena-evenings.json"  # When the arena worked lately. It holds no questions and no answers.
OPEN, SHUT = (18, 0), (23, 30)   # New York time. Questions are written and answered in the evening.
LAST = 600                       # Seconds before a question closes. Later than this the AI is not asked.
RETRY = 1800                     # Seconds before a source that failed is read again
FULL = 3600                      # Seconds of work that make an evening count. Each source gets at least two tries.
PAUSE = 900                      # A longer gap was not work: Oracle was closed, the arena was off, or other work came first.
GUESSES = 3                      # The owner's guesses a day
SAFE = "FULL"                    # Every entry reaches the disk before the next step. Long tests turn this off.
THIN = 20                        # A week with fewer scored questions is shown, but not judged
BANDS = (0, 20, 40, 60, 80, 100)
WHO = ("ai", "ways", "usual", "simple", "agency")
CLOSED = "This question has closed."

RULES = (
    ("The question", "Does the AI beat both the usual rate and a simple rule? Everything else on the page is extra detail."),
    ("What is asked", questions.ABOUT),
    ("When", "Oracle writes questions between 6:00 and 11:30 PM New York time, before the measured day or week begins. A day when "
             "the computer is off is missed. It is never filled in later."),
    ("Who answers", "The AI once. The AI three ways, averaged: asked plainly, asked to argue both sides, and asked for the chance of No. "
                    "The usual rate and the simple rule. For weather, also a chance worked out from the Weather Service’s forecast."),
    ("What the AI sees", "Only the dated numbers shown with each question. It does not see the Weather Service’s forecast, because "
                         "repeating that would look like skill. It never sees your guesses or anything about your account."),
    ("The answer", "The first full report from the agency counts. Later corrections change nothing. If no report can be read within the time "
                   "given, the question is void and stays in view."),
    ("The score", "The squared distance between the chance and what happened. 0 is perfect, and always saying 50% scores 0.25. "
                  "If the AI gives no usable answer, it scores the usual rate."),
    ("Judging", f"Each week counts once, because questions of one week are linked. A week needs at least {THIN} scored questions. The arena "
                f"judges only after {score.LOOKS[0]}, {score.LOOKS[1]} and {score.LOOKS[2]} such weeks. The AI is ahead if it beats both by more than "
                f"{score.PASS} standard errors."),
    ("Changes", "A different model, wording or rule starts a new count. The old one stays visible."),
    ("What it does not show", "Doing well here is not proof of skill with investments. It never changes the AI’s investment test."),
)


def _now() -> int:
    return int(time.time())


def _need(ok, message="The arena’s record did not pass its checks. Use a verified copy."):
    if not ok:
        raise ValueError(message)


def fingerprint() -> str:
    """Everything that decides what is asked, how, and what counts. A change needs a new lock."""
    parts = [RULES, questions.SPEC, OPEN, SHUT, LAST, THIN, score.LOOKS, score.PASS, analyst.MODEL]
    return hashlib.sha256(_encode(json.loads(json.dumps(parts))).encode()).hexdigest()


def judging() -> dict:
    """How a count is judged. It is saved with the lock, so a later version can't change an earlier verdict."""
    return {"thin": THIN, "looks": list(score.LOOKS), "mark": score.PASS}


def week(day) -> str:
    year, number, _ = date.fromisoformat(day).isocalendar()
    return f"{year}-{number:02}"


class Count:
    """One locked set of rules with its questions."""

    def __init__(self, number, seq, now, d):
        self.number, self.seq, self.time = number, seq, now
        self.rules, self.digest = d["rules"], d["digest"]
        self.thin, self.looks, self.mark = (d["judging"][k] for k in ("thin", "looks", "mark"))
        self.rows = {}

    def settled(self) -> list:
        return [q for q in self.rows.values() if q["won"] is not None]

    @staticmethod
    def said(q, who):
        """The chance that counts for one contestant. No answer from the AI counts as the usual rate."""
        if who in ("ai", "ways"):
            found = (q["answer"] or {}).get(who)
            return q["usual"] if found is None else found
        return q[who]

    def weeks(self, now) -> list:
        """Every finished week, oldest first: its name, scored questions and the AI's two mean gains."""
        found = {}
        for q in self.rows.values():
            found.setdefault(week(q["day"]), []).append(q)
        today, rows = str(market.new_york_day(now)), []
        for name in sorted(found):
            asked = found[name]
            if name >= week(today) or any(q["won"] is None and not q["void"] for q in asked):
                break  # Weeks are judged in order, so an open one holds up the later ones.
            done = [q for q in asked if q["won"] is not None]
            gains = [fmean(score.brier(q[rule], q["won"]) - score.brier(self.said(q, "ai"), q["won"]) for q in done) if done else 0
                     for rule in ("simple", "usual")]
            rows.append({"week": name, "scored": len(done), "gains": gains, "counts": len(done) >= self.thin})
        return rows

    def verdict(self, weeks) -> tuple:
        """(state, weeks it was judged at). Only the fixed looks count, and being ahead at one of them stands."""
        gains, state, at = [w["gains"] for w in weeks if w["counts"]], "early", None
        for look in self.looks:
            if len(gains) >= look and state != "ahead":
                state, at = score.verdict(gains[:look], self.looks[0], self.mark), look
        return state, at


class _Book:
    """Rebuilt from the record. Every entry is checked again on the way."""

    def __init__(self):
        self.time, self.on, self.counts, self.guesses = 0, False, [], []

    @property
    def count(self):
        return self.counts[-1] if self.counts else None

    def row(self, name) -> dict:
        q = self.count and self.count.rows.get(name)
        _need(q, "This question is not in the current count.")
        return q

    def apply(self, seq, now, kind, d):
        _need(now >= self.time, "The computer clock moved backwards. Check the system clock.")
        if kind == "init":
            _need(seq == 1 and d == {"version": 1})
        elif kind == "lock":
            _need(set(d) == {"rules", "digest", "judging"} and all(type(d[k]) is str and len(d[k]) == 64 for k in ("rules", "digest")))
            j = d["judging"]
            _need(set(j) == {"thin", "looks", "mark"} and j["looks"] and j["looks"] == sorted(set(j["looks"])) and j["looks"][0] > 1
                  and all(type(n) is int for n in [j["thin"], *j["looks"]]) and j["mark"] > 0)
            for old in self.counts[-1:]:
                for q in old.rows.values():
                    if q["won"] is None and not q["void"]:
                        q["void"] = "The count ended before the answer."
            self.counts.append(Count(len(self.counts) + 1, seq, now, d))
        elif kind == "switch":
            _need(set(d) == {"on"} and type(d["on"]) is bool and (self.counts or not d["on"]))
            self.on = d["on"]
        elif kind == "ask":
            _need(self.on and self.count, "The arena is off.")
            questions.check(d)
            _need(now < d["closes"], CLOSED)
            _need(d["id"] not in self.count.rows, "This question was already asked.")
            self.count.rows[d["id"]] = {**d, "asked": now, "answer": None, "guess": None, "won": None, "value": None, "void": ""}
        elif kind == "answer":
            q = self.row(d["q"])
            _need(set(d) == {"q", "digest", "said", "raw", "seconds"} and len(d["said"]) == len(d["raw"]) == len(questions.WAYS))
            _need(now < q["closes"], CLOSED)
            _need(q["answer"] is None and d["digest"] == self.count.digest)
            _need(all(p is None or type(p) is int and 1 <= p <= 99 for p in d["said"]))
            whole = None not in d["said"]
            q["answer"] = {"ai": d["said"][0], "ways": round(fmean(d["said"])) if whole else None, "said": d["said"],
                           "reason": questions.reason(d["raw"][0]), "at": now, "seconds": d["seconds"]}
        elif kind == "guess":
            q = self.row(d["q"])
            _need(set(d) == {"q", "chance"} and type(d["chance"]) is int and 1 <= d["chance"] <= 99, "Choose a chance from 1 to 99%.")
            _need(now < q["closes"], CLOSED)
            _need(q["guess"] is None, "You already locked a guess for this question.")
            _need(sum(market.new_york_day(t) == market.new_york_day(now) for t in self.guesses) < GUESSES, "You have made today’s three guesses.")
            q["guess"] = d["chance"]
            self.guesses.append(now)
        elif kind == "settle":
            q = self.row(d["q"])
            _need(set(d) == {"q", "value", "source", "hash"} and type(d["value"]) in (int, float))
            _need(q["won"] is None and not q["void"] and now >= q["closes"])
            q.update(won=d["value"] > q["level"], value=d["value"], settled=now)
        elif kind == "void":
            q = self.row(d["q"])
            _need(set(d) == {"q", "why"} and d["why"] and q["won"] is None and not q["void"] and now >= q["closes"])
            q["void"] = d["why"]
        else:
            _need(False)
        self.time = now


def _replay(db) -> tuple[_Book, int, str]:
    try:
        _need({row[0] for row in db.execute("SELECT sql FROM sqlite_master WHERE type IN ('table','trigger','view') "
                                            "AND substr(name,1,7) <> 'sqlite_'")} == set(SCHEMA))
        book, seq, head = _Book(), 0, ZERO
        for number, stamp, kind, body, prev, receipt in db.execute("SELECT seq,time,kind,body,prev,hash FROM events ORDER BY seq"):
            data = json.loads(body)
            _need(number == seq + 1 and prev == head and _encode(data) == body
                  and _receipt(number, stamp, kind, body, prev) == receipt and (kind == "init") == (seq == 0))
            book.apply(number, stamp, kind, data)
            seq, head = number, receipt
        _need(seq > 0)
        return book, seq, head
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError, sqlite3.Error):
        raise ValueError("The arena’s record did not pass its checks. Use a verified copy.") from None


class Arena:
    ACTIONS = frozenset({"arena", "arenaLock", "arenaSwitch", "arenaGuess"})
    WAKE = 30

    def __init__(self, home, sources=None, ask=questions.ask, model=analyst.version, busy=lambda: False):
        """`busy` says whether the managed account's own work runs. It always goes first."""
        self.path = Path(home) / NAME
        self.sources, self.ask, self.model, self.busy = sources or arena_sources, ask, model, busy
        self._lock, self._working, self._stop = threading.RLock(), threading.Lock(), threading.Event()
        self._db, self._kept, self._wait, self.problems = None, None, {}, {}
        self._evenings, self._noted = self._worked(), 0

    def start(self):
        threading.Thread(target=self._loop, name="oracle-arena", daemon=True).start()

    def close(self):
        self._stop.set()
        with self._lock:
            if self._db is not None:
                self._db.close()
            self._db = None

    def _loop(self):
        while not self._stop.wait(self.WAKE):
            try:
                self.tick()
            except Exception as problem:  # Say what kind, never the details, and go on.
                print(f"The practice arena was interrupted ({type(problem).__name__}).", file=sys.stderr)

    # The record

    def _open(self):
        """The file is created with the first lock, so an arena nobody uses leaves nothing behind."""
        _need(not self._stop.is_set(), "The arena is closed.")
        if self._db is not None:
            return self._db
        fresh = not self.path.exists()
        if fresh:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.close(os.open(self.path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600))
        db = sqlite3.connect(self.path, isolation_level=None, check_same_thread=False)
        try:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute(f"PRAGMA synchronous={SAFE}")
            if fresh:
                db.execute("BEGIN IMMEDIATE")
                for sql in SCHEMA:
                    db.execute(sql)
                self._append(db, _Book(), 0, ZERO, "init", {"version": 1}, _now())
                db.execute("COMMIT")
            self._kept = _replay(db)
        except BaseException:
            db.close()
            if fresh:
                self.path.unlink(missing_ok=True)
            raise
        self._db = db
        return db

    @staticmethod
    def _append(db, book, seq, head, kind, data, now):
        body = _encode(data)
        book.apply(seq + 1, now, kind, json.loads(body))
        receipt = _receipt(seq + 1, now, kind, body, head)
        db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)", (seq + 1, now, kind, body, head, receipt))
        return seq + 1, receipt

    def _write(self, *entries) -> _Book:
        """Save entries together or not at all. Each one is checked against the record as it is now."""
        with self._lock:
            db = self._open()
            db.execute("BEGIN IMMEDIATE")
            try:
                book, seq, head = self._state(db)
                self._kept = None  # An entry that is refused halfway leaves nothing behind in memory either.
                for kind, data in entries:
                    seq, head = self._append(db, book, seq, head, kind, data, _now())
                db.execute("COMMIT")
                self._kept = book, seq, head
            finally:
                if db.in_transaction:
                    db.execute("ROLLBACK")
            return book

    def _state(self, db) -> tuple:
        """The record as it is now. It is replayed in full when it is opened, and again if anything else wrote to it."""
        last = db.execute("SELECT seq,hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        if self._kept is None or self._kept[1:] != last:
            self._kept = _replay(db)
        return self._kept

    def read(self) -> _Book:
        with self._lock:
            return self._state(self._open())[0] if self._db or self.path.exists() else _Book()

    # The evening's work

    def _may(self) -> bool:
        """Asked before every piece of work, so turning the arena off stops the rest."""
        return not (self._stop.is_set() or quiet(_now()) or self.busy()) and self.read().on

    def tick(self) -> bool:
        """One round: look up answers, write new questions, then ask the AI until something else needs the computer."""
        if not self._may() or not self._working.acquire(blocking=False):
            return False
        try:
            book = self.read()
            self._settle(book)
            now = _now()
            day = market.new_york_day(now)
            if market.stamp(day, OPEN) <= now < market.stamp(day, SHUT):
                self._note(day, now)
                if book.count.rules == fingerprint():
                    self._ask_new()
                    while self._may() and self._answer():
                        pass
                self._note(day, _now())
            return True
        finally:
            self._working.release()

    # Whether the evenings bring anything

    def _worked(self) -> dict:
        """Each recent evening's first and last moment of work, and the seconds worked. Without the file, Oracle waits for two new evenings."""
        try:
            d = json.loads(self.path.with_name(EVENINGS).read_text(encoding="utf-8"))
            return {str(date.fromisoformat(day)): (int(first), int(last), int(worked)) for day, (first, last, worked) in d.items()}
        except (OSError, ValueError, TypeError, AttributeError):
            return {}

    def _note(self, day, now):
        """Remember that the arena worked this evening. The file is written once in ten minutes at most."""
        day, kept = str(day), self._evenings
        fresh = day not in kept
        first, last, worked = kept.get(day, (now, now, 0))
        worked += now - last if 0 <= now - last <= PAUSE else 0
        self._evenings = dict(sorted({**kept, day: (first, now, worked)}.items())[-4:])
        if not fresh and 0 <= now - self._noted < 600:
            return
        self._noted = now
        path = self.path.with_name(EVENINGS)
        part = path.with_suffix(".part")
        try:
            with os.fdopen(os.open(part, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                json.dump(self._evenings, f)
            os.replace(part, path)
        except OSError:
            pass  # At worst a warning comes later.

    def stalled(self, now):
        """What is missing since the last two evenings the arena worked: (rules, questions or answers, the last one's time).

        None if all is well, if the arena is off, or if it has not worked for two evenings yet."""
        with self._lock:
            book = self.read()
            if not book.on:
                return None
            done = [first for day, (first, _, worked) in sorted(self._evenings.items())
                    if first >= book.count.time and worked >= FULL and now >= market.stamp(date.fromisoformat(day), SHUT)][-2:]
            if len(done) < 2:
                return None
            rows = book.count.rows.values()
            asked = max((q["asked"] for q in rows), default=None)
            answered = max((q["answer"]["at"] for q in rows if q["answer"] and q["answer"]["ai"] is not None), default=None)
            if asked is None or asked < done[0]:
                return "questions" if book.count.rules == fingerprint() else "rules", asked
            return ("answers", answered) if answered is None or answered < done[0] else None

    def _load(self, name, read):
        """One source. A failure is remembered, shown, and tried again after a while."""
        now = _now()
        if now < self._wait.get(name, 0):
            return None
        try:
            found = read()
        except Exception as problem:  # A network or format problem. Its text may come from the site, so it is not kept.
            print(f"The arena could not read {name} ({type(problem).__name__}).", file=sys.stderr)
            self._wait[name], self.problems[name] = now + RETRY, now
            return None
        self.problems.pop(name, None)
        return found

    def _settle(self, book):
        now, due = _now(), {}
        for q in book.count.rows.values():
            if q["won"] is None and not q["void"] and now >= questions.settles(q):
                due.setdefault(q["source"], []).append(q)
        for source, rows in due.items():
            if not self._may():
                return
            # The time limit comes first, so a report read after it never counts.
            late = [q for q in rows if now >= questions.settles(q) + questions.PATIENCE]
            entries = [("void", {"q": q["id"], "why": "No usable report could be read in time."}) for q in late]
            data = self._load(source, lambda source=source: self.sources.load(source, now)) if len(late) < len(rows) else None
            for q in rows:
                found = questions.result(q, data) if data and q not in late else None
                if found is not None:
                    entries.append(("settle", {"q": q["id"], "value": found, "source": source, "hash": data["hash"]}))
            if entries:
                self._write(*entries)
            if len(entries) < len(rows):
                self._wait[source] = max(self._wait.get(source, 0), now + RETRY)  # Not published yet

    def _ask_new(self):
        now, rows = _now(), self.read().count.rows
        for source in questions.SOURCES:
            wanted = [name for name in questions.names(source, now) if name not in rows]
            if not wanted or not self._may():
                continue
            data = self._load("new:" + source, lambda source=source: self.sources.load(source, now, ahead=True))
            fresh = [q for q in questions.write(source, data, now) if q["id"] in wanted] if data else []
            if fresh and self.read().on:
                self._write(*(("ask", q) for q in fresh))
            if data and len(fresh) < len(wanted):
                self._wait["new:" + source] = now + RETRY

    def _answer(self) -> bool:
        """Ask the AI one question, all ways. False if none is left or the AI is not there."""
        now, count = _now(), self.read().count
        q = next((q for q in sorted(count.rows.values(), key=lambda q: (q["closes"], q["id"]))
                  if q["answer"] is None and now < q["closes"] - LAST), None)
        if q is None or now < self._wait.get("ai", 0):
            return False
        try:
            _need(self.model() == count.digest, "The AI model is not the one that was locked.")
            began, raw = time.monotonic(), [self.ask(q, way) for way in questions.WAYS]
        except ValueError:
            self._wait["ai"], self.problems["ai"] = now + RETRY, now
            return False
        self.problems.pop("ai", None)
        if self._stop.is_set() or _now() >= q["closes"]:
            return False
        said = [questions.judge(text, way) for text, way in zip(raw, questions.WAYS)]
        self._write(("answer", {"q": q["id"], "digest": count.digest, "said": said, "raw": [t[:4000] for t in raw],
                                "seconds": round(time.monotonic() - began)}))
        return True

    # The page

    def dispatch(self, action, payload) -> dict:
        with self._lock:
            return self._dispatch(action, payload)

    def _dispatch(self, action, payload):
        try:
            if action == "arena" and payload == {}:
                return self.status()
            if action == "arenaLock" and payload == {"understood": True}:
                digest, count = self.model(), self.read().count
                _need(count is None or (count.rules, count.digest) != (fingerprint(), digest),
                      "These rules are already locked. A new count starts only when the model or a rule changes.")
                self._write(("lock", {"rules": fingerprint(), "digest": digest, "judging": judging()}))
            elif action == "arenaSwitch" and set(payload) == {"on"} and type(payload["on"]) is bool:
                _need(self.path.exists() and self.read().counts, "Lock the rules first.")
                self._write(("switch", payload))
            elif action == "arenaGuess" and set(payload) == {"q", "chance"} and type(payload["q"]) is str:
                _need(payload["q"] in [q["id"] for q in self.offers(self.read(), _now())], "This question is not one of today’s three.")
                self._write(("guess", payload))
            else:
                raise ValueError("Unknown request.")
        except (sqlite3.Error, OSError):
            raise ValueError("The arena’s record is unavailable. Check storage and try again.") from None
        return self.status()

    @staticmethod
    def offers(book, now) -> list:
        """Up to three open questions a day, in an order that nobody chose."""
        if not book.count or not book.on:
            return []
        left = GUESSES - sum(market.new_york_day(t) == market.new_york_day(now) for t in book.guesses)
        rows = [q for q in book.count.rows.values() if q["guess"] is None and now < q["closes"]]
        return sorted(rows, key=lambda q: hashlib.sha256(q["id"].encode()).digest())[:max(0, left)]

    def status(self) -> dict:
        now, book = _now(), self.read()
        shown = {"now": now, "on": book.on, "rules": RULES, "counts": [report(c, now) for c in reversed(book.counts)],
                 "changed": bool(book.count) and book.count.rules != fingerprint(),
                 "problems": sorted({name.removeprefix("new:") for name in self.problems}), "offers": [], "open": []}
        if book.count:
            keep = ("id", "text", "facts", "closes", "day", "family", "guess")
            shown["offers"] = [{k: q[k] for k in keep} for q in self.offers(book, now)]
            for q in book.count.rows.values():
                if q["won"] is None and not q["void"]:
                    row = {k: q[k] for k in keep} | {"settles": questions.settles(q), "answered": q["answer"] is not None}
                    if q["guess"] is not None or now >= q["closes"]:  # The AI's chance stays hidden until the owner can't copy it.
                        row["ai"] = q["answer"] and q["answer"]["ai"]
                    shown["open"].append(row)
            shown["open"].sort(key=lambda q: (q["settles"], q["id"]))
        return shown


def report(count, now) -> dict:
    """How one count stands. The first number is for the main question, the rest is detail."""
    done, weeks = count.settled(), count.weeks(now)
    state, at = count.verdict(weeks)

    def table(rows):
        return {who: round(fmean(score.brier(count.said(q, who), q["won"]) for q in rows), 4) if rows else None for who in WHO if all(
            q.get(who, 0) is not None for q in rows)}
    answered = [q for q in done if q["answer"] and q["answer"]["ai"] is not None]
    bands = []
    for low, high in zip(BANDS, BANDS[1:]):
        rows = [q for q in answered if low <= q["answer"]["ai"] < high]
        if rows:
            bands.append({"low": low, "high": high, "n": len(rows), "said": round(fmean(q["answer"]["ai"] for q in rows)),
                          "won": round(100 * fmean(q["won"] for q in rows))})
    ranked = sorted(answered, key=lambda q: (score.brier(q["answer"]["ai"], q["won"]), q["id"]))
    call = lambda q: {"text": q["text"], "said": q["answer"]["ai"], "won": q["won"], "value": q["value"], "unit": q["unit"], "day": q["day"], "reason": q["answer"]["reason"]}
    both = [q for q in answered if q["guess"] is not None]
    you = {"n": len(both)}
    if both:
        you |= {name: round(fmean(score.brier(pick(q), q["won"]) for q in both), 4) for name, pick in {
            "you": lambda q: q["guess"], "ai": lambda q: q["answer"]["ai"], "both": lambda q: (q["guess"] + q["answer"]["ai"]) / 2}.items()}
        you["rows"] = [{**call(q), "guess": q["guess"]} for q in both[:-11:-1]]
    evening = {}
    for q in count.rows.values():
        if q["answer"]:
            day = str(market.new_york_day(q["answer"]["at"]))
            evening[day] = evening.get(day, 0) + q["answer"]["seconds"]
    return {"number": count.number, "since": count.time, "settled": len(done), "answered": len(answered), "state": state, "judgedAt": at, "looks": count.looks,
            "weeks": len([w for w in weeks if w["counts"]]), "thin": len([w for w in weeks if not w["counts"]]),
            "score": table(done), "families": {f: {"n": len(rows), **table(rows)} for f in questions.FAMILIES if (rows := [q for q in done if q["family"] == f])},
            "bands": bands, "best": call(ranked[0]) if ranked else None, "worst": call(ranked[-1]) if ranked else None, "you": you,
            "void": [{"text": q["text"], "why": q["void"]} for q in count.rows.values() if q["void"]][::-1][:50],
            "voids": sum(bool(q["void"]) for q in count.rows.values()),
            "silent": sum(q["won"] is not None and (not q["answer"] or q["answer"]["ai"] is None) for q in count.rows.values()),
            "minutes": round(max(evening.values()) / 60) if evening else None, "missed": missed(count, now)}


def missed(count, now) -> list:
    """Evenings since the lock without a single weather question. They stay empty."""
    asked = {q["day"] for q in count.rows.values() if q["family"] == "weather"}
    if not asked:
        return []
    day, last = date.fromisoformat(min(asked)), market.new_york_day(now)
    found = []
    while day <= last:
        if str(day) not in asked:
            found.append(str(day))
        day += timedelta(days=1)
    return found
