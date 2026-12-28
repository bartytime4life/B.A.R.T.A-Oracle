"""First-release CPI research. No HTTP, personal data, prices or account operations."""
from datetime import datetime, timedelta
import json
from math import log, sqrt
from statistics import fmean

import macro
from forward_lab import band
from physical import digest, require

DESIGN = "5b39acb6c81dbed7b1ddc5eafc5a5d7fb46be6063e54a9eb52ea75afb99cfb15"
CALENDAR = "ed251a7013117c6c006d73579be0e65aa34944675c7b3f2d0c1cea4f095bd524"
RECENT = "07735cd0a61e6204b105cdfe7080bfdedd66294f37fc571123011e4eee70b8cb"
CASE = "CPI53-202612"
MODELS = ("year", "six", "expanding", "flat")


def checked(name, expected):
    raw = (macro.ROOT / name).read_bytes().replace(b"\r\n", b"\n")
    require(digest(raw) == expected, "CPI evidence changed. Stop and review.")
    return raw


def months(first, count):
    return [macro.shift(first, i) for i in range(count)]


def probabilities(history, target, cutoff):
    known = [r for r in history if r[0] < target and r[1] < cutoff]
    require([r[0] for r in known[-12:]] == months(macro.shift(target, -12), 12),
            "Missing pre-cutoff CPI release.")
    require(all(type(r[3]) is int for r in known), "Unknown CPI print.")
    hits = [int(r[3] > 2) for r in known]

    def smooth(sample):
        return (1 + sum(sample)) / (2 + len(sample))

    return dict(year=smooth(hits[-12:]), six=smooth(hits[-6:]), flat=0.5,
                count=len(known), last=known[-1][1], hits=sum(hits[-12:]),
                expanding=smooth(hits) if len(known) >= 60 else None)


def replay(archive, calendar):
    require([r[0] for r in calendar] == months("2008-01", 95), "Wrong CPI population.")
    # Ignore older columns of Table A, including revisions to prior inputs.
    prints = [(m, t, key, headline[6]) for m, t, key, headline, _ in archive]
    require(all(a[0] < b[0] and a[1] < b[1] for a, b in zip(prints, prints[1:])),
            "Ambiguous CPI order.")
    require([list(r[:3]) for r in prints if r[0] >= "2008-01"] == calendar,
            "CPI calendar mismatch.")
    results = []
    for i, (month, stamp, key, value) in enumerate(prints):
        if month < "2008-01":
            continue
        cutoff = (datetime.fromisoformat(stamp) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        estimates = probabilities(prints[:i], month, cutoff)
        require(estimates["count"] >= 60 and type(value) is int, "Incomplete CPI history.")
        results.append(dict(month=month, cutoff=cutoff, release=stamp, source=key,
                            value=value, yes=int(value > 2), **estimates))
    return results


def paired(differences):
    """Approximate normal interval for a paired mean with a 12-lag Bartlett kernel."""
    n = len(differences)
    mean = fmean(differences)
    residual = [d - mean for d in differences]
    variance = sum(x*x for x in residual)
    for lag in range(1, 13):
        cross = sum(x*y for x, y in zip(residual, residual[lag:]))
        variance += 2 * (1 - lag/13) * cross
    margin = 1.96 * sqrt(max(0, variance)) / n
    return [mean, mean - margin, mean + margin]


def summary(rows):
    results = {}
    for metric in ("brier", "log"):
        losses = {}
        for model in MODELS:
            errors = [abs(r[model] - r["yes"]) for r in rows]
            losses[model] = [e*e if metric == "brier" else -log(1 - e) for e in errors]
        results[metric] = {name: dict(loss=fmean(values),
                                      delta=paired([x-y for x, y in zip(losses["year"], values)]))
                           for name, values in losses.items()}
    bins = []
    for i in range(5):
        group = [r for r in rows if int(5*r["year"]) == i]
        if group:
            n = len(group)
            hits = sum(r["yes"] for r in group)
            bins.append(dict(bin=i, count=n, predicted=fmean(r["year"] for r in group),
                             observed=hits/n, interval=band(hits, n)))
    return dict(count=len(rows), hits=sum(r["yes"] for r in rows), bins=bins, **results)


def practice():
    checked("docs/CPI53-PROTOCOL.md", DESIGN)
    data = json.loads(checked("evidence/cpi53-releases.json", RECENT))
    rows = data["prints"]
    require(len(rows) == 12 and all(a[1] < b[1] for a, b in zip(rows, rows[1:])),
            "Invalid practice history.")
    cutoff = datetime.fromisoformat(data["scheduled"]) - timedelta(days=1)
    estimates = probabilities(rows, data["month"], cutoff.strftime("%Y-%m-%dT%H:%M:%SZ"))
    require(rows[-1][1][:10] <= data["reviewed"] < cutoff.date().isoformat(), "CPI timing.")
    entry = dict(case=CASE, cohort="practice", prob=round(10000*estimates["year"]),
                 cutoff=int(cutoff.timestamp()),
                 rule="BLS Dec 2026 US city CPI-U all items SA monthly first print > +0.2%. "
                      "CPI53 12m. Ignore revisions. Void if schedule changes or ambiguous.")
    return dict(**data, **estimates, entry=entry, receipt=RECENT)


def release():
    forward = practice()
    calendar = json.loads(checked("evidence/cpi53-calendar.json", CALENDAR))
    archive = macro.release()["cpi"]
    rows = replay(archive, calendar)
    missing = sorted(set(months("1994-01", 263)) - {r[0] for r in archive})
    return dict(practice=forward, rows=rows, missing=missing, design=DESIGN, calendar=CALENDAR,
                archive=macro.PIN, tradeEligible=False, verdict="ABSTAIN",
                groups=[summary(rows), summary(rows[:48]), summary(rows[48:])])


if __name__ == "__main__":
    from physical import canonical
    print(canonical(release()))
