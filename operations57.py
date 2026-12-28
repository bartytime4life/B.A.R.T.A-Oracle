"""Derived operational checks. Never writes forecasts, calls a provider or changes a model."""
from datetime import date, datetime, timedelta
import subprocess

from forecast55 import season
from physical import require
from sources55 import eastern, DAY

SEASONS = ("Winter", "Spring", "Summer", "Fall")
START = date(2026, 12, 29)
STEPS = 365


def qualification(rows):
    """Count eligible days in disjoint chronological blocks. No validation decision."""
    primary = sorted((row for row in rows if row["lead"]=="afternoon" and row["status"]=="resolved"),
                     key=lambda r:r["day"])
    dates = [date.fromisoformat(r["day"]) for r in primary]
    require(len(dates)==len(set(dates)) and all(d>=START for d in dates), "Check primary dates.")
    blocks = []
    for i in (0, STEPS):
        group = primary[i:i+STEPS]
        yes = sum(r["actual"]>60 for r in group)
        counts = {label:sum(season(r["day"])==label for r in group) for label in SEASONS}
        n = len(group)
        blocks.append(dict(n=n, yes=yes, no=n-yes, seasons=counts,
                           countReady=n==STEPS and min(yes,n-yes)>=40 and min(counts.values())>=45,
                           first=group[0]["day"] if n else None, last=group[-1]["day"] if n else None))
    return dict(blocks=blocks, extra=max(0,len(primary)-2*STEPS),
                excluded=sum(r["lead"]=="afternoon" and r["status"] in ("void","disputed") for r in rows),
                verdict="ABSTAIN")


def missed(at, cases, runs, gaps, windows):
    """Count closed windows since initial monitoring. No fabricated attempts."""
    if not runs:
        return []
    zone = eastern()
    first = datetime.fromisoformat(runs[0]["stamp"]).astimezone(zone)
    last = at.astimezone(zone)
    attempts = {(g["day"],g["lead"]) for g in gaps}
    current = max(first.date(), START-DAY)
    missing = []
    while current<=last.date():
        day = str(current+DAY)
        for lead,(_,end) in windows.items():
            cutoff = datetime.combine(current,datetime.min.time(),zone).replace(hour=end)
            if first<cutoff<=last and f"CP55-{day}-{lead}" not in cases:
                missing.append(dict(day=day,lead=lead,attempted=(day,lead) in attempts))
        current += DAY
    return missing


def sync_state():
    try:
        result = subprocess.run(["/usr/bin/timedatectl","show","--property=NTPSynchronized","--value"],
                                capture_output=True,check=True,timeout=2)
    except (OSError,subprocess.SubprocessError):
        return "unknown"
    return {b"yes":"synchronized", b"no":"unsynchronized"}.get(result.stdout.strip(),"unknown")


def check_elapsed(start, end, seconds):
    require(0 <= (end-start).total_seconds() and abs((end-start).total_seconds()-seconds)<=5,
            "Clock jump or sleep during intake. Check time and retry.")


def health(at, intake, latest, rows, gaps, primary):
    alerts = []
    for window in intake["windows"]:
        if window["state"]=="open":
            left = (datetime.fromisoformat(window["end"])-at).total_seconds()
            if left <= 3600:
                alerts.append("An intake window closes within one hour. Check weather now.")
    for item in intake["nights"]:
        if item["state"] in ("gap","missing prior check"):
            alerts.append("Overnight coverage is incomplete. This day cannot be repaired by backfilling.")
        elif item["state"]=="scheduled":
            if timedelta(0)<datetime.fromisoformat(item["start"])-at<=timedelta(minutes=45):
                alerts.append("Overnight coverage starts soon. Check the climate feed before midnight Eastern.")
        elif item["state"]=="continuous" and datetime.fromisoformat(item["due"])-at<=timedelta(minutes=15):
            alerts.append("Climate coverage is due within 15 minutes. Check weather now.")
    for key in ("forecast","climate"):
        if key in latest and latest[key][1] not in ("partial","recorded","unchanged"):
            alerts.append(f"The {key} feed needs attention. Check its result in Health.")
    scores = primary["scores"].get("errors",{})
    if scores.get("degraded"):
        alerts.append("Recent primary Brier loss worsened by at least 0.05. Review both 30-day blocks.")
    return dict(qualification=qualification(rows),missedCount=len(gaps),missed=gaps[-60:],
                alerts=list(dict.fromkeys(alerts)), primaryDrift=scores.get("drift"))


def notify():
    """Opt-in, generic local message. No observation, case, path or account details."""
    try:
        subprocess.run(["/usr/bin/notify-send","--app-name=Oracle","Weather collection",
                        "Review the local Forecast center health panel."],
                       check=True,timeout=3,capture_output=True)
    except (OSError,subprocess.SubprocessError):
        return False
    return True
