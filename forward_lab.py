"""Append-only, operator-entered binary forecasts. No provider or account imports."""
from datetime import datetime
from math import log, sqrt
import re
from statistics import fmean

MARKER = "oracle-forward-v1"
CPI_CASE = "CPI53-202612"


def require(ok, reason="Invalid paper forecast."):
    if not ok:
        raise ValueError(reason)


def text(value):
    return (isinstance(value, str) and value == value.strip() and 3 <= len(value) <= 180
            and value.isprintable())


def apply(cases, body, stamp):
    """Validate on insert AND receipt replay. Order comes from the server ledger."""
    require(set(body) == {"protocol", "step", "input"} and body["protocol"] == MARKER)
    p = body["input"]
    require(type(p) is dict)
    key = p.get("case")
    require(type(key) is str and re.fullmatch("[A-Z][A-Z0-9_-]{1,31}", key),
            "Use an uppercase case label of 2 to 32 characters.")
    row = cases.get(key)
    now = int(datetime.fromisoformat(stamp).timestamp())
    if body["step"] == "lock":
        require(row is None, "That case is already locked.")
        fields = {"case", "rule", "cohort", "prob", "cutoff"}
        require(set(p) in (fields, fields | {"model"}))
        if "model" in p:
            require(type(p["model"]) is str and re.fullmatch("[A-Za-z][A-Za-z0-9_.-]{1,35}",p["model"]),
                    "Use a short model version with no spaces.")
        require(text(p["rule"]) and p["cohort"] in ("practice", "holdout"),
                "Specify a resolution rule and a cohort.")
        require(type(p["prob"]) is int and 0 <= p["prob"] <= 10000, "Enter 0 to 100 percent.")
        require(type(p["cutoff"]) is int and now + 60 <= p["cutoff"] <= now + 10 * 366 * 86400,
                "Choose a cutoff at least one minute and at most ten years ahead.")
        cases[key] = {**p, "locked": now}
        return
    require(row is not None and "outcome" not in row, "Choose an unresolved locked case.")
    require(now >= row["locked"], "Check the local clock.")
    if body["step"] == "benchmark":
        require(set(p) == {"case", "bid", "ask", "fee", "slip"})
        require("benchmarked" not in row and now < row["cutoff"], "Benchmark locked or past cutoff.")
        require(all(type(p[k]) is int and 0 <= p[k] <= 10000 for k in ("bid", "ask", "fee", "slip")))
        require(0 < p["bid"] < p["ask"] < 10000 and p["ask"] + p["slip"] < 10000,
                "Enter an uncrossed quote and feasible slippage.")
        row.update(p, benchmarked=now)
    elif body["step"] == "reject":
        require(set(p)=={"case","reason"} and p["reason"] in ("bad-rule","bad-input","duplicate","wrong-version"))
        require(key != CPI_CASE, "Preserve the frozen CPI protocol.")
        require(now < row["cutoff"], "Use a documented outcome or void after cutoff.")
        row.update(outcome="rejected", evidence=p["reason"], resolved=now)
    elif body["step"] == "resolve":
        require(set(p) == {"case", "outcome", "evidence"})
        require(now >= row["cutoff"], "Wait until the recorded cutoff to resolve.")
        require(p["outcome"] in ("yes", "no", "void") and text(p["evidence"]),
                "Record an outcome and a public evidence reference.")
        row.update(p, resolved=now)
    else:
        raise ValueError("Unknown forecast operation.")


def band(hits, n):
    """Wilson 95% interval for the observed Yes fraction, assuming independent cases."""
    z = 1.959963984540054
    p = hits / n
    center = p + z*z/(2*n)
    radius = z * sqrt(p*(1-p)/n + z*z/(4*n*n))
    scale = 1 + z*z/n
    return [max(0, (center - radius)/scale), min(1, (center + radius)/scale)]


def log_loss(p, y):
    # Clip both endpoints only for this metric. Brier retains the exact forecast.
    return -log(max(1e-6, min(1 - 1e-6, p if y else 1 - p)))


def scores(rows):
    bins = [[] for _ in range(5)]
    scores, model, baseline, net = [], [], [], []
    logs, paired_logs, market_logs = [], [], []
    for r in rows:
        if r.get("outcome") not in ("yes", "no"):
            continue
        y = int(r["outcome"] == "yes")
        estimate = r["prob"] / 10000
        bins[min(r["prob"] // 2000, 4)].append((estimate, y))
        score = (estimate - y)**2
        scores.append(score)
        logs.append(log_loss(estimate, y))
        if "benchmarked" in r:
            midpoint = (r["ask"] + r["bid"]) / 20000
            model.append(score)
            paired_logs.append(logs[-1])
            market_logs.append(log_loss(midpoint, y))
            baseline.append((midpoint - y)**2)
            net.append(y * 10000 - r["ask"] - r["slip"] - r["fee"])
    calibration = []
    for i, group in enumerate(bins):
        if group:
            p, y = zip(*group)
            calibration.append(dict(bin=i, count=len(group), predicted=fmean(p),
                                    observed=fmean(y), interval=band(sum(y), len(y))))
    return dict(total=len(rows), resolved=len(scores), pending=sum("outcome" not in r for r in rows),
                rejected=sum(r.get("outcome") == "rejected" for r in rows),
                void=sum(r.get("outcome") == "void" for r in rows),
                brier=fmean(scores) if scores else None, matched=len(model),
                paired=fmean(model) if model else None, midpoint=fmean(baseline) if model else None,
                logLoss=fmean(logs) if logs else None,
                pairedLog=fmean(paired_logs) if model else None,
                midpointLog=fmean(market_logs) if model else None,
                netUnits=sum(net) if net else None, calibration=calibration)


def history(rows):
    """Cumulative series in settlement order. Stable ordering resolves timestamp ties."""
    valid = [r for r in rows if r.get("outcome") in ("yes","no")]
    sums = [0.0,0.0,0.0]
    trend, net, count = [], 0, 0
    for i,r in enumerate(sorted(valid,key=lambda x:x["resolved"]),1):
        y, p = int(r["outcome"]=="yes"), r["prob"]/10000
        sums[0] += (p-y)**2
        sums[1] += p-y
        sums[2] += log_loss(p,y)
        if "benchmarked" in r:
            net += y*10000-r["ask"]-r["fee"]-r["slip"]
            count += 1
        trend.append(dict(case=r["case"],brier=sums[0]/i,bias=sums[1]/i,log=sums[2]/i,
                          net=net if count else None,matched=count))
    return trend


def version(row):
    return row.get("model", "CPI53-12m" if row["case"]==CPI_CASE else "legacy-manual")


def cohort_scores(rows):
    versions = {}
    for row in rows:
        versions.setdefault(version(row),[]).append(row)
    return dict(**scores(rows),history=history(rows),
                versions={k:scores(group) for k,group in versions.items()})


def report(cases, now):
    rows = list(reversed(cases.values()))
    return dict(asOf=now, rows=[dict(row,model=version(row)) for row in rows],
                cohorts={group: cohort_scores([r for r in reversed(rows) if r["cohort"] == group])
                         for group in ("practice", "holdout")})
