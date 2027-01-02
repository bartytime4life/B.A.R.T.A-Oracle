"""The arena's three public agencies. Every reader returns checked numbers and dates, never the agency's own text.

One direct HTTPS read each, without a key, a redirect or anything about the owner. A page whose layout changed is
refused, so a wrong number can't settle a question.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import re
from urllib.request import HTTPRedirectHandler, Request, build_opener

from arena_questions import CITIES, TENORS
import feeds
import stock_prices as market
import stock_public

AGENT = "OracleResearch/1.0"   # The Weather Service asks for a name. This one says nothing about the owner.
LIMIT = 3_000_000
WEATHER = "https://api.weather.gov"
FUEL = "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EMM_EPMR_PTE_NUS_DPG&f=W"  # Energy Information Administration
MONTHS = {name: i for i, name in enumerate("JANUARY FEBRUARY MARCH APRIL MAY JUNE JULY AUGUST SEPTEMBER OCTOBER NOVEMBER DECEMBER".split(), 1)}


def need(ok, message="The page does not have the expected layout."):
    if not ok:
        raise ValueError(message)


class _Stay(HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def get(url, accept="*/*") -> bytes:
    need(url.startswith("https://"))
    with build_opener(_Stay()).open(Request(url, headers={"User-Agent": AGENT, "Accept": accept}), timeout=20) as response:
        raw = response.read(LIMIT + 1)
        need(response.status == 200 and 0 < len(raw) <= LIMIT)
        return raw


def _hash(*parts) -> str:
    return hashlib.sha256(b"\0".join(parts)).hexdigest()


def load(source, now, ahead=False) -> dict:
    """One source. `ahead` also reads the Weather Service's forecast, which only new questions need."""
    today = market.new_york_day(now)
    if source.startswith("weather:"):
        return weather(source[-3:], now, ahead)
    if source == "fuel":
        raw = get(FUEL)
        return {"rows": gasoline(raw.decode("utf-8"), today), "hash": _hash(raw)}
    rows = stock_public.treasury(today)
    found = [{"date": r["date"], **{t: r["values"][feeds.TENORS.index(t)] for t in TENORS}} for r in rows]
    return {"rows": found, "hash": _hash(feeds.canonical(found))}


# Fuel

def gasoline(page, today) -> list:
    """The last ten weekly prices, oldest first. Each line of the table is a month and holds up to five weeks.

    Only the newest lines are read. Some weeks of 1990 have a mark instead of a price."""
    need(re.search(r"Weekly U\.S\. Regular All Formulations Retail Gasoline Prices\s+\(Dollars per Gallon\)", page), "Another price series.")
    released = re.search(r"(?<!Next )Release Date: (\d{1,2})/(\d{1,2})/(\d{4})<", page)
    need(released)
    found = []
    for year, month, cells in re.findall(r"<td class='B6'>(?:&nbsp;|\s)*(\d{4})-([A-Z][a-z]{2})</td>(.*?)</tr>", page, re.S)[-4:]:  # Ten weeks touch four months at most.
        number = [name[:3].title() for name in MONTHS].index(month) + 1
        texts = [re.sub(r"&nbsp;|\s", "", c) for c in re.findall(r"<td class='B[35]'>(.*?)</td>", cells, re.S)]
        need(len(texts) == 10)
        for day, price in zip(texts[::2], texts[1::2]):
            need(bool(day) == bool(price) or not price)
            if not price:
                continue
            need(re.fullmatch(rf"{number:02}/\d\d", day) and re.fullmatch(r"\d\d?\.\d{3}", price))
            found.append({"date": str(date(int(year), number, int(day[3:]))), "price": float(price)})
    found, last = found[-10:], date(int(released[3]), int(released[1]), int(released[2]))
    days = [date.fromisoformat(r["date"]) for r in found]
    need(len(found) == 10 and all(d == days[0] + timedelta(days=7 * i) for i, d in enumerate(days)) and days[0].weekday() == 0)
    need(all(0.5 <= r["price"] <= 20 for r in found) and timedelta(0) < last - days[-1] < timedelta(days=7) and last <= today)
    return found


# Weather

def climate(text, code, now):
    """(day, high, normal, time issued) of one daily climate report, or None for a day that was not over."""
    text = text.upper().replace("\r", "")
    need(re.search(rf"^CDUS4\d K[A-Z]{{3}} \d{{6}}[^\n]*\nCLI{code}\b", text, re.M), "Another station's report.")
    if "VALID TODAY AS OF" in text or "VALID AS OF" in text or not re.search(r"^ *YESTERDAY *$", text, re.M):
        return None
    title = re.search(r"CLIMATE SUMMARY FOR ([A-Z]+) +(\d{1,2}),? +(\d{4})", text)
    need(title and title[1] in MONTHS)
    day = date(int(title[3]), MONTHS[title[1]], int(title[2]))
    head = re.search(r"^WEATHER ITEM +OBSERVED +TIME +RECORD +YEAR +NORMAL", text, re.M)
    line = re.search(r"^TEMPERATURE \(F\)[^\n]*\n *YESTERDAY *\n( *MAXIMUM +(-?\d{1,3})R? [^\n]*)$", text, re.M)
    need(head and line)
    # The normal value sits under its own heading. The record columns before it can be empty.
    at = head.end() - len("NORMAL") - head.start()
    normal = [m for m in re.finditer(r"(?<!\S)-?\d{1,3}(?!\S)", line[1]) if m.start() < at + 6 and m.end() > at]
    need(len(normal) == 1)
    high, usual = int(line[2]), int(normal[0][0])
    need(-60 <= high <= 140 and -30 <= usual <= 120 and day < market.new_york_day(now) + timedelta(days=1))
    return day, high, usual


def weather(code, now, ahead) -> dict:
    """The full daily reports of the last week, first version of each day, and the forecast for the coming days."""
    listed = json.loads(get(f"{WEATHER}/products/types/CLI/locations/{code}", "application/ld+json"))["@graph"]
    found, hashes = {}, []
    for item in sorted(listed, key=lambda i: datetime.fromisoformat(i["issuanceTime"]))[-20:]:
        need(re.fullmatch(r"[0-9a-f-]{36}", item["id"]) and item["productCode"] == "CLI")
        issued = datetime.fromisoformat(item["issuanceTime"])
        if issued.timestamp() > now:
            continue
        raw = _product(item["id"])
        try:
            row = climate(json.loads(raw)["productText"], code, now)
        except ValueError:
            continue  # One broken report must not hide the others. A missing day settles nothing.
        if row and str(row[0]) not in found:
            found[str(row[0])] = {"day": str(row[0]), "high": row[1], "normal": row[2]}
            hashes.append(raw)
    need(found, "No full report is listed.")
    data = {"reports": [found[d] for d in sorted(found)], "forecast": {}, "hash": _hash(*hashes)}
    if ahead:
        try:
            data["forecast"] = outlook(code)
        except (OSError, ValueError, KeyError, TypeError):
            pass  # The question can be asked without the agency's own chance.
    return data


_seen = {}


def _product(name) -> bytes:
    """A published report never changes, so each is read once while Oracle is open."""
    if name not in _seen:
        if len(_seen) > 400:
            _seen.clear()
        _seen[name] = get(f"{WEATHER}/products/{name}", "application/ld+json")
    return _seen[name]


def outlook(code) -> dict:
    """{day: forecast high} from the forecast for the airport's own square on the map."""
    point = json.loads(get(f"{WEATHER}/points/{CITIES[code][2]:.2f},{CITIES[code][3]:.2f}", "application/geo+json"))["properties"]["forecast"]
    need(re.fullmatch(re.escape(WEATHER) + r"/gridpoints/[A-Z]{3}/\d{1,3},\d{1,3}/forecast", point))
    found = {}
    for part in json.loads(get(point, "application/geo+json"))["properties"]["periods"]:
        if part["isDaytime"] is True:
            need(part["temperatureUnit"] == "F" and type(part["temperature"]) is int and -60 <= part["temperature"] <= 140)
            found[part["startTime"][:10]] = part["temperature"]
    return found

