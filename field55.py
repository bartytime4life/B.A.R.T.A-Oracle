"""Compact public evidence journal. The manual forecast database is never opened."""
from contextlib import contextmanager
from datetime import date, datetime, timezone, timedelta
import json
from math import isclose
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from time import monotonic, sleep
from urllib.error import HTTPError

import forecast55 as model
import operations57 as ops
import station58 as station
from physical import Rejected, canonical, digest, require
import sources55 as sources
from sources55 import DAY, eastern, utc

ROOT = Path(__file__).resolve().parent
UNIT = "barta-oracle-forward55"
GENESIS = "0"*64
WINDOWS = {"morning":(4,12), "afternoon":(14,18)}
SCHEMA = """
CREATE TABLE receipts(seq INTEGER PRIMARY KEY, stamp TEXT NOT NULL, kind TEXT NOT NULL,
    payload TEXT NOT NULL, previous TEXT NOT NULL, hash TEXT NOT NULL UNIQUE);
CREATE TRIGGER fixed BEFORE UPDATE ON receipts BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER retained BEFORE DELETE ON receipts BEGIN SELECT RAISE(ABORT,'immutable'); END;
PRAGMA user_version=1;
"""


def now():
    return datetime.now(timezone.utc)


def stamp(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00","Z")


def private(path):
    require(not path.is_symlink() and path.stat().st_uid==os.geteuid()
            and not path.stat().st_mode & 0o077, "Use a private, owner-only research directory.")


def directory(home):
    root = Path(home).expanduser().absolute()
    require(sys.platform=="linux" and not root.is_symlink() and ROOT not in (root,*root.parents),
            "Use a private Linux ledger outside this checkout.")
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    private(root)
    folder = root/"forward55"
    folder.mkdir(mode=0o700,exist_ok=True)
    private(folder)
    return folder


@contextmanager
def guard(folder):
    import fcntl
    fd = os.open(folder,os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd,fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Collection already running.") from None
        yield
    finally:
        os.close(fd)


def fingerprint(seq, at, kind, body, previous):
    return digest(canonical([seq,at,kind,body,previous]).encode())


def replay(db):
    require(db.execute("PRAGMA user_version").fetchone()==(1,), "Unsupported research schema.")
    require(db.execute("PRAGMA quick_check").fetchone()==("ok",), "Database check failed.")
    events = []
    previous, last = GENESIS, ""
    for seq,at,kind,payload,parent,h in db.execute("SELECT * FROM receipts ORDER BY seq"):
        require(seq==len(events)+1 and last<=at and previous==parent
                and fingerprint(seq,at,kind,payload,parent)==h, "Receipt mismatch. Stop and restore.")
        events.append(dict(kind=kind,stamp=at,body=json.loads(payload),hash=h))
        last,previous = at,h
    return events


@contextmanager
def database(path, create=False):
    if create and not path.exists():
        os.close(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600))
    private(path)
    require(path.is_file() and path.stat().st_nlink==1,"Unexpected data file.")
    db = sqlite3.connect(path.as_uri()+("?mode=rw" if create else "?mode=ro"),uri=True,timeout=4)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        if create and path.stat().st_size==0:
            db.executescript(SCHEMA)
        yield db
    finally:
        db.close()


def append(db, events, at, kind, value):
    s = stamp(at)
    require(not events or events[-1]["stamp"] <= s, "Clock moved backwards. Collection stopped.")
    parent = events[-1]["hash"] if events else GENESIS
    body = canonical(value)
    row = (len(events)+1,s,kind,body,parent)
    h = fingerprint(*row)
    db.execute("INSERT INTO receipts VALUES(?,?,?,?,?,?)", (*row,h))
    events.append(dict(kind=kind,stamp=s,body=value,hash=h))


def local_time(day,hour):
    return datetime.fromisoformat(str(day)).replace(hour=hour,tzinfo=eastern())


def window(t):
    hour = t.astimezone(eastern()).hour
    return next((k for k,(start,end) in WINDOWS.items() if start<=hour<end),None)


def attempt(item, registered):
    """The only clock comes from this process. No user-supplied date or probability."""
    day = date.fromisoformat(item["day"])
    lead = window(registered)
    received, issued, printed = [datetime.fromisoformat(item[k]) for k in ("received","issued","printed")]
    if not lead or day < date(2026,12,29):
        return None
    start, end = (local_time(day-DAY,h).astimezone(timezone.utc) for h in WINDOWS[lead])
    if not (start<=printed<=issued<=received<=registered<end):
        return None
    return dict(case=f"CP55-{day}-{lead}", day=str(day), lead=lead, cutoff=utc(end),
                rule="First complete next-day CLINYC maximum strictly above each threshold in °F",
                cohort="prospective", registered=stamp(registered), input=item["fingerprint"],
                sourceHash=item["hash"], issue=item["issued"], received=item["received"],
                quality="dated", missing=["Independent future outcome","Verified market match"],
                abstain="Insufficient independent seasons. Paper only.", status="pending",
                **model.predict(str(day),item["value"]))


def refusal(exc):
    """Fixed words only. A parser's own message could quote the reply."""
    if isinstance(exc,Rejected):
        return str(exc)
    if isinstance(exc,(KeyError,TypeError,IndexError,json.JSONDecodeError,UnicodeDecodeError)):
        return "The reply is unreadable or a field is missing"
    return "The reply did not pass its checks"


def materialize(events):
    cases, observations, runs = {}, [], []
    for entry in events:
        kind, item = entry["kind"], entry["body"]
        if kind=="lock":
            require(item["case"] not in cases and item["registered"]==entry["stamp"]
                    and item["cohort"]=="prospective" and item["design"]==model.PROTOCOL,
                    "Invalid or duplicate lock.")
            cases[item["case"]] = dict(item,receipt=entry["hash"])
        elif kind=="outcome":
            row = cases[item["case"]]
            require(row["status"]=="pending" or (row["status"]=="resolved" and item["status"]=="disputed"),
                    "Invalid transition.")
            row.update(item,outcomeReceipt=entry["hash"],resolved=entry["stamp"])
        elif kind=="evidence":
            observations.append(item)
        elif kind=="run":
            runs.append(dict(item,stamp=entry["stamp"]))
        else:
            raise ValueError("Unknown evidence event.")
    return cases, observations, runs


def checked(run, name):
    # Pre-56 runs contain only the batch finish time. Keep their original semantics.
    return run.get("checks", {}).get(name, run["stamp"])


def coverage(runs, day, until):
    """Measure elapsed seconds on the UTC timeline, including DST changes."""
    midnight = local_time(day+DAY, 0).astimezone(timezone.utc)
    checks = [datetime.fromisoformat(checked(r,"climate")) for r in runs
              if r["results"].get("climate") in ("recorded","unchanged","partial")]
    checkpoints = [t for t in checks if t.tzinfo is not None and t <= until]
    before = [t for t in checkpoints if t < midnight]
    if until < midnight:
        return dict(state="scheduled", start=stamp(midnight), last=None, due=None, longest=None)
    if not before:
        return dict(state="missing prior check", start=stamp(midnight), last=None, due=None, longest=None)
    ticks = [before[-1]] + [t for t in checkpoints if t >= midnight]
    longest = max((b-a).total_seconds() for a,b in zip(ticks,ticks[1:]+[until]))
    return dict(state="gap" if longest > 3900 else "continuous", start=stamp(midnight),
                last=stamp(ticks[-1]), due=stamp(ticks[-1]+timedelta(minutes=65)), longest=longest)


def overnight(runs, day, received):
    return coverage(runs,day,datetime.fromisoformat(received))["state"]=="continuous"


def intake(at, cases, runs):
    """Display both of today's leads, including periods where no collection ran."""
    local = at.astimezone(eastern()).date()
    windows = []
    for lead,(a,b) in WINDOWS.items():
        start, end = local_time(local,a), local_time(local,b)
        target = str(local+DAY)
        key = f"CP55-{target}-{lead}"
        state = ("locked" if key in cases else "upcoming" if at < start else
                 "open" if at < end else "missed")
        windows.append(dict(lead=lead, day=target, start=stamp(start), end=stamp(end), state=state))
    days = sorted({r["day"] for r in cases.values() if r["status"] in ("pending","awaiting evidence")})
    return dict(windows=windows, nights=[dict(day=d, **coverage(runs,date.fromisoformat(d),at)) for d in days])


def settlement(row, observations, runs, at):
    day = date.fromisoformat(row["day"])
    if at < local_time(day+DAY,0):
        return None
    labels = [e for e in observations if e["source"]=="climate" and e["day"]==row["day"]]
    base = dict(case=row["case"])
    if labels:
        first = labels[0]
        received, issued = (datetime.fromisoformat(first[k]) for k in ("received","issued"))
        reasons = []
        if any(r["corrected"] for r in labels):
            reasons.append("Corrected climate report")
        if any(r["value"]!=first["value"] for r in labels):
            reasons.append("Conflicting maxima")
        if (received.astimezone(eastern()).date()!=day+DAY or
                not timedelta(0)<=received-issued<=timedelta(minutes=65)):
            reasons.append("Report outside receipt deadline")
        night = coverage(runs,day,received)
        if night["state"]!="continuous":
            reasons.append("Overnight "+night["state"])
        if reasons:
            return dict(**base,status="disputed",evidence=[r["fingerprint"] for r in labels],
                        reason=" · ".join(reasons))
        if row["status"]=="resolved":
            return None
        actual = first["value"]
        conditions = []
        hour = first.get("hourLST")
        if hour is not None and (hour<6 or hour>=20):
            conditions.append("Overnight maximum")
        if sum(e["source"]=="forecast" and e["day"]==row["day"] for e in observations)>1:
            conditions.append("Reissued")
        losses = {}
        for estimate in row["estimates"]:
            t = estimate["threshold"]
            losses[str(t)] = {k:[(p-int(actual>t))**2,model.log_loss(p,int(actual>t))]
                              for k,p in estimate["probabilities"].items()}
        return dict(**base,status="resolved",actual=actual,evidence=[first["fingerprint"]],
                    issued=first["issued"],observed=first["received"],conditions=conditions,losses=losses)
    if at>=local_time(day+DAY*4,0):
        return dict(**base,status="void",reason="No complete report after three days",evidence=[])
    return None


def collect(home, fetch=sources.read, clock=now, *, weather_only=False):
    folder = directory(home)
    with guard(folder):
        model.verify()
        sync = ops.sync_state() if clock is now else "unknown"
        require(sync!="unsynchronized","Synchronize the computer clock before collecting.")
        require(shutil.disk_usage(folder).free>=128*1024**2,"Insufficient free space.")
        with database(folder/"public.sqlite3",True) as db:
            events = replay(db)
            cases, obs, runs = materialize(events)
            started = clock()
            require(not events or stamp(started)>=events[-1]["stamp"],"Check the local clock.")
            seen = {e["fingerprint"] for e in obs}
            last = {e["source"]:e for e in obs}
            all_results = {}
            endpoints = sources.endpoints(started)
            # Persist the station run before starting any economic work. A timeout,
            # interruption or slow release page must not erase the weather journal.
            groups = [sources.BULLETINS]
            if not weather_only:
                groups.append({n:u for n,u in endpoints.items() if n not in sources.BULLETINS})
            for group in groups:
                results, checks, retry_after, reasons, byte_count = {}, {}, {}, {}, 0
                elapsed = monotonic()
                batch_start = clock() if clock is now else started
                queue = list(group.items())
                while queue:
                    name,url = queue.pop(0)
                    previous = next((r for r in reversed(runs) if name in r["results"]),None)
                    if previous and started < station.eligible(previous,name):
                        continue
                    try:
                        data = fetch(url)
                        received = clock()
                        checks[name] = stamp(received)
                        byte_count += len(data)
                        item = sources.observation(name,url,data,stamp(received))
                        if name=="calendar":
                            prefix = sources.FED+"/newsevents/pressreleases/monetary"+item["value"]+"a"
                            queue.extend([("statement",prefix+".htm"),("implementation",prefix+"1.htm")])
                        if name in ("statement","implementation"):
                            require(item["day"].replace("-","")==url.split("monetary")[-1][:8],"Wrong meeting")
                    except sources.Partial:
                        results[name] = "partial"
                        continue
                    except HTTPError as exc:
                        failed = clock()
                        checks[name] = stamp(failed)
                        delay = station.retry_after((exc.headers or {}).get("Retry-After"),failed)
                        if delay:
                            retry_after[name] = stamp(delay)
                        results[name] = "rate limited" if exc.code==429 else "denied" if exc.code==403 else "unavailable"
                        continue
                    except (ValueError, KeyError, TypeError, IndexError, OverflowError, ZeroDivisionError) as exc:
                        results[name] = "rejected"
                        reasons[name] = refusal(exc)
                        continue
                    except Exception:
                        results[name] = "unavailable"
                        continue
                    if item["fingerprint"] in seen:
                        results[name] = "unchanged"
                        continue
                    old = last.get(name)
                    item["revision"] = "corrected" if item.get("corrected") else (
                        "new edition" if old and old["day"]==item["day"] else "first seen")
                    if old and old.get("issued") and item.get("issued") and item["issued"] < old["issued"]:
                        item["revision"] = "delayed"
                    append(db,events,received,"evidence",item)
                    seen.add(item["fingerprint"])
                    obs.append(item)
                    results[name] = "recorded"
                    if name=="forecast" and item["revision"]!="delayed":
                        model.development()
                        at = clock()
                        record = attempt(item,at)
                        if record and record["case"] not in cases:
                            # Recheck after computing. Never backdate across a window boundary.
                            finish = clock()
                            if at <= finish < datetime.fromisoformat(record["cutoff"]):
                                record["registered"] = stamp(finish)
                                append(db,events,finish,"lock",record)
                                cases[record["case"]] = record
                if not results:
                    continue
                ended = clock()
                times = [stamp(started), *checks.values(), stamp(ended)]
                require(times==sorted(times), "Clock moved backwards during collection.")
                if clock is now:
                    ops.check_elapsed(batch_start,ended,monotonic()-elapsed)
                if group is sources.BULLETINS:
                    for row in cases.values():
                        if row["status"] in ("pending","resolved"):
                            update = settlement(row,obs,runs,ended)
                            if update:
                                append(db,events,ended,"outcome",update)
                run = dict(results=results, checks=checks, retryAfter=retry_after, bytes=byte_count, sync=sync,
                           elapsedMs=round((monotonic()-elapsed)*1000))
                if reasons:
                    run["reasons"] = reasons
                append(db,events,ended,"run",run)
                db.commit()
                runs.append(dict(run,stamp=stamp(ended)))
                all_results.update(results)
            return all_results


def report(home, at=None):
    at = at or now()
    model.verify()
    folder = directory(home)
    events = []
    path = folder/"public.sqlite3"
    if path.exists():
        with database(path) as db:
            events = replay(db)
    require(not events or stamp(at)>=events[-1]["stamp"],"Clock reversal.")
    cases, obs, runs = materialize(events)
    latest = {}
    for run in runs:
        for name,status in run["results"].items():
            latest[name] = [checked(run,name),status]
    for row in cases.values():
        if row["status"]=="pending" and at>=local_time(date.fromisoformat(row["day"])+DAY,0):
            row["status"] = "awaiting evidence"
    records = list(cases.values())
    gaps = []
    for run in runs:
        status = run["results"].get("forecast")
        moment = datetime.fromisoformat(checked(run,"forecast"))
        lead = window(moment)
        if not status or not lead:
            continue
        day = str(moment.astimezone(eastern()).date()+DAY)
        if f"CP55-{day}-{lead}" in cases:
            continue
        gaps.append(dict(day=day,lead=lead,attempt=checked(run,"forecast"),reason=status,
                         status="rejected" if status=="rejected" else "insufficient evidence"))

    comparisons = {lead:{str(t):model.prospective(records,lead,t) for t in model.CUTS} for lead in WINDOWS}
    current = intake(at,cases,runs)
    history = ops.missed(at,cases,runs,gaps,WINDOWS)
    health = ops.health(at,current,latest,records,history,comparisons["afternoon"]["60"])
    copies = [p.stat().st_mtime for p in folder.glob("receipt-*.sqlite3")
              if not p.is_symlink() and p.is_file()]
    backup_at = stamp(datetime.fromtimestamp(max(copies), timezone.utc)) if copies else None
    size = path.stat().st_size if path.exists() else 0
    info = station.describe(at,runs,backup_at,size)
    free = shutil.disk_usage(folder).free
    if free < 128*1024**2:
        health["alerts"].append("Storage below 128 MiB. Collection is paused.")
    elif free < 1024**3:
        health["alerts"].append("Less than 1 GiB available on the journal volume.")
    return dict(asOf=stamp(at),operations=health,station=info,watching=watching(folder),count=len(events),head=events[-1]["hash"] if events else GENESIS,
                intake=current,observations=obs,rows=records,gaps=gaps,latest=latest,runs=runs[-48:],comparisons=comparisons,
                bytes=size,free=free,
                verdict="ABSTAIN",tradeEligible=False)


def audit(home):
    """Repeat each decision against its own evidence prefix, never against future records."""
    def same(a,b):
        if type(a) is float:
            return type(b) is float and isclose(a,b,rel_tol=1e-12,abs_tol=1e-12)
        if isinstance(a,dict):
            return isinstance(b,dict) and a.keys()==b.keys() and all(same(v,b[k]) for k,v in a.items())
        if isinstance(a,list):
            return isinstance(b,list) and len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
        return type(a) is type(b) and a==b

    folder = directory(home)
    with guard(folder), database(folder/"public.sqlite3") as db:
        events = replay(db)
    cases, evidence, runs, outcomes = {}, [], [], 0
    for event in events:
        body, kind = event["body"], event["kind"]
        at = datetime.fromisoformat(event["stamp"])
        if kind=="evidence":
            require(body["received"]==event["stamp"],"Evidence timestamp mismatch.")
            evidence.append(body)
        elif kind=="run":
            runs.append(dict(body,stamp=event["stamp"]))
        elif kind=="lock":
            require(evidence and evidence[-1]["source"]=="forecast" and
                    evidence[-1]["revision"]!="delayed","Forecast input missing.")
            expected = attempt(evidence[-1],at)
            require(expected and same(expected,body) and body["case"] not in cases,
                    "Forecast replay mismatch.")
            cases[body["case"]] = body.copy()
        elif kind=="outcome":
            case = cases.get(body["case"])
            require(case and case["status"] in ("pending","resolved") and
                    same(settlement(case,evidence,runs,at),body),"Outcome replay mismatch.")
            case.update(body)
            outcomes += 1
        else:
            raise ValueError("Unknown receipt.")
    return dict(locks=len(cases), outcomes=outcomes, entries=len(events),
                head=events[-1]["hash"] if events else GENESIS)


def backup(home):
    folder = directory(home)
    with guard(folder), database(folder/"public.sqlite3") as src:
        history = replay(src)
        dest = folder/("receipt-"+stamp(now()).replace(":","")+".sqlite3")
        # Publish a name only after a complete, independently reopened snapshot.
        temp = folder/(".copy-"+str(os.getpid())+"-"+os.urandom(6).hex())
        try:
            with database(temp,True) as out:
                src.backup(out)
            with database(temp) as check:
                require(replay(check)==history,"Backup verification failed.")
            os.link(temp,dest)
        finally:
            temp.unlink(missing_ok=True)
        return dest.name, digest(dest.read_bytes())


def verify_copy(home, name=None):
    folder = directory(home)
    with guard(folder):
        if name is None:
            paths = [p for p in folder.glob("receipt-*.sqlite3") if p.is_file() and not p.is_symlink()]
            require(paths, "No local station backup.")
            copy = max(paths,key=lambda p:p.stat().st_mtime_ns)
        else:
            copy = folder/name
        with database(copy) as db:
            prior = replay(db)
        with database(folder/"public.sqlite3") as db:
            current = replay(db)
        require(prior and current[:len(prior)]==prior,"Backup is not a prefix of this journal.")
        return len(prior), len(current)-len(prior)


def restore(source, home, expected):
    source = Path(source).absolute()
    private(source)
    require(source.is_file() and digest(source.read_bytes())==expected,"Check backup fingerprint.")
    folder = directory(home)
    dest = folder/"public.sqlite3"
    with guard(folder), database(source) as src:
        records = replay(src)
        require(not dest.exists(),"Restore only into an unused location.")
        temp = folder/("restore-"+str(os.getpid())+".sqlite3")
        require(not temp.exists(),"Recovery already in progress.")
        try:
            with database(temp,True) as out:
                src.backup(out)
                require(replay(out)==records,"Restore mismatch.")
            os.link(temp,dest)
        finally:
            temp.unlink(missing_ok=True)


def watching(folder):
    worker = folder/"watch"
    if not worker.exists():
        return False
    private(worker)
    try:
        with guard(worker):
            return False
    except ValueError:
        return True


def scheduler(home, action="status", approved=False, alerts=False):
    # Serialize registration with the foreground watcher. Neither may win a race
    # after the other checks for an existing worker.
    if action=="enable":
        require(approved is True,"Confirm recurring public collection separately.")
        worker = directory(home)/"watch"
        worker.mkdir(mode=0o700,exist_ok=True)
        private(worker)
        with guard(worker):
            return _timer(home,action,approved,alerts)
    return _timer(home,action,approved,alerts)


def program():
    """Where the timer runs from, and the installed app's version folders if it has them.

    A checkout stays where it is. The installed app replaces its own folders, so there the timer gets a copy.
    """
    from desktop_app import installed
    versions = installed()
    return (versions.weather_program(int(ROOT.name)), versions) if versions else (ROOT, None)


def _timer(home, action, approved, alerts):
    """Transient user timer. No install, no login persistence and no silent activation."""
    require(sys.platform=="linux", "Scheduling requires Linux.")
    def command(*args):
        return subprocess.run(list(args), capture_output=True,timeout=10,check=False)
    try:
        if action=="enable":
            require(approved is True, "Confirm recurring public collection separately.")
            place, versions = program()
            require("%" not in str(home)+str(place) and "$" not in str(home)+str(place), "Unsupported unit path.")
            result = command("/usr/bin/systemd-run", "--user", "--quiet", "--collect", "--unit="+UNIT,
                "--on-calendar=*-*-* *:10,40:00", "--timer-property=AccuracySec=30s",
                "--property=UMask=0077", "--property=NoNewPrivileges=yes",
                "--property=StandardOutput=null","--property=StandardError=null",
                "--property=TimeoutStartSec=180", sys.executable,"-E","-s","-B",str(place/"field55.py"),
                "collect","--weather-only","--home",str(Path(home).resolve()),
                *(["--notify"] if alerts else []))
            require(result.returncode==0,"Could not create user timer. Check its status.")
            if versions:
                versions.tidy_weather(place)
        elif action=="restart":
            require(approved is True, "Confirm the timer restart.")
            result = command("/usr/bin/systemctl","--user","try-restart",UNIT+".timer")
            require(result.returncode==0,"Could not restart user timer.")
        elif action=="disable":
            result = command("/usr/bin/systemctl","--user","stop",UNIT+".timer")
            require(result.returncode==0,"Could not stop timer. Check its status.")
        else:
            require(action=="status","Unknown schedule action.")
        result = command("/usr/bin/systemctl","--user","is-active",UNIT+".timer")
        state = result.stdout.strip()
        if result.returncode==0 and state==b"active":
            return "active"
        if state in (b"inactive",b"unknown") and result.returncode in (3,4):
            return "off"
    except (OSError,subprocess.SubprocessError):
        pass
    return "unavailable"


def watch(home, approved=False, wait=sleep):
    """Explicit foreground fallback for desktops without a user service manager."""
    require(approved is True, "Confirm recurring public collection separately.")
    folder = directory(home)
    worker = folder/"watch"
    worker.mkdir(mode=0o700,exist_ok=True)
    private(worker)
    with guard(worker):
        require(scheduler(home)!="active", "A user timer is already active.")
        while True:
            start = monotonic()
            try:
                collect(home,weather_only=True)
            except ValueError as exc:
                if str(exc)!="Collection already running.":
                    raise
            wait(max(1,1800-(monotonic()-start)))


def snapshot(home):
    data = report(home)
    state = scheduler(home)
    return dict(data,timer=state,sync=ops.sync_state(),
                nextTick=station.next_tick(now()) if state=="active" else None)


def api(home, payload):
    require(type(payload) is dict and type(payload.get("mode")) is str, "Specify a research control.")
    mode = payload["mode"]
    if mode=="report" and set(payload)=={"mode"}:
        return snapshot(home)
    if mode=="weather" and payload=={"mode":"weather","confirm":"weather-once"}:
        return {"checked":len(collect(home,weather_only=True))}
    if mode=="collect" and payload=={"mode":"collect","confirm":"public-once"}:
        results = collect(home)
        return {"checked":len(results)}
    if mode=="checkpoint" and payload=={"mode":"checkpoint","confirm":"checkpoint-public-journal"}:
        repeated = audit(home)
        name, checksum = backup(home)
        require(repeated["head"]==audit(home)["head"],"Journal changed during backup. Verify again.")
        count,gap = verify_copy(home,name)
        require(gap==0 and count==repeated["entries"],"Check new receipts after backup.")
        return {"entries":count,"digest":checksum}
    if mode=="alerts" and payload=={"mode":"alerts","confirm":"alerts-public-timer"}:
        return {"timer":scheduler(home,"enable",approved=True,alerts=True)}
    if mode in ("enable","disable","restart") and payload=={"mode":mode,"confirm":mode+"-public-timer"}:
        return {"timer":scheduler(home,mode,approved=True)}
    raise ValueError("Unknown or unconfirmed research control.")


def main():
    import argparse
    from storage import ledger_home
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("collect","status","next","enable","disable","restart","watch","backup","backup-check","verify-backup","restore","verify"))
    parser.add_argument("--home",type=Path)
    parser.add_argument("--json",action="store_true",help="Structured output for next or collect")
    parser.add_argument("--confirm-recurring",action="store_true")
    parser.add_argument("--notify",action="store_true",help="Generic local notification if intervention is needed")
    parser.add_argument("--weather-only",action="store_true",help="Limit a one-time collection to NWS")
    parser.add_argument("--source",type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--expect-head")
    args = parser.parse_args()
    home = ledger_home(args.home)
    if args.action=="collect":
        try:
            results = collect(home,weather_only=args.weather_only)
            if args.notify and results and report(home)["operations"]["alerts"]:
                ops.notify()
        except Exception:
            if args.notify:
                ops.notify()
            raise
        if results or args.json:
            print(canonical(results))
        else:
            print("Cooldown. No requests sent.")
            print(station.summary(report(home)))
    elif args.action=="next":
        data = snapshot(home)
        if args.json:
            print(canonical({k:data[k] for k in ("asOf","intake","timer","sync","nextTick","station","verdict")}))
        else:
            print(station.summary(data))
    elif args.action=="watch":
        try:
            watch(home,args.confirm_recurring)
        except KeyboardInterrupt:
            print("Foreground collection stopped.")
    elif args.action in ("enable","disable","restart"):
        result = scheduler(home,args.action,args.confirm_recurring,alerts=args.notify)
        print(result)
        require(result==("off" if args.action=="disable" else "active"),"Timer state unconfirmed.")
    elif args.action in ("backup-check","verify-backup"):
        audit(home)
        name = backup(home)[0] if args.action=="backup-check" else None
        count, gap = verify_copy(home,name)
        print(f"Verified {count} backed-up receipts. Newer journal entries outside this copy: {gap}.")
    elif args.action=="backup":
        name,h = backup(home)
        print(name,h)
    elif args.action=="restore":
        require(args.source and args.home and args.sha256,"Supply source, SHA-256 and a new home.")
        restore(args.source,home,args.sha256)
        print("Restored and verified in a new directory.")
    else:
        data = report(home)
        if args.expect_head:
            require(data["head"]==args.expect_head,"Unexpected receipt tip.")
        if args.action=="verify":
            repeated = audit(home)
            require(repeated["head"]==data["head"],"Journal changed. Retry verification.")
            print(canonical(dict(repeated,verdict="ABSTAIN")))
            return
        print(canonical(dict(timer=scheduler(home),watching=data["watching"],intake=data["intake"],
                             sync=ops.sync_state(),operations=data["operations"],
                             entries=data["count"],head=data["head"],
                             cases=len(data["rows"]),verdict="ABSTAIN")))


if __name__=="__main__":
    os.umask(0o077)
    try:
        main()
    except Exception:
        raise SystemExit("Research operation stopped. Check private storage, clock, timer and receipt integrity.") from None
