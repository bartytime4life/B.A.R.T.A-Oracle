"""Opt-in local US equity data lab. Public provider examples only. No brokerage."""
import argparse
import csv
import hashlib
import io
import json
import math
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.request import urlopen

from fx_history import easter

# Resolve identities before requesting data. Never append by ticker alone.
ISSUES = {"AAPL": "0000320193-common", "MSFT": "0000789019-common",
          "AMZN": "0001018724-common", "TSLA": "0001318605-common"}
LIST_URL = ("https://www.alphavantage.co/query?function=LISTING_STATUS"
            "&date=2014-07-10&state=delisted&apikey=demo")
SOURCES = {f"{s}-{k}.json": f"https://eodhd.com/api/{k}/{s}.US?api_token=demo&fmt=json"
           for s in ISSUES for k in ("eod", "div", "splits")}
SOURCES["delisted.csv"] = LIST_URL
START = "2015-01-01"
MAX_SIZE = 8_388_608
# Reviewed events only. New factors may represent distributions instead of splits.
SPLITS = {"AAPL": {"2020-08-31": 4}, "AMZN": {"2022-06-06": 20},
          "TSLA": {"2020-08-31": 5, "2022-08-25": 3}, "MSFT": {}}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def iso(text):
    require(date.fromisoformat(text).isoformat() == text, "Require YYYY-MM-DD")
    return text


def sessions(end):
    """Reviewed calendar range. Empty or incomplete histories must not rank."""
    stop = date.fromisoformat(iso(end))
    require(2015 <= stop.year <= 2026, "Review session calendar before extending")
    day = date(2015, 1, 1)
    closed = {date(2018, 12, 5), date(2025, 1, 9)}
    for y in range(2015, stop.year + 1):
        closed.add(easter(y) - timedelta(days=2))
        for m, d in [(1, 1), (7, 4), (12, 25)] + ([(6, 19)] if y >= 2022 else []):
            h = date(y, m, d)
            if h.weekday() == 6:
                h += timedelta(days=1)
            elif h.weekday() == 5 and m != 1:
                h -= timedelta(days=1)
            closed.add(h)
    while day <= stop:
        m, n = day.month, day.day
        mon = day.weekday() == 0 and ((m in (1, 2) and 15 <= n <= 21)
                                      or (m == 5 and n >= 25) or (m == 9 and n <= 7))
        thanksgiving = m == 11 and day.weekday() == 3 and 22 <= n <= 28
        if day.weekday() < 5 and day not in closed and not mon and not thanksgiving:
            yield day.isoformat()
        day += timedelta(days=1)


def catalog(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    require(reader.fieldnames == "symbol,name,exchange,assetType,ipoDate,delistingDate,status".split(","),
            "Unknown listing schema")
    result = {}
    for r in reader:
        require(r["status"] == "Delisted" and r["assetType"] in ("Stock", "ETF"), "Expected delistings")
        if r["assetType"] != "Stock":
            continue
        start, end = iso(r["ipoDate"]), iso(r["delistingDate"])
        require(start <= end <= "2014-07-10" and r["exchange"] and r["symbol"], "Invalid listing")
        key = json.dumps([r["exchange"], r["symbol"], start], separators=(",", ":"))
        require(key not in result, "Duplicate issue")
        result[key] = dict(id=key, symbol=r["symbol"], start=start, end=end, recovery=None)
    require(len(result) == 428, "Review changed historical listing archive")
    return list(result.values())


def dec(value):
    require(type(value) in (Decimal, int), "Numeric quote required")
    x = Decimal(value)
    require(x.is_finite() and 0 < x <= 10000000, "Invalid market value")
    return x


def tape(symbol, prices, dividends, splits, end):
    require(all(isinstance(x, list) for x in (prices, dividends, splits)), "Invalid API response")
    calendar = list(sessions(end))
    days = set(calendar)
    require(end in days, "End must be a completed trading session")
    actions, factors = {}, {}
    for s in splits:
        day = iso(s["date"])
        if day < START:
            continue
        n, d = map(Decimal, s["split"].split("/"))
        ratio = SPLITS[symbol].get(day)
        require(day not in factors and ratio and d > 0 and n == d * ratio, "Unreviewed split or spin-off")
        factors[day] = ratio
        if day <= end:
            require(day in days, "Split session missing")
            actions[day] = [0, None, ratio, 1]
    require(factors == SPLITS[symbol], "Incomplete split history for volume normalization")
    for r in dividends:
        day = iso(r["date"])
        if not START <= day <= end:
            continue
        pay = iso(r["paymentDate"])
        require(day in days and pay in days and pay >= day and r["currency"] == "USD"
                and day not in actions, "Unresolved dividend or payment beyond cutoff")
        cents = dec(r["unadjustedValue"]) * 100
        require(cents * 2 == int(cents * 2), "Unsupported fractional dividend")
        actions[day] = [float(cents), pay, 1, 1]
    # Check complete historical calendar years, including 2026 after December 23.
    for y in range(2015, int(end[:4]) + int(end[5:] >= "12-24")):
        quarters = [(int(d[5:7])-1)//3 for d, event in actions.items()
                    if d.startswith(str(y)) and event[0]]
        require(sorted(quarters) == ([0, 1, 2, 3] if symbol in ("AAPL", "MSFT") else []),
                "Historical payout pattern changed")
    bars, rows = [], []
    rounded = estimated = 0
    for r in prices:
        day = iso(r["date"])
        if not START <= day <= end:
            continue
        raw = {k: dec(r[k]) for k in ("open", "high", "low", "close")}
        require(raw["low"] <= min(raw["open"], raw["close"])
                and max(raw["open"], raw["close"]) <= raw["high"], "OHLC out of bounds")
        values = {k: v.quantize(Decimal(".01"), rounding=ROUND_HALF_UP) for k, v in raw.items()}
        rounded += values != raw
        divisor = math.prod(n for d, n in factors.items() if d > day)
        v = r["volume"]
        require(type(v) is int and divisor <= v < 2**53, "Invalid volume")
        estimated += bool(v % divisor)
        bars.append(dict(date=day, volume=v//divisor, **{k: float(v) for k, v in values.items()}))
        rows.append([day, int(100*values["close"]), *actions.get(day, [])])
    require([r[0] for r in rows] == calendar, f"{symbol}: missing, extra, duplicate or unordered session")
    return dict(symbol=symbol, issue=ISSUES[symbol], source="EODHD personal example · through " + end
                + " · cent model · volume reconstructed · survivor sample",
                basis="raw USD cents", bars=bars, rows=rows, roundedBars=rounded,
                volumeFloors=estimated, splits=sum(v[2] != 1 for v in actions.values()),
                dividends=sum(v[0] > 0 for v in actions.values()))


def build(folder, end=None):
    blobs = {}
    for name in SOURCES:
        path = folder / name
        require(0 < path.stat().st_size <= MAX_SIZE, "Invalid file size")
        blobs[name] = path.read_bytes()
    def load(symbol, field):
        return json.loads(blobs[f"{symbol}-{field}.json"], parse_float=Decimal)
    prices = {s: load(s, "eod") for s in ISSUES}
    if end is None:
        ends = {p[-1]["date"] for p in prices.values()}
        require(len(ends) == 1, "Mixed vintages. Verify sources and specify a common cutoff")
        end = ends.pop()
    require(iso(end) < datetime.now(timezone.utc).date().isoformat(), "Use completed prior sessions")
    stocks = [tape(s, prices[s], load(s, "div"), load(s, "splits"), end) for s in ISSUES]
    return dict(format="oracle-us-1", through=end, stocks=stocks,
                delisted=catalog(blobs["delisted.csv"]), scope="survivor-examples",
                sha256={k: hashlib.sha256(v).hexdigest() for k, v in blobs.items()},
                built=datetime.now(timezone.utc).isoformat())


def check_revision(previous, new):
    require(previous["format"] == new["format"] and previous["through"] <= new["through"],
            "Archive format changed or history truncated")
    require(previous["delisted"] == new["delisted"], "Review listing revisions")
    require(len(previous["stocks"]) == len(new["stocks"]), "Review universe changes")
    for old, current in zip(previous["stocks"], new["stocks"]):
        for key in ("issue", "symbol"):
            require(old[key] == current[key], "Security identity changed")
        for key in ("rows", "bars"):
            require(old[key] == current[key][:len(old[key])],
                    f"{old['symbol']} {key} revised. Compare vintages before proceeding.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="New folder outside the repository on data storage")
    parser.add_argument("--offline", action="store_true", help="Reuse previously downloaded files")
    parser.add_argument("--through", help="Last completed session, YYYY-MM-DD")
    parser.add_argument("--previous", type=Path, help="Check against prior private JSON archive")
    args = parser.parse_args()
    folder = args.archive.resolve()
    require(not folder.is_relative_to(Path(__file__).resolve().parent), "Keep personal data outside Git")
    if not args.offline:
        folder.mkdir(mode=0o700, parents=True, exist_ok=False)
        for name, url in SOURCES.items():
            with urlopen(url, timeout=45) as resp:
                require(resp.geturl() == url, "Unexpected redirect")
                raw = resp.read(MAX_SIZE+1)
                require(0 < len(raw) <= MAX_SIZE, "Invalid response size")
            with (folder / name).open("xb") as f:
                f.write(raw)
            time.sleep(1)
    data = build(folder, args.through)
    if args.previous:
        require(args.previous.stat().st_size <= MAX_SIZE, "Invalid previous archive size")
        check_revision(json.loads(args.previous.read_text("utf-8")), data)
    path = folder / ("oracle-us-" + data["through"] + ".json")
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"), allow_nan=False)
    print(path, "Private research only. Historical universe incomplete. No rankings.")
    for s in data["stocks"]:
        print(s["symbol"], len(s["bars"]), "bars", s["splits"], "splits", s["dividends"], "dividends")


if __name__ == "__main__":
    main()
