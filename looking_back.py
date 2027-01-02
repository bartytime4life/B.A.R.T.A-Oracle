"""The time machine and the Sunday letter: any past day as Oracle saw it, and one page about each week.

Both replay the saved records only up to the end of that day and then stop. What came later is never read, so it can't
appear. Nothing is saved, because the same records always give the same page.
"""
from __future__ import annotations

from contextlib import closing
from datetime import date, timedelta
import json
from pathlib import Path
import sqlite3

import arena
import arena_score as score
from kalshi_paper import ZERO, _encode, _receipt
import stock_paper
import stock_prices as market

FEW = 60     # Letters offered
KEEP = ("fund", "side", "shares", "limit", "state", "written", "filled", "price", "note", "id")


def _need(ok, message="The record did not pass its checks. Use a verified backup."):
    if not ok:
        raise ValueError(message)


def end_of(day) -> int:
    """The first second after a day in New York."""
    return market.stamp(day + timedelta(days=1), (0, 0))


def replay(path, book, until):
    """Apply every entry saved before `until` to an empty book, with the same checks as the live record."""
    seq, head = 0, ZERO
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=4)) as db:
        for number, stamp, kind, body, prev, receipt in db.execute("SELECT seq,time,kind,body,prev,hash FROM events WHERE time < ? ORDER BY seq", (until,)):
            data = json.loads(body)
            _need(number == seq + 1 and prev == head and _encode(data) == body and _receipt(number, stamp, kind, body, prev) == receipt)
            book.apply(number, stamp, kind, data)
            seq, head = number, receipt
    return book if seq else None


class LookingBack:
    ACTIONS = frozenset({"lookBack", "letters", "letter"})

    def __init__(self, server):
        self.server = server

    def desk(self):
        return self.server.market or self.server.managed

    def today(self) -> date:
        return market.new_york_day(self.desk().now())

    def _books(self, until) -> tuple:
        desk, practice = self.desk(), self.server.arena
        account = replay(desk.path, stock_paper._Book(desk.rules), until) if desk.path.exists() else None
        quiz = replay(practice.path, arena._Book(), until) if practice is not None and practice.path.exists() else None
        return account, quiz

    def first(self):
        """The day of the first saved entry, or None."""
        path = self.desk().path
        if not path.exists():
            return None
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=4)) as db:
            return market.new_york_day(db.execute("SELECT MIN(time) FROM events").fetchone()[0])

    def dispatch(self, action, payload) -> dict:
        try:
            if action == "letters" and payload == {}:
                return {"weeks": [str(w) for w in self.weeks()], "first": str(self.first() or ""), "today": str(self.today())}
            _need(action in ("lookBack", "letter") and set(payload) == {"day"} and isinstance(payload["day"], str), "Choose a day.")
            try:
                day = date.fromisoformat(payload["day"])
            except ValueError:
                raise ValueError("Choose a day.") from None
            if action == "letter":
                _need(day in self.weeks(), "There is no letter for that week.")
                return self.letter(day)
            first = self.first()
            _need(first is not None, "Nothing was saved yet.")
            _need(first <= day <= self.today(), f"Choose a day from {first:%B} {first.day}, {first.year} to today.")
            return self.look(day)
        except (ValueError, TypeError, KeyError, sqlite3.Error, OSError) as problem:
            if type(problem) is ValueError:
                raise
            raise ValueError("The record could not be read. Check storage and try again.") from None

    # The time machine

    def look(self, day) -> dict:
        until = end_of(day)
        at = min(until - 1, self.desk().now())  # Today is shown as it is now, not as tonight will be.
        account, quiz = self._books(until)
        shown = {"day": str(day), "account": None, "forecasts": [], "orders": [], "arena": None,
                 "articles": self.server.reading.on_day(until)}  # Only what had arrived by then
        if account is not None and account.setup is not None:
            s = account.status(at)
            shown.update(
                account={"equity": s["equity"], "cash": s["cash"], "start": account.setup["dollars"] * 100, "stopped": s["stopped"], "marked": s["marked"],
                         "positions": s["positions"], "compare": {k: v["end"] for k, v in s["compare"]["rows"].items() if v}},
                orders=[{k: o.get(k) for k in KEEP} for o in (s["waiting"] + s["history"])[:20]],
                forecasts=[{"fund": f["fund"], "day": f["day"], "due": f["due"], "probability": f["probability"], "usual": f["usual"], "note": f["note"], "result": f["result"],
                            "reason": (f["reply"] or {}).get("reason", ""), "opposing": (f["reply"] or {}).get("opposing", ""),
                            "evidence": [[e["date"], e["source"], e["text"]] for e in f["evidence"]]} for f in s["forecasts"]["rows"][:9]])
        if quiz is not None and quiz.count:
            rows = [q for q in quiz.count.rows.values() if q["won"] is None and not q["void"]]
            mine = arena.report(quiz.count, at)
            shown["arena"] = {"settled": mine["settled"], "score": mine["score"], "open": [
                {"text": q["text"], "ai": q["answer"] and q["answer"]["ai"], "guess": q["guess"]} for q in rows if q["guess"] is not None or q["closes"] < self.desk().now()][:12]}
        return shown

    # The letter

    def weeks(self) -> list:
        """The Sundays with a letter, newest first. Each covers the seven days before it."""
        first, today = self.first(), self.today()
        if first is None:
            return []
        sunday = today - timedelta(days=(today.weekday() + 1) % 7)
        found = []
        while sunday > first and len(found) < FEW:
            found.append(sunday)
            sunday -= timedelta(days=7)
        return found

    def letter(self, sunday) -> dict:
        until, since = end_of(sunday - timedelta(days=1)), end_of(sunday - timedelta(days=8))
        account, quiz = self._books(until)
        letter = {"day": str(sunday), "from": str(sunday - timedelta(days=7)), "to": str(sunday - timedelta(days=1)),
                  "expected": [], "happened": [], "wrong": None, "account": None, "work": None, "next": [], "arena": []}
        if account is not None and account.setup is not None:
            before, _ = self._books(since)
            old = before.forecasts.rows if before else {}
            for f in account.forecasts.rows.values():
                item = {k: f[k] for k in ("fund", "probability", "usual", "due", "day")}
                if f["id"] not in old:
                    letter["expected"].append(item)
                if f["result"] and not (f["id"] in old and old[f["id"]]["result"]):
                    item |= {"up": f["result"]["up"], "change": round(f["result"]["change"], 2)}
                    letter["happened"].append(item)
            missed = [d for d in letter["happened"] if d["probability"] is not None and (d["probability"] > 50) != d["up"]]
            letter["wrong"] = max(missed, key=lambda d: score.brier(d["probability"], d["up"]), default=None)
            now = account.status(until - 1)
            same = before is not None and before.setup is not None and before.started == account.started
            was = before.status(since - 1)["compare"] if same else None
            start = account.setup["dollars"] * 100
            letter["account"] = {k: {"now": v["end"], "week": v["end"] - (was["rows"][k]["end"] if was and was["rows"].get(k) else start), "start": v["end"] - start}
                                 for k, v in now["compare"]["rows"].items() if v}
            if now["job"]:
                runs = [r for r in now["job"]["runs"] if letter["from"] <= r["day"] <= letter["to"] and r["kind"] == "week"]
                missing = [m["day"] for m in now["job"]["missed"] if letter["from"] <= m["day"] <= letter["to"]]
                letter["work"] = "missed" if missing else runs[0]["state"] if runs else "off" if not now["job"]["on"] else "none"
                if now["job"]["on"] and not now["stopped"]:
                    letter["next"].append(["work", now["job"]["next"]])
            letter["next"] += [["due", f["due"], f["fund"]] for f in account.forecasts.rows.values()
                               if not f["result"] and f["due"] <= str(sunday + timedelta(days=6))]
        for count in quiz.counts if quiz is not None else []:  # One entry for each set of rules, because their scores don't mix.
            done = [q for q in count.settled() if q["settled"] >= since]
            if done:
                error = lambda who: round(sum(score.brier(count.said(q, who), q["won"]) for q in done) / len(done), 4)
                answered = [q for q in done if q["answer"] and q["answer"]["ai"] is not None]
                worst = max(answered, key=lambda q: score.brier(q["answer"]["ai"], q["won"]), default=None)
                letter["arena"].append({"n": len(done), "ai": error("ai"), "usual": error("usual"), "simple": error("simple"), "current": count is quiz.count,
                                        "worst": worst and {"text": worst["text"], "said": worst["answer"]["ai"], "won": worst["won"]}})
        letter["quiet"] = not (letter["expected"] or letter["happened"] or letter["arena"])
        return letter
