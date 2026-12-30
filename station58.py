"""Public station timing and capacity estimates. No I/O or scheduling side effects."""
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from math import ceil
from zoneinfo import ZoneInfo

from sources55 import BULLETINS

GOOD = {"recorded", "unchanged", "partial"}
COOLDOWN = timedelta(minutes=15)


def retry_after(value, received):
    """Treat a server's delay as a minimum. Refuse to retry an unrepresentable date."""
    if not value:
        return None
    try:
        value = value.strip()
        if value.isascii() and value.isdigit():
            return received + timedelta(seconds=int(value))
        when = parsedate_to_datetime(value)
        if when.tzinfo and when > received:
            return when.astimezone(timezone.utc)
    except (ValueError, TypeError, IndexError, OverflowError):
        return datetime.max.replace(tzinfo=timezone.utc, microsecond=0)
    return None


def checked(run, name):
    return datetime.fromisoformat(run.get("checks", {}).get(name, run["stamp"]))


def eligible(run, name):
    delay = COOLDOWN if name in BULLETINS else timedelta(hours=6)
    at = checked(run, name) + delay
    until = run.get("retryAfter", {}).get(name)
    return max(at, datetime.fromisoformat(until)) if until else at


def rounded(when):
    return when.replace(microsecond=0)+timedelta(seconds=bool(when.microsecond))


def describe(at, runs, backup, size):
    """Report attempts separately from usable replies. Never synthesize absent runs."""
    feeds = {}
    for name in BULLETINS:
        attempts = [r for r in runs if name in r["results"]]
        ok = next((r for r in reversed(attempts) if r["results"][name] in GOOD), None)
        last = attempts[-1] if attempts else None
        ready = eligible(last, name) if last else at
        feeds[name] = dict(
            result=last["results"][name] if last else "unseen",
            reason=last.get("reasons", {}).get(name) if last else None,
            last=checked(last, name).isoformat() if last else None,
            success=checked(ok, name).isoformat() if ok else None,
            ready=rounded(ready).isoformat(), available=ready <= at)
    weather = [r for r in runs if any(k in BULLETINS for k in r["results"])]
    history = [datetime.fromisoformat(r["stamp"]) for r in weather]
    gaps = [(b-a).total_seconds() for a,b in zip(history,history[1:])]
    # At least a week of monitoring is required for a rough planning projection.
    span = (history[-1]-history[0]).total_seconds()/86400 if history else 0
    growth = {str(y):ceil(size*365.25*y/span) for y in (1,5,10)} if span>=7 else {}
    return dict(feeds=feeds, weatherRuns=len(history), backup=backup, annualProjection=growth,
                allReady=all(f["available"] for f in feeds.values()),
                lastGapSeconds=gaps[-1] if gaps else None,
                longGaps=sum(g>3900 for g in gaps),
                lastWeather=history[-1].isoformat() if history else None)


def next_tick(at):
    """Nominal :10/:40 wall-clock schedule in the host timezone, including DST folds."""
    minute = at.astimezone(timezone.utc).replace(second=0,microsecond=0)
    for offset in range(1, 62):
        tick = minute + timedelta(minutes=offset)
        if tick.astimezone().minute in (10,40):
            return tick.isoformat()


def local(value):
    return datetime.fromisoformat(value).astimezone(ZoneInfo("America/Chicago")).strftime("%b %d %I:%M:%S %p %Z")


def summary(data):
    station = data["station"]
    lines = ["Central Park  |  ABSTAIN  |  "+local(data["asOf"])]
    if "timer" in data:
        lines.append(f'Timer {data["timer"]}  |  Watch {"running" if data["watching"] else "off"}  |  Clock {data["sync"]}')
        if data.get("nextTick"):
            lines.append("Nominal next timer check at "+local(data["nextTick"]))
    if station["allReady"]:
        lines.append("All weather feeds eligible now.")
    else:
        for name,f in station["feeds"].items():
            if not f["available"]:
                delay = datetime.fromisoformat(f["ready"])-datetime.fromisoformat(data["asOf"])
                m,s = divmod(ceil(delay.total_seconds()),60)
                lines.append(f'{name.capitalize()} eligible at {local(f["ready"])} (wait {m}m {s:02d}s).')
    for name,f in station["feeds"].items():
        if f["reason"]:
            lines.append(f'{name.capitalize()} rejected at the last check. {f["reason"]}.')
    for w in data["intake"]["windows"]:
        label = w["day"]+" "+w["lead"]
        lines.append(label+" · "+w["state"]+" · "+local(w["start"])+" to "+local(w["end"])+" (end excluded)")
    for n in data["intake"]["nights"]:
        lines.append("Overnight "+n["state"]+" · "+local(n["due"] or n["start"]))
    projection=station["annualProjection"]
    if projection:
        lines.append("Approximate journal growth, excluding backups")
        lines.extend(f'{y}y  {value/2**20:.1f} MiB' for y,value in projection.items())
    else:
        lines.append("Growth estimate pending seven days of weather history.")
    lines.extend(data["operations"]["alerts"])
    lines.append(f'Receipts {data["count"]}  |  Forecasts {len(data["rows"])}  |  {data["free"]/2**30:.1f} GiB free on journal volume')
    lines.append("Backup file dated "+local(station["backup"]) if station["backup"] else "No station backup detected.")
    return "\n".join(lines)
