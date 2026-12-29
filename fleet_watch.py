"""Opt-in daily FMCSA observations with a durable cooldown and an offline inbox."""
import argparse
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from http.client import HTTPException
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import sqlite3
import time
from urllib.error import HTTPError
from urllib.request import Request, build_opener
from urllib.parse import urlencode

from physical import CARRIERS, COMPANIES, FMCSA, RefuseRedirect, Rejected, archive_fleet, canonical, check, digest, require, save_fleet, snapshot

class Unavailable(Exception):
    """A fixed, operator-safe message."""


BASE = "https://data.transportation.gov/"
META = BASE+"api/views/az4n-8mr2"
API = BASE+"resource/az4n-8mr2.json?"+urlencode({
    "$select":"dot_number,legal_name,power_units,total_drivers,mcs150_date,status_code",
    "$where":"dot_number in ("+",".join(sorted((c[2] for c in CARRIERS.values()), key=int))+")",
    "$order":"dot_number", "$limit":len(CARRIERS)+1})
UTC = timezone.utc


def read(url):
    req = Request(url, headers={"User-Agent":"Oracle fleet research","Accept":"application/json"})
    with build_opener(RefuseRedirect()).open(req, timeout=45) as r:
        raw = r.read(500001)
        part = "Release details" if url == META else "Carrier records"
        check(r.status == 200, part+": unexpected status")
        check(len(raw) <= 500000, part+": reply too large")
        check(r.headers.get_content_type() == "application/json", part+": reply is not JSON")
        return raw


def collect(folder, now, fetch=read):
    try:
        meta = json.loads(fetch(META))
        found = meta["id"]
        rights = meta["metadata"]["custom_fields"]["Common Core 3"]["Rights"]
        updated = datetime.fromtimestamp(meta["rowsUpdatedAt"], UTC)
    except Rejected:
        raise
    except (ValueError, KeyError, TypeError, IndexError, OverflowError) as exc:
        raise Rejected("Release details: a field is missing or unreadable") from exc
    check(found == "az4n-8mr2", "Release details: different dataset")
    check(rights == "public", "Release details: public access is not stated")
    check(updated <= now, "Release details: dated in the future")
    check(now-updated <= timedelta(days=7), "Release details: more than seven days old")
    raw = fetch(API)
    try:
        rows = json.loads(raw)
    except ValueError as exc:
        raise Rejected("Carrier records: unreadable reply") from exc
    check(isinstance(rows,list) and len(rows)<=len(CARRIERS), "Carrier records: unexpected list")
    values, held = snapshot(rows, updated.date())
    return save_fleet(folder, now.date(), digest(raw), values, held, published=updated.isoformat(), query=API)


def retry_after(value, now):
    try:
        if value.isdigit():
            return now + timedelta(seconds=int(value))
        return parsedate_to_datetime(value).astimezone(UTC)
    except (ValueError, TypeError, OverflowError):
        return now + timedelta(days=1)


def tick(folder, now, fetch=read):
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(folder/"fleet.sqlite3")) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS attempts(at TEXT PRIMARY KEY, status TEXT, due TEXT)")
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT status,due FROM attempts ORDER BY at DESC LIMIT 1").fetchone()
        if prior and now < datetime.fromisoformat(prior[1]):
            return dict(status=prior[0], due=prior[1], skipped=True)
        stamp = now.isoformat()
        db.execute("INSERT INTO attempts VALUES(?,?,?)",(stamp,"PENDING",(now+timedelta(hours=6)).isoformat()))
        db.commit()
        due = now + timedelta(hours=6)
        reason = None
        try:
            collect(folder,now,fetch)
            state = "OK"
            due = now + timedelta(days=1)
        except HTTPError as exc:
            state = "HTTP "+str(exc.code)
            due = max(due, retry_after((exc.headers or {}).get("Retry-After","0"),now))
            exc.close()
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError, IndexError) as exc:
            state = "REVIEW"
            reason = str(exc) if isinstance(exc, Rejected) else "A field is missing or unreadable"
        except (HTTPException, OSError):
            state = "UNAVAILABLE"
        db.execute("UPDATE attempts SET status=?,due=? WHERE at=?",(state,due.isoformat(),stamp))
        if reason:
            # A separate table, so an older Oracle can still write to this journal.
            db.execute("CREATE TABLE IF NOT EXISTS reasons(at TEXT PRIMARY KEY, reason TEXT)")
            db.execute("INSERT INTO reasons VALUES(?,?)",(stamp,reason))
        return dict(status=state, due=due.isoformat(), skipped=False, reason=reason)


def classify(a, b, day):
    delta = b["units"]-a["units"]
    age = (day-date.fromisoformat(b["form"])).days
    state = "Expansion" if delta>0 else "Contraction" if delta<0 else "Unchanged"
    if age>365 or age<0:
        state = "Stale form"
    elif b["form"] <= a["form"]:
        state = "Review revision" if delta or b["drivers"]!=a["drivers"] else "Same form"
    elif min(a["units"],b["units"]) == 0:
        state = "Review zero"
    return dict(direction=state, units=b["units"], drivers=b["drivers"], delta=delta,
                percent=round(100*delta/a["units"],2) if a["units"] else None,
                driverDelta=b["drivers"]-a["drivers"], form=b["form"], age=age)


def report(folder, today=None):
    today = today or datetime.now(UTC).date()
    path = folder/"fleet.sqlite3"
    result = dict(tradeEligible=False, source=FMCSA, events=[], attempt=None, latest=None, stale=True,
                  carriers={k: dict(cik=c[0], name=c[1], scope=c[4]) for k, c in CARRIERS.items()}, first={})
    if not path.is_file():
        return result
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        tables = {x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "attempts" in tables:
            r = db.execute("SELECT at,status,due FROM attempts ORDER BY at DESC LIMIT 1").fetchone()
            if r:
                why = db.execute("SELECT reason FROM reasons WHERE at=?",(r[0],)).fetchone() if "reasons" in tables else None
                result["attempt"] = dict(at=r[0],status=r[1],due=r[2],reason=why[0] if why else None)
        if "census" not in tables:
            return result
        previous, seen, events = None, {}, {}
        for day,body in db.execute("SELECT day,body FROM (SELECT day,body FROM census ORDER BY day DESC LIMIT 366) ORDER BY day"):
            row = json.loads(body)
            require(row["observed"] == day and row["source"] == FMCSA, "Review census receipt")
            require(COMPANIES.keys() <= row["carriers"].keys() <= CARRIERS.keys(), "Review census carriers")
            for k, carrier in row["carriers"].items():
                config = CARRIERS[k]
                require(carrier["dot"]==config[2] and all(type(carrier[x]) is int and 0<=carrier[x]<10000000
                        for x in ("units","drivers")), "Review census values")
                if k in seen:
                    # A carrier can be missing for some days, so compare with its own last record.
                    last, then = seen[k]
                    diff = classify(then,carrier,date.fromisoformat(day))
                    if diff["direction"] != "Same form" and carrier != then:
                        events.setdefault(k,[]).append(dict(symbol=k,day=day,prior=last["observed"],
                            sha256=row["sha256"],priorSha256=last["sha256"],**diff))
                seen[k] = row, carrier
            previous = row
        # The list above stops at 366 days. The first check can be older than that.
        waiting = set(seen)
        for day,body in db.execute("SELECT day,body FROM census ORDER BY day"):
            if not waiting:
                break
            carriers = json.loads(body)["carriers"]
            for k in sorted(waiting & carriers.keys()):
                require(carriers[k]["dot"]==CARRIERS[k][2] and type(carriers[k]["units"]) is int, "Review census values")
                result["first"][k] = dict(day=day,units=carriers[k]["units"])
                waiting.remove(k)
        if previous:
            result["latest"] = previous
            observed = date.fromisoformat(previous["observed"])
            published = datetime.fromisoformat(previous["published"]).date() if "published" in previous else observed
            result["stale"] = not (published <= observed <= today and (today-published).days <= 2)
        result["events"] = sorted((e for rows in events.values() for e in rows[-40:]),
                                  key=lambda e:(e["day"],e["symbol"]), reverse=True)
        return result


def update(folder, fetch=read):
    """One request at the operator's press, under the same daily limit as the watcher."""
    try:
        status = tick(folder, datetime.now(UTC), fetch)
        return dict(report(folder), update=status)
    except (sqlite3.Error, OSError):
        raise Unavailable("The truck journal is busy or cannot be written. Try again in a moment.") from None


def inbox(folder, directory):
    require(directory.is_dir(), "Missing inbox")
    latest = report(folder)["latest"]
    for path in sorted(directory.glob("????-??-??.csv")):
        if not path.is_symlink() and (not latest or path.stem > latest["observed"]):
            archive_fleet(folder,path,date.fromisoformat(path.stem))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("home",type=Path,help="Same private directory as oracle.py --home")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--public-api", action="store_true")
    mode.add_argument("--inbox",type=Path)
    mode.add_argument("--report", action="store_true")
    parser.add_argument("--watch",action="store_true",help="Stay active until interrupted")
    args = parser.parse_args()
    folder = args.home.expanduser()
    folder.mkdir(parents=True,exist_ok=True)
    while True:
        delay = 900
        status = None
        if args.public_api:
            status = tick(folder,datetime.now(UTC))
            delay = max(60,(datetime.fromisoformat(status["due"])-datetime.now(UTC)).total_seconds())
        elif args.inbox:
            inbox(folder,args.inbox)
        print(canonical(report(folder)),flush=True)
        if not args.watch or args.report:
            return int(bool(status and status["status"]!="OK"))
        time.sleep(delay)


if __name__ == "__main__":
    raise SystemExit(main())
