"""Saved forecasts and their scores. A forecast is saved before its outcome and never edited."""
from __future__ import annotations

from datetime import date
import hashlib
import json
import re

import analyst
import baseline
import planner
import stock_evidence as evidence

REASONS = {"no view": "The AI had no view.",  # Only in records from before the AI always gave its chance
           "few sources": "The AI used fewer than two kinds of evidence.",
           "near usual": "The AI's answer was too close to the usual rate to matter.",
           "no opposing case": "The AI gave no reason or no opposing case.",
           "unknown source": "The AI named a source it was not given.",
           "bad reply": "The AI's reply did not follow the format."}


def _need(ok, message="Managed account verification failed. Use a verified backup."):
    if not ok:
        raise ValueError(message)


def rules() -> str:
    """A fingerprint of the instructions, evidence rules, tilt and cost. A change starts a new count."""
    text = json.dumps([analyst.SPEC, evidence.SPEC, baseline.TILT, baseline.COST], sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def apart(rows) -> list:
    """Separate tests: every forecast of one day together, and no two whose dates overlap.

    A day on which the AI had no view about any fund tests nothing, so the next day may start instead.
    """
    days, free, kept = {}, "", []
    for r in rows:
        days.setdefault(r["day"], []).append(r)
    for day, group in sorted(days.items()):
        if day >= free and any(r["probability"] is not None for r in group):
            free = max(r["result"]["day"] if r["result"] else r["due"] for r in group)
            kept.append(group)
    return kept


def over_mix(group, falls, cost=baseline.COST):
    """Percent of the account gained or lost by following one day's forecasts instead of the plain mix.

    The shares are the ones a plan would aim for, limits included, so money for one fund comes from
    another. Every change costs `cost` when it is made and again when it is undone. None if a fund whose
    share moves has no outcome, or if the owner started over that day with another setup.
    """
    setup, made = group[0]["setup"], {r["fund"]: r for r in group}
    if any(r["setup"] != setup for r in group):
        return None
    plain = baseline.mix(setup, falls)
    goal = planner.targets(setup, falls, {f: r["tilt"] for f, r in made.items()})
    moves = {f: goal[f] - plain[f] for f in goal if goal[f] != plain[f]}
    if any(f not in made or not made[f]["result"] for f in moves):
        return None
    return sum(points * made[f]["result"]["change"] - 2 * cost * abs(points) for f, points in moves.items()) / 100


class Forecasts:
    def __init__(self, falls):
        self.rows, self.falls = {}, falls

    def asked(self, fund, day) -> bool:
        return any(f["fund"] == fund and f["day"] == day for f in self.rows.values())

    def add(self, seq, now, day, quote, d, setup):
        _need(set(d) == {"fund", "due", "by", "usual", "evidence", "probability", "tilt", "why", "reply"})
        _need(date.fromisoformat(d["due"]).isoformat() == d["due"] > day)
        _need(not self.asked(d["fund"], day), "The AI already looked at this fund today.")
        _need(set(d["by"]) == {"model", "digest", "rules", "prices"} and all(type(v) is str for v in d["by"].values())
              and re.fullmatch("[0-9a-f]{64}", d["by"]["digest"]))
        _need(type(d["usual"]) is int and 5 <= d["usual"] <= 95 and d["evidence"]
              and all(e["date"] <= day for e in d["evidence"]))
        p = d["probability"]
        _need(d["why"] in REASONS and d["tilt"] == 0 if p is None else
              type(p) is int and 1 <= p <= 99 and d["why"] == "" and type(d["tilt"]) is int and abs(d["tilt"]) <= 100)
        # The starting price is the middle of the prices saved in the same step, after the AI replied.
        # When the AI reads another service than the account (quote is None), it is that service's close that day.
        self.rows[seq] = {**d, "id": seq, "day": day, "asked": now, "result": None, "setup": setup,
                          "twice": quote["bid"] + quote["ask"] if quote else None}

    def settle(self, d):
        row = self.rows.get(d["forecast"])
        _need(row is not None and row["result"] is None)
        _need(set(d) == {"forecast", "day", "close", "actions"} | (set() if row["twice"] else {"start"}))
        _need(row["twice"] or type(d["start"]) is int and d["start"] > 0)
        _need(d["day"] >= row["due"] or any(a["kind"] == "closed" and a["day"] == d["day"] for a in d["actions"]))
        _need(type(d["close"]) is int and d["close"] >= 0 and all(row["day"] < a["day"] <= d["day"] for a in d["actions"]))
        end = evidence.worth(d["close"], d["actions"]) * 2
        began = row["twice"] or d["start"] * 2
        row["result"] = {"day": d["day"], "up": end > began, "change": float(end / began - 1) * 100}

    def ripe(self, day) -> set:
        """Funds with a forecast whose day has come and whose outcome is not saved."""
        return {r["fund"] for r in self.rows.values() if r["result"] is None and r["due"] <= day}

    def due(self, feed, now):
        """Outcome records for every forecast whose day has come. Losses are scored like gains."""
        for seq, row in self.rows.items():
            if row["result"] is None:
                found = evidence.outcome(feed, row["fund"], row["day"], row["due"], now)
                if found and row["twice"]:
                    del found["start"]
                elif found and not found["start"]:
                    continue
                if found:
                    yield "outcome", {"forecast": seq, **found}

    def scores(self) -> list:
        """One row per version, newest first. The error is the Brier score: 0 is perfect, 25 is a coin flip."""
        groups = {}
        for row in self.rows.values():
            groups.setdefault(json.dumps(row["by"], sort_keys=True), []).append(row)
        found = []
        for rows in sorted(groups.values(), key=lambda g: -g[-1]["id"]):
            views = [r for r in rows if r["probability"] is not None]
            done = [r for r in views if r["result"]]

            def error(key):
                return round(sum((r[key] / 100 - r["result"]["up"]) ** 2 for r in done) / len(done) * 100, 2) if done else None
            tests = [group for group in apart(rows) if all(r["result"] for r in group)]
            gains = [g for g in (over_mix(group, self.falls) for group in tests) if g is not None]
            found.append({"by": rows[-1]["by"], "asked": len(rows), "views": len(views), "scored": len(done),
                          "separate": len(tests), "error": error("probability"), "usualError": error("usual"),
                          "overMix": round(sum(gains), 3) if gains else None})
        return found

    def status(self, also=()) -> dict:
        """The newest forecasts, and any older one in `also`, because a decision on the page rests on it."""
        newest = set(list(self.rows)[-60:]) | set(also)
        scored = [(r["probability"] > r["usual"]) == r["result"]["up"] for r in self.rows.values()
                  if r["result"] and r["probability"] is not None]
        return {"rows": [{**{k: v for k, v in r.items() if k != "setup"}, "note": REASONS.get(r["why"], "")}
                         for r in reversed(self.rows.values()) if r["id"] in newest],
                "record": {"right": sum(scored), "wrong": len(scored) - sum(scored)},
                "scores": self.scores()}
