"""Frozen public models and matched-day evaluation. No ledger, provider or order access."""
from datetime import datetime, timedelta
from functools import lru_cache
import json
from math import log
from statistics import fmean

import cpi_lab
import event_lab
from forward_lab import band, log_loss
import macro
from physical import require

PROTOCOL = "8971b9e4d03d1bd97685cab9e65eb219cb78135d58f5faa0dca70a05c9223a14"
POLICY = "86f30ccfd13473438873892a0b3692fa64111aa0be1e2a483cb5f253634c516e"
CONTEXT = "bb0898722897dc7a6731a6840498ee93f5613bebd939b9dc5d52626cdd1c5c88"
RATES = "3ec22b1713344b4561bf8ce18f07ca910b886e717d0ab8bb2bb07b61d9ff91b5"
ENERGY = "5e699aed811e8ea4b46e10e9f2b5f9f7df7331f5a202172ffb0f6905685e9fcf"
DETAILS = "f3b45eab944a1135e84e5cb57d22f4e68ae21a2433d6ed6ef5d6d4591e6cea5b"
CUTS = (40, 50, 60, 70, 80)
METHODS = ("errors", "month", "pooled", "logistic", "blend")
VERSION = "CP55.1"


def verify():
    cpi_lab.checked("docs/FORWARD55-PROTOCOL.md", PROTOCOL)


def season(day):
    return ("Winter", "Spring", "Summer", "Fall")[int(day[5:7]) % 12 // 3]


@lru_cache(maxsize=1)
def development():
    raw = event_lab.source("weather")["rows"]
    require([r[0] for r in raw] == event_lab.source("calendar")["weather"], "Calendar drift")
    rows = [r for item in raw if (r := event_lab.weather_pair(item)[0])]
    require(len(rows) == 724 and max(r["published"] for r in rows) < "2016", "Development window")
    # Recover the fixed intercept and slope from two unclipped logits of the same fit.
    def linear(x):
        p = event_lab.logistic(rows, [x])
        require(.000001 < p < .999999, "Clipped coefficient")
        return log(p / (1-p))
    intercept = linear(0)
    slope = linear(1) - intercept
    require(slope > 0, "Nonmonotone fitted curve")
    return rows, intercept, slope


def predict(day, high):
    verify()
    rows, intercept, slope = development()
    monthly = [r for r in rows if r["day"][5:7] == day[5:7]]
    residuals = [r["actual"] - r["forecast"] for r in rows]
    estimates = []
    for t in CUTS:
        hits = sum(high + error > t for error in residuals)
        def frequency(group):
            return event_lab.smooth(sum(r["actual"] > t for r in group), len(group))
        errors = event_lab.smooth(hits, len(rows))
        logistic = event_lab.sigmoid(intercept + slope * (high-t)/10)
        values = dict(pooled=frequency(rows), month=frequency(monthly), errors=errors,
                      logistic=logistic, blend=(logistic+errors)/2)
        estimates.append(dict(threshold=t, probabilities=values, raw=high > t,
                              interval=band(hits, len(rows)), gap=max(values.values())-min(values.values())))
    for name in METHODS:
        require(all(a["probabilities"][name] >= b["probabilities"][name]
                    for a,b in zip(estimates,estimates[1:])), "Crossed probabilities")
    return dict(version=VERSION, design=PROTOCOL, history=event_lab.PINS["weather"],
                parameters=dict(intercept=intercept,slope=slope,scale=10,alpha=1,beta=1,
                                blend=.5,n=len(rows),monthN=len(monthly),bias=fmean(residuals)),
                high=high, corrected=high+fmean(residuals), estimates=estimates,
                season=season(day), extreme=high<=32 or high>=90)


def aggregate(xs):
    """Conservative effective count for a loss series with positive Bartlett dependence."""
    n = len(xs)
    center = fmean(xs)
    z = [x-center for x in xs]
    energy = sum(x*x for x in z)
    covariance = sum((1-k/13)*sum(a*b for a,b in zip(z,z[k:])) for k in range(1,min(n,13)))
    return dict(mean=center, effective=None if energy==0 else n/max(1, 1+2*covariance/energy),
                ci=cpi_lab.paired(xs)[1:] if n>=26 else None)


def evaluate(rows, keys, reference):
    """Input is one chronological row per target. No cross-lead pooling or promotion."""
    n = len(rows)
    dates = [r["day"] for r in rows]
    require(dates == sorted(set(dates)), "Duplicate or disordered evaluation day")
    scores = {}
    for name in keys if n else ():
        ps = [r[name] for r in rows]
        require(all(0 <= p <= 1 for p in ps), "Invalid probability")
        loss = [(r[name]-r["y"])**2 for r in rows]
        logs = [log_loss(r[name],r["y"]) for r in rows]
        deltas = [v-(r[reference]-r["y"])**2 for v,r in zip(loss,rows)]
        gaps = [v-log_loss(r[reference], r["y"]) for v,r in zip(logs,rows)]
        bins = []
        for i in range(5):
            bucket = [r for r in rows if min(4,int(5*r[name])) == i]
            if bucket:
                count, hits = len(bucket), sum(r["y"] for r in bucket)
                bins.append(dict(index=i, n=count, observed=hits/count, interval=band(hits,count),
                                 forecast=fmean(r[name] for r in bucket)))
        drift = fmean(loss[-30:])-fmean(loss[-60:-30]) if n >= 60 else None
        group = {}
        for row, value in zip(rows, loss):
            for label in [season(row["day"]), "Extreme" if row.get("extreme") else "Typical",
                          *row.get("conditions",[])]:
                group.setdefault(label, []).append(value)
        scores[name] = dict(brier=fmean(loss), log=fmean(logs), bins=bins, delta=aggregate(deltas),
                            logDelta=aggregate(gaps), effective=aggregate(loss)["effective"],
                            ece=sum(b["n"]*abs(b["forecast"]-b["observed"]) for b in bins)/n,
                            stability=fmean(abs(a-b) for a,b in zip(ps,ps[1:])) if n>1 else None,
                            misses=sum((p>=.5)!=r["y"] for p,r in zip(ps,rows)), drift=drift,
                            degraded=drift is not None and drift>=.05,
                            groups={k:[len(v), fmean(v)] for k,v in group.items()})
    return dict(n=n, yes=sum(r["y"] for r in rows), scores=scores, reference=reference)


def prospective(cases, lead, threshold):
    rows = []
    for case in sorted(cases, key=lambda c:c["day"]):
        if case["status"] != "resolved" or case["lead"] != lead:
            continue
        item = next(e for e in case["estimates"] if e["threshold"] == threshold)
        rows.append(dict(day=case["day"], extreme=case["extreme"], y=int(case["actual"]>threshold),
                         conditions=case["conditions"], **item["probabilities"]))
    report = evaluate(rows,METHODS,"month")
    first = rows[:365]
    eligible = (lead=="afternoon" and threshold==60 and len(first)==365
                and 40 <= sum(r["y"] for r in first) <= 325
                and all(sum(season(r["day"])==s for r in first)>=45 for s in ("Winter","Spring","Summer","Fall")))
    report["classification"] = "EXPERIMENTAL" if eligible else "INSUFFICIENT DATA"
    report["primary"] = lead=="afternoon" and threshold==60
    if eligible:
        def passed(baseline):
            item = evaluate(first, METHODS, baseline)["scores"]["errors"]
            return item["delta"]["mean"] <= -.01 and max(item[k]["ci"][1] for k in ("delta","logDelta")) < 0
        report["screen"] = "Review required" if passed("month") and passed("pooled") else "REJECTED"
    return report


def inflation():
    history, panels, excluded = [], [[],[]], []
    old = macro.release()["cpi"]
    for prior, current in zip(old,old[1:]):
        day, stamp = current[:2]
        if macro.shift(prior[0],1)!=day:
            if day >= "2002":
                excluded.append(day)
            continue
        cutoff = (datetime.fromisoformat(stamp)-timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        require(prior[1] < cutoff < stamp < "2016", "Release sequence")
        x = [prior[3][6]/10, prior[4][6]/10]
        y = int(current[3][6]>2)
        if day >= "2002":
            seen = [r for r in history if r["published"] < cutoff]
            require(len(seen)>=60, "Insufficient earlier releases")
            panels[int(day >= "2008")].append(dict(day=day, y=y, cutoff=cutoff, source=prior[1],
                pooled=event_lab.smooth(sum(r["y"] for r in seen),len(seen)),
                headline=event_lab.logistic([dict(x=r["x"][:1],y=r["y"]) for r in seen],x[:1]),
                core=event_lab.logistic(seen,x)))
        history.append(dict(day=day,published=stamp,x=x,y=y))
    require(len(panels[1])==95, "CPI53 overlap changed")
    return [dict(**evaluate(p,("pooled","headline","core"),"headline"),rows=p) for p in panels], excluded


def release():
    verify()
    policy = json.loads(cpi_lab.checked("evidence/forward55-policy.json", POLICY))
    context = json.loads(cpi_lab.checked("evidence/forward55-context.json", CONTEXT))
    rates = json.loads(cpi_lab.checked("evidence/rates56.json",RATES))
    energy = json.loads(cpi_lab.checked("evidence/energy58.json",ENERGY))
    require(energy["predictor"] is False,"Energy context must stay separate")
    details = json.loads(cpi_lab.checked("evidence/details57.json",DETAILS))
    require([r[0] for r in details["editions"]]==[r[3] for r in context],"Check economic vintages")
    cpi, omitted = inflation()
    raw = event_lab.source("weather")["rows"]
    _, test, _ = event_lab.weather_replay(raw, event_lab.source("calendar"))
    review = [dict(day=r["day"], high=r["forecast"], actual=r["actual"], issue=r["issue"],
                   label=r["published"], p=r["logistic"], season=season(r["day"]),
                   error=r["actual"]-r["forecast"], fixed=bool((r["logistic"]>=.5)==r["y"]))
              for r in test if (r["forecast"]>60)!=(r["logistic"]>=.5)]
    return dict(design=PROTOCOL, version=VERSION, verdict="ABSTAIN", tradeEligible=False,
                policy=policy["rows"], policyHash=POLICY, context=context, contextHash=CONTEXT,
                energy=energy, energyHash=ENERGY, rates=rates, ratesHash=RATES, details=details, detailsHash=DETAILS,
                cpi=cpi, excluded=omitted, disagreements=review,
                calendar=[["CPI release","2027-01-13T13:30:00Z"],["FOMC expected","2027-01-27T19:00:00Z"]])
