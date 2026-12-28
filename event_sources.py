"""Rebuild only from local public records. Archive dates, paths and clocks in docs/EVENT54.md."""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from html import unescape
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from physical import digest, require

ROOT = Path(__file__).parent / "evidence"
DAY = timedelta(days=1)


def utc(t):
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def bulletin(raw):
    """Parse the Central Park segment only. Ignore incomplete days and later stations."""
    s = raw.upper().replace("\r", "")
    match = re.search(r"^(FOUS51|CDUS41) KOKX (\d{6})([^\n]*)\n(PFMOKX|CLINYC)\b", s, re.M)
    if not match:
        return
    head, wmo, flag, product = match.groups()
    issued = re.search(r"^(\d{3,4}) ([AP]M) (E[DS]T) \w{3} (\w{3} +\d{1,2} +\d{4}) *$", s, re.M)
    if not issued:
        return
    clock, am, zone, day = issued.groups()
    try:
        local = datetime.strptime(f"{day} {clock.zfill(4)} {am}", "%b %d %Y %I%M %p")
        local = local.replace(tzinfo=ZoneInfo("America/New_York"), fold=int(zone == "EST"))
        if local.tzname() != zone:
            return
        sent = local.astimezone(timezone.utc).replace(hour=int(wmo[2:4]), minute=int(wmo[4:]))
    except ValueError:
        return
    if sent.day != int(wmo[:2]) or abs((sent-local).total_seconds()) > 600:
        return
    # Some headers lag the printed clock by one minute. Require both to be available.
    time = utc(max(local, sent))
    corrected = "CC" in flag or "CORRECT" in s[:250]
    if product == "PFMOKX" and head == "FOUS51":
        if not 14 <= local.hour < 18:
            return
        target = local.date()+DAY
        if time >= utc(local.replace(hour=18, minute=0)):
            return
        segment = s.split("&&")[0][:980]
        if not re.search(r"NYZ072-\d+-\s+CENTRAL PARK-NEW YORK NY\s+40\.78N +73\.97W", segment):
            return
        dates = re.search(r"^DATE .*$", segment, re.M)
        expected = [d.strftime("%m/%d/%y") for d in (local.date(), target)]
        if not dates or re.findall(r"\d\d/\d\d/\d\d", dates[0])[:2] != expected:
            return
        line = re.search(r"^MIN/MAX +(-?\d{1,3}) +(-?\d{1,3})", segment, re.M)
        if not line or not 39 <= line.end(2)-line.start() <= 46 or line.end(2)-line.end(1) != 12:
            return
        value = int(line[2])
    elif product == "CLINYC" and head == "CDUS41":
        target = local.date()-DAY
        expected = f"CENTRAL PARK NY CLIMATE SUMMARY FOR {target.strftime('%B').upper()} {target.day} {target.year}"
        if expected not in " ".join(s.split()) or "VALID TODAY" in s:
            return
        line = re.search(r"TEMPERATURE \(F\)\s+YESTERDAY\s+MAXIMUM +(-?\d{1,3})R?(?=\s)", s)
        if not line:
            return
        value = int(line[1])
    else:
        return
    if -60 <= value <= 140:
        return str(target), product, [time, value, corrected]


def weather(folder, days):
    files, records = {}, defaultdict(lambda: defaultdict(list))
    months = sorted({d[:7]+"-01" for d in days} | {"2013-12-01"})
    for month in months:
        for product in ("CLINYC","PFMOKX"):
            key = product+month
            blob = (folder/key).read_bytes()
            require(0 < blob.count(b"\x01") < 2000 and blob.rstrip().endswith(b"\x03"), "Incomplete NWS source")
            files[key] = digest(blob)
            for msg in blob.decode("ascii", "replace").split("\x01"):
                row = bulletin(msg)
                if row:
                    day, kind, values = row
                    require(kind == product, "NWS product mismatch")
                    if day in days and values[0] < "2016" and values not in records[day][kind]:
                        records[day][kind].append(values)
    out = []
    for day in days:
        obs = records[day]
        cutoff = datetime.fromisoformat(day).replace(hour=18,tzinfo=ZoneInfo("America/New_York"))-DAY
        out.append([day, utc(cutoff), sorted(obs["PFMOKX"]), sorted(obs["CLINYC"])])
    return dict(archives=files, rows=out)


def plain(blob):
    text = unescape(re.sub(r"<[^>]*>", " ", blob.decode("utf8","replace")))
    return " ".join(text.replace("‑","-").split())


def decisions(folder, years):
    rows, files = [], {}

    def read(key):
        blob = (folder/key).read_bytes()
        files[key] = digest(blob)
        return blob

    for year in years:
        cal = read("cal"+str(year)).decode("utf8","replace")
        stamps = sorted(set(re.findall(r"/newsevents/pressreleases/monetary("+str(year)+r"\d{4})a.htm",cal)))
        require(len(stamps) == 8, "Expected eight FOMC dates")
        for key in stamps:
            day = datetime.strptime(key,"%Y%m%d")
            statement = plain(read("fed"+key+"a"))
            require(day.strftime("%B %d, %Y") in statement, "FOMC date")
            effective = None
            hour, minute = 14, 0
            if year != 2026:
                minutes = plain(read("minutes"+key))
                clock = re.findall(r"statement below to be released at (\d+):(\d+) p\.m\.", minutes)
                require(len(clock)==1, "Ambiguous FOMC release time")
                hour, minute = map(int,clock[0])
                hour = hour % 12 + 12
                require((hour,minute) in ((12,30),(14,0),(14,15)), "Unknown meeting time")
            issued = utc(day.replace(hour=hour,minute=minute,tzinfo=ZoneInfo("America/New_York")))
            if year == 2026:
                require("For release at 2:00 p.m. E" in statement, "FOMC clock")
                note = plain(read("fed"+key+"a1"))
                effective = str(day.date()+DAY)
                require("Effective "+(day+DAY).strftime("%B %d, %Y") in note, "FOMC implementation")
                ranges = {"3-1/2 to 3-3/4":350, "3-3/4 to 4":375, "4 to 4-1/4":400}
                vote = re.search(r"Committee decided to (raise|maintain) the target range for the federal funds rate [^.]+", statement)
                require(vote is not None, "Missing majority statement")
                matches = [v for k,v in ranges.items() if k+" percent" in vote[0]]
                require(len(matches)==1, "Ambiguous range")
                lower = matches[0]
                move = "raise" if vote[1]=="raise" else "hold"
                require(move=="raise" or "to maintain the target range" in statement, "FOMC action")
            elif key == "20151216":
                require("to 1/4 to 1/2 percent" in statement, "Hike")
                require("Effective December 17, 2015" in plain(read("fedimpl")), "Implementation date")
                effective, lower, move = "2015-12-17",25,"raise"
            else:
                require("0 to 1/4 percent" in statement, "Range")
                lower, move = 0,"hold"
            rows.append([str(day.date()), issued, effective, lower, lower+25, move])
    return dict(archives=files, rows=rows)


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("source", choices=["weather","fed"])
    p.add_argument("folder",type=Path)
    args=p.parse_args()
    calendar=json.loads((ROOT/"event54-calendar.json").read_bytes())
    result = (weather(args.folder,calendar["weather"]) if args.source=="weather"
              else decisions(args.folder,calendar["fedYears"]))
    print(json.dumps(result, separators=(",",":"), sort_keys=True))
