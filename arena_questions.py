"""The arena's questions: which are written, when each closes, how it settles, and how the local AI is asked.

Everything here follows fixed rules from dated public numbers, so nobody picks an interesting question. Text from a
source never reaches the AI. Only numbers and dates that were checked do.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
from math import erf, sqrt
import re

import analyst
import stock_prices as market

DAY = 86400
PATIENCE = 5 * DAY       # Seconds after a question could settle until it is void
FAMILIES = {"weather": "Weather", "rates": "Interest rates", "fuel": "Fuel prices"}
# Name, hours behind UTC in standard time, latitude and longitude of the airport, and how often in percent its high was above
# the normal one from 2018 to 2025, from NOAA's daily records and its 1991 to 2020 normals. New York is left out: the
# weather study and the New York high test have it. A report's day runs on standard time all year.
CITIES = {"ORD": ("Chicago", 6, 41.98, -87.90, 54), "LAX": ("Los Angeles", 8, 33.94, -118.39, 37), "DFW": ("Dallas", 6, 32.90, -97.04, 59),
          "MIA": ("Miami", 5, 25.79, -80.32, 63), "DEN": ("Denver", 7, 39.85, -104.66, 58), "SEA": ("Seattle", 8, 47.44, -122.31, 43),
          "ATL": ("Atlanta", 5, 33.63, -84.44, 57), "BOS": ("Boston", 5, 42.36, -71.01, 52)}
TENORS = {"2Y": "2-year", "10Y": "10-year", "30Y": "30-year"}
SOURCES = (*(f"weather:{c}" for c in CITIES), "rates", "fuel")
WARM = 1.5               # Weather's simple rule: points for each degree the last full report was above normal. It fits the same eight years.
NARROW = (20, 80)        # It never says less or more than this.
FUEL = (49, 67, 31)      # Percent of weeks from 2018 to 2025 in which US regular gasoline rose: all, after a rise, and after no rise.
MISSES = 3.5             # Degrees. The assumed typical error of the Weather Service's forecast for the next day.
ABOUT = ("Every day, for eight cities: will tomorrow’s high be above the normal high? Every week: will the 2, 10 and 30-year "
         "Treasury yields end the next week higher, and will the US average price of regular gasoline be higher on Monday? "
         "No change counts as No.")

SYSTEM = ("You are a careful forecaster. Estimate the chance asked for, using only the dated facts you are given and general knowledge. "
          "The usual rate is how often this happens. Start from it and move away only for a reason, and only as far as that reason supports. ")
END = "Give your reason in at most 40 words, then the chance as a whole number from 1 to 99. Reply only with the JSON format."
WAYS = {
    "plain": "Give the chance that the answer is Yes. ",
    "sides": "First weigh the best case for No, then the best case for Yes. Then give the chance that the answer is Yes. ",
    "no": "Give the chance that the answer is No. "}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["reason", "chance"],
          "properties": {"reason": {"type": "string"}, "chance": {"type": "integer", "minimum": 1, "maximum": 99}}}
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 300}
WAIT = 120
VERSION = 2              # Raise it when code below changes what is asked, when, or how it settles.
SPEC = [VERSION, CITIES, TENORS, WARM, NARROW, FUEL, MISSES, PATIENCE, SYSTEM, END, WAYS, SCHEMA, OPTIONS]
FIELDS = {"id", "family", "source", "text", "day", "closes", "level", "unit", "facts", "usual", "simple", "agency"}


def _whole(x) -> int:
    return min(99, max(1, round(x)))


def _long(day) -> str:
    return f"{day:%A, %B} {day.day}, {day.year}"


def _utc(day, hour) -> int:
    return int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp()) + hour * 3600


def _monday(day) -> date:
    """The Monday after this week."""
    return day + timedelta(days=7 - day.weekday())


def names(source, now) -> list:
    """The questions that this evening should have from one source."""
    today = market.new_york_day(now)
    if source.startswith("weather:"):
        return [f"{source.replace(':', '-')}-{today + timedelta(days=1)}"]
    if today.weekday() < 4:
        return []  # Friday's yields decide what is asked about the week after.
    if source == "fuel":
        return [f"fuel-US-{_monday(today)}"]
    return [f"rates-{tenor}-{_monday(today) + timedelta(days=4)}" for tenor in TENORS]


def _q(name, family, source, text, day, closes, level, unit, facts, usual, simple, agency=None) -> dict:
    return {"id": name, "family": family, "source": source, "text": text, "day": str(day), "closes": closes, "level": level, "unit": unit,
            "facts": [[str(d), t] for d, t in facts], "usual": usual, "simple": simple, "agency": agency}


def write(source, data, now) -> list:
    """This evening's questions from one source. Fewer, or none, if a number they need is not out yet."""
    today = market.new_york_day(now)
    if source.startswith("weather:"):
        return _weather(source, data, today)
    return _fuel(data, today) if source == "fuel" else _rates(data, today)


def _weather(source, data, today):
    code = source[-3:]
    city, behind, usual = CITIES[code][0], CITIES[code][1], CITIES[code][4]
    day = today + timedelta(days=1)
    known = [r for r in data["reports"] if r["day"] < str(today)][-5:]
    if not known or known[-1]["day"] < str(today - timedelta(days=2)):
        return []
    last = known[-1]
    level = last["normal"]
    simple = min(NARROW[1], max(NARROW[0], round(usual + WARM * (last["high"] - level))))
    seen = data.get("forecast", {}).get(str(day))
    agency = None if seen is None else _whole(50 * (1 + erf((seen - level - 0.5) / MISSES / sqrt(2))))
    facts = [(r["day"], f"The high was {r['high']}°F. The normal high for that day is {r['normal']}°F.") for r in known]
    return [_q(f"weather-{code}-{day}", "weather", source, f"Will the high in {city} be above {level}°F on {_long(day)}?", day,
               _utc(day, behind), level, "°F", facts, usual, simple, agency)]


def _rates(data, today):
    if today.weekday() < 4:
        return []
    monday = _monday(today)
    known = [r for r in data["rows"] if r["date"] < str(monday)][-6:]
    first = str(monday - timedelta(days=7))
    if not known or known[-1]["date"] < (str(today) if today.weekday() == 4 else first):
        return []
    friday, rows = monday + timedelta(days=4), []
    for tenor, name in TENORS.items():
        level = known[-1][tenor]
        facts = [(r["date"], f"The {name} Treasury yield was {r[tenor]:.2f}%.") for r in known]
        rows.append(_q(f"rates-{tenor}-{friday}", "rates", "rates", f"Will the {name} Treasury yield end the week of {_long(friday)} above {level:.2f}%?", friday,
                       market.stamp(monday, (0, 0)), level, "%", facts, 50, 50))
    return rows


def _fuel(data, today):
    """The agency asks the stations on Monday, so the question closes before that day begins."""
    if today.weekday() < 4:
        return []
    monday = _monday(today)
    known = [r for r in data["rows"] if r["date"] < str(monday)][-6:]
    if len(known) < 2 or known[-1]["date"] != str(monday - timedelta(days=7)):
        return []
    level = known[-1]["price"]
    facts = [(r["date"], f"The average US price of regular gasoline was ${r['price']:.3f} a gallon.") for r in known]
    return [_q(f"fuel-US-{monday}", "fuel", "fuel", f"Will the average US price of regular gasoline be above ${level:.3f} a gallon on {_long(monday)}?", monday,
               market.stamp(monday, (0, 0)), level, "$", facts, FUEL[0], FUEL[1] if level > known[-2]["price"] else FUEL[2])]


def settles(q) -> int:
    """The first moment worth looking for the answer."""
    day = date.fromisoformat(q["day"])
    if q["family"] == "weather":
        return q["closes"] + 32 * 3600   # 8 AM the next morning, standard time there
    if q["family"] == "fuel":
        return market.stamp(day + timedelta(days=1), (18, 0))  # Published on Tuesday, or a day later after a holiday
    return market.stamp(day + timedelta(days=3), (12, 0))  # Friday can be a holiday, so wait until Monday.


def result(q, data):
    """The measured value, or None if it is not out."""
    if q["family"] == "weather":
        return next((r["high"] for r in data["reports"] if r["day"] == q["day"]), None)
    if q["family"] == "fuel":
        return next((r["price"] for r in data["rows"] if r["date"] == q["day"]), None)
    if not data["rows"] or data["rows"][-1]["date"] < q["day"]:
        return None  # A late Friday looks like a holiday until the next day is out.
    first = str(date.fromisoformat(q["day"]) - timedelta(days=4))
    return next((r[q["id"].split("-")[1]] for r in reversed(data["rows"]) if first <= r["date"] <= q["day"]), None)


def check(d):
    """Whether a saved question has the right shape."""
    chances = [d["usual"], d["simple"], *([] if d["agency"] is None else [d["agency"]])]
    if (set(d) != FIELDS or d["family"] not in FAMILIES or d["source"] not in SOURCES or type(d["level"]) not in (int, float)
            or type(d["closes"]) is not int or not re.fullmatch(r"[a-zA-Z0-9-]{1,60}", d["id"]) or str(date.fromisoformat(d["day"])) != d["day"]
            or any(type(c) is not int or not 1 <= c <= 99 for c in chances)):
        raise ValueError("Unexpected question.")


# The AI

def request(q, way) -> dict:
    """The whole request. It holds the question, its dated facts and the usual rate, and nothing else."""
    usual = 100 - q["usual"] if way == "no" else q["usual"]
    return {"model": analyst.MODEL, "system": SYSTEM + WAYS[way] + END, "stream": False, "think": False, "keep_alive": "2m", "format": SCHEMA, "options": OPTIONS,
            "prompt": json.dumps({"question": q["text"], "facts": q["facts"], "usualRatePercent": usual}, ensure_ascii=True)}


def ask(q, way) -> str:
    answer = analyst._call("POST", "/api/generate", request(q, way), WAIT)
    if answer.get("model") != analyst.MODEL or answer.get("done") is not True or type(answer.get("response")) is not str:
        raise ValueError("The local AI model did not finish.")
    return answer["response"]


def _reply(raw):
    try:
        r = json.loads(raw)
        good = type(r) is dict and set(r) == {"reason", "chance"} and type(r["reason"]) is str and type(r["chance"]) is int and 1 <= r["chance"] <= 99
        return r if good else None
    except (ValueError, TypeError, RecursionError):
        return None


def judge(raw, way):
    """The chance of Yes in percent, or None for a reply that does not fit."""
    r = _reply(raw)
    return r and (100 - r["chance"] if way == "no" else r["chance"])


def reason(raw) -> str:
    r = _reply(raw)
    return " ".join("".join(c if c.isprintable() else " " for c in r["reason"]).split())[:400] if r else ""
