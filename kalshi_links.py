"""Find locked forecasts that a paper order can point to. Reads both journals and changes neither."""
from __future__ import annotations

import hashlib
import json

import kalshi_weather as weather

LOCKED = ("case", "rule", "cohort", "prob", "cutoff", "model", "locked")


def _need(ok, message):
    if not ok:
        raise ValueError(message)


class Forecasts:
    def __init__(self, home, journal):
        self._home, self._journal = home, journal

    def _manual(self, now):
        """Journal entries still waiting for their outcome."""
        return {r["case"]: r for r in self._journal() if "outcome" not in r and now < r["cutoff"]}

    def options(self, event, now) -> list:
        rows = []
        day = weather.day_of(event)
        if day:
            rows += [{"source": "weather", "case": key, "about": self._about(row), "chance": None}
                     for key, row in weather.locked_cases(self._home).items() if row["day"] == day]
        return rows + [{"source": "journal", "case": key, "about": row["rule"], "chance": row["prob"]}
                       for key, row in self._manual(now).items()]

    @staticmethod
    def _about(row):
        return f"Central Park high for {row['day']}, {row['lead']} forecast {row['high']}°F, {weather.VERSION}"

    def weather_case(self, case):
        """One pending weather forecast, or None."""
        return weather.locked_cases(self._home).get(case)

    def find(self, source, case, market, now) -> dict:
        """The forecast as it stands now. `chance` is the chance of Yes in hundredths of a percent."""
        if source == "journal":
            row = self._manual(now).get(case)
            _need(row is not None, "That forecast is missing, resolved or past its cutoff.")
            fixed = json.dumps({k: row[k] for k in LOCKED if k in row}, sort_keys=True, ensure_ascii=False)
            return {"source": source, "case": case, "receipt": hashlib.sha256(fixed.encode()).hexdigest(),
                    "locked": row["locked"], "chance": row["prob"], "about": row["rule"]}
        _need(source == "weather", "Choose a listed forecast.")
        row = weather.locked_cases(self._home).get(case)
        _need(row is not None, "That forecast is missing or already resolved.")
        _need(weather.day_of(market["event"]) == row["day"], "That forecast is for a different day or contract.")
        low, top = weather.span(market["strike"])
        return {"source": source, "case": case, "receipt": row["receipt"], "locked": weather.locked_at(row),
                "chance": round(weather.chance(row["high"], low, top) * 10_000), "about": self._about(row)}
