"""Deterministic public evidence. No portfolio, account, quote, model service or network I/O."""
from datetime import date, datetime, timedelta
from math import exp
import json
from statistics import fmean

import cpi_lab
from forward_lab import band, log_loss
import macro
import payroll
from physical import require

DESIGN = "ea0d5d2f77c8a06e495e035164e0488644f2870d924814b6af388c8921b4ad97"
PINS = {
    "calendar": "4df5e96afb6759de85013c7b0d66e6fbf9348e08a170103b923e71b79eb64835",
    "bls": "ab9f530c4dfd752bc10431411f702e1aa3579ce0cc3cc102031d67b54c4fd495",
    "fed": "0c4ad0b6a6c92a0b6a58d586745d8e1b332ea836268f902c16ebc79bd95cf2ce",
    "weather": "cebfcc69baff0fe8a2b52b0319438276fbefa2f59b7dbb3db87a16337bd64811",
    "outlook": "26c387ca6cfb070ce56e6274c14b2ab705926eea5d6d7de76813476afa4242aa",
}
METHODS = ("flat", "expanding", "rolling", "seasonal", "logistic", "blend")
DAY = timedelta(days=1)


def source(name):
    return json.loads(cpi_lab.checked("evidence/event54-"+name+".json", PINS[name]))


def smooth(hits, n):
    return (hits+1)/(n+2)


def sigmoid(z):
    return 1 / (1 + exp(-max(-40, min(40, z))))


def solve(a, b):
    """Small positive definite Newton system, with intercept first."""
    n = len(b)
    for i in range(n):
        require(a[i][i] > 1e-12, "Singular information matrix")
        for j in range(i+1, n):
            scale = a[j][i] / a[i][i]
            for k in range(i,n):
                a[j][k] -= scale*a[i][k]
            b[j] -= scale*b[i]
    for i in reversed(range(n)):
        b[i] = (b[i]-sum(a[i][j]*b[j] for j in range(i+1,n)))/a[i][i]
    return b


def logistic(history, inputs):
    # Collapse identical predictor vectors to binomial counts within this cutoff only.
    cells = {}
    for row in history:
        cell = cells.setdefault((1, *row["x"]), [0,0])
        cell[0] += 1
        cell[1] += row["y"]
    n = len(inputs)+1
    b = [0.0]*n
    for _ in range(20):
        g = [0.0]+[-v for v in b[1:]]
        h = [[float(i==j and i>0) for j in range(n)] for i in range(n)]
        for x,(count,hits) in cells.items():
            p = sigmoid(sum(a*c for a,c in zip(x,b)))
            err, w = hits-count*p, count*p*(1-p)
            for i in range(n):
                g[i] += err*x[i]
                for j in range(n):
                    h[i][j] += w*x[i]*x[j]
        step = solve(h,g)
        b = [v+d for v,d in zip(b,step)]
        if max(map(abs,step)) < 1e-9:
            break
    else:
        raise ValueError("Nonconvergent logistic fit")
    return min(.999999,max(.000001,sigmoid(b[0]+sum(a*v for a,v in zip(inputs,b[1:])))))


def compare(history, target, family):
    earlier = [r for r in history if r["day"] < target["day"] and r["published"] < target["cutoff"]]
    require(len(earlier) >= (60 if family=="cpi" else 180), "Insufficient history")
    same = [r for r in earlier if r["day"][5:7]==target["day"][5:7]]
    def rate(rows):
        return smooth(sum(r["y"] for r in rows),len(rows))
    seasonal = rate(same)
    model = logistic(earlier, target["x"])
    return dict(flat=.5, expanding=target.get("expanding",rate(earlier)),
                rolling=target.get("year",rate(earlier[-30:])), seasonal=seasonal,
                logistic=model, blend=(model+seasonal)/2, n=len(earlier),
                last=max(r["published"] for r in earlier))


def cpi_replay(archive, fixed):
    locked = {r["month"]:r for r in fixed}
    history, rows = [], []
    for before, now in zip(archive, archive[1:]):
        month, stamp, _, headline, _ = now
        if macro.shift(before[0],1) != month:
            continue
        cutoff = (datetime.fromisoformat(stamp)-DAY).strftime("%Y-%m-%dT%H:%M:%SZ")
        require(before[1] < cutoff < stamp < "2016","CPI timing")
        row = dict(day=month,published=stamp,cutoff=cutoff,actual=headline[6],
                   issue=before[1],x=[before[3][6]/10,before[4][6]/10],y=int(headline[6]>2))
        if month in locked:
            ref = locked[month]
            require(ref["cutoff"]==cutoff and row["actual"]==ref["value"],"CPI53 changed")
            row.update(compare(history,dict(row,year=ref["year"],expanding=ref["expanding"]),"cpi"))
            rows.append(row)
        history.append(row)
    require(len(rows)==95, "CPI population")
    return rows


def valid_time(t):
    try:
        return datetime.fromisoformat(t).strftime("%Y-%m-%dT%H:%M:%SZ") == t
    except (TypeError, ValueError):
        return False


def weather_pair(entry):
    day, cutoff, forecasts, reports = entry
    require(day < "2016" and cutoff[:10]==str(date.fromisoformat(day)-DAY), "Weather date")
    if not forecasts or not reports:
        return None, "Missing forecast" if not forecasts else "Missing observation"
    if not all(valid_time(t) and type(v) is int and -60 <= v <= 140 and type(c) is bool
               for t,v,c in forecasts+reports) or not valid_time(cutoff):
        return None, "Malformed bulletin"
    if sorted(forecasts)!=forecasts or sorted(reports)!=reports:
        return None, "Disordered bulletin"
    f, o = forecasts[-1], reports[0]
    for versions, chosen in ((forecasts,f),(reports,o)):
        if any(r[0]==chosen[0] and r[1]!=chosen[1] for r in versions):
            return None, "Conflicting issues"
    lead = datetime.fromisoformat(cutoff)-datetime.fromisoformat(f[0])
    if not timedelta(0)<lead<=timedelta(hours=4):
        return None, "Outside forecast window"
    if o[0][:10]!=str(date.fromisoformat(day)+DAY) or o[0]>="2016":
        return None, "Invalid report day"
    return dict(day=day,cutoff=cutoff,issue=f[0],forecast=f[1],x=[(f[1]-60)/10],
                published=o[0],actual=o[1],y=int(o[1]>60),reports=reports,
                corrected=any(r[2] or r[1]!=o[1] for r in reports)), None


def weather_replay(entries, calendar):
    require([r[0] for r in entries]==calendar["weather"], "Weather calendar changed")
    history, rows, excluded = [], [], []
    for entry in entries:
        row, why = weather_pair(entry)
        if why:
            excluded.append([entry[0],why])
            continue
        if row["day"]>=calendar["testFrom"]:
            row.update(compare(history,row,"nyc"))
            rows.append(row)
        history.append(row)
    require(len(rows)>=250, "Weather panel too small")
    return history, rows, excluded


def score(rows):
    n = len(rows)
    require(n>1, "Insufficient cases")
    scores = {}
    for key in METHODS:
        ps = [r[key] for r in rows]
        bins = []
        for i in range(5):
            cell = [r for r in rows if min(4,int(r[key]*5))==i]
            if cell:
                hits = sum(r["y"] for r in cell)
                bins.append(dict(i=i,n=len(cell),pred=fmean(r[key] for r in cell),
                                 obs=hits/len(cell),interval=band(hits,len(cell))))
        scores[key] = dict(brier=fmean((r[key]-r["y"])**2 for r in rows),
                           log=fmean(log_loss(r[key],r["y"]) for r in rows),
                           change=fmean(abs(a-b) for a,b in zip(ps,ps[1:])), bins=bins)
    simple = METHODS[:4]
    for key in METHODS:
        for name in ("brier","log"):
            def loss(r,k):
                return (r[k]-r["y"])**2 if name=="brier" else log_loss(r[k],r["y"])
            best = min(simple,key=lambda k:scores[k][name])
            scores[key][name+"Best"] = best
            scores[key][name+"Intervals"] = {ref:cpi_lab.paired([loss(r,key)-loss(r,ref) for r in rows])
                                            for ref in simple}
    return dict(n=n,hits=sum(r["y"] for r in rows),scores=scores)


def evaluate(rows, weather=False):
    """Screen challengers only once on the full panel. A pass permits more research."""
    total = score(rows)
    for name in ("logistic", "blend"):
        method = total["scores"][name]
        passed = True
        for metric in ("brier", "log"):
            refs = {"expanding", method[metric+"Best"]}
            if weather:
                refs.add("seasonal")
            for ref in refs:
                delta, _, upper = method[metric+"Intervals"][ref]
                if upper >= 0 or (metric == "brier" and delta > -.01):
                    passed = False
        method["screen"] = "Retest only" if passed else "Reject"
    return total


def weather_audit(rows):
    """Descriptive, post hoc check. A high in degrees is not a probability."""
    raw = [int(r["forecast"]>60) != r["y"] for r in rows]
    fitted = [int(r["logistic"]>=.5) != r["y"] for r in rows]
    return dict(raw=sum(raw), fitted=sum(fitted),
                improved=sum(x and not y for x,y in zip(raw,fitted)),
                worse=sum(y and not x for x,y in zip(raw,fitted)))


def policy_context(fed, archive):
    """Only dated indicators available before the meeting day. Yields lack publication clocks."""
    tape = payroll.release()["tape"]
    old, recent = fed[:32], fed[32:]
    require(len(recent)==8 and len(old)==32, "Fed population")
    indicators = []
    for day,*_ in old:
        t = datetime.fromisoformat(day+"T00:00:00+00:00")
        jobs = payroll.as_of(tape,t)["threeMonth"]
        inflation = [r for r in archive if r[1]<day][-1]
        indicators.append([day,inflation[0],inflation[3][6],jobs])
    for series in (old,recent):
        for last,row in zip(series,series[1:]):
            require(row[0]>last[0] and row[4]-last[4]==(25 if row[-1]=="raise" else 0),"Target mismatch")
    return indicators


def release():
    cpi_lab.checked("docs/EVENT54-DESIGN.md",DESIGN)
    calendar = source("calendar")
    old = macro.release()["cpi"]
    try:
        original = cpi_lab.release()
    except (ValueError, OSError, KeyError, IndexError, TypeError):
        # CPI's own registry entry reports the damaged source. Do not replace its inputs.
        original = None
    history, weather, excluded = weather_replay(source("weather")["rows"],calendar)
    cpi = cpi_replay(old,original["rows"]) if original else None
    fed = source("fed")["rows"]
    outlook = source("outlook")
    newer = original["practice"] if original else None
    months = [r for r in history if r["day"][5:7]==outlook["nyc"]["target"][5:7]]
    hikes = [int(r[-1]=="raise") for r in fed[-8:]]
    def odds(hits,n,alt):
        return dict(hits=hits,n=n,estimate=smooth(hits,n),interval=band(hits,n),alternative=alt)
    errors = [r["forecast"]-r["actual"] for r in weather]
    require(fed[-1][4] == outlook["fed"]["thresholdBp"], "Starting range changed")
    return dict(design=DESIGN,pins=PINS,asOf=outlook["asOf"],verdict="ABSTAIN",tradeEligible=False,
        cpi=None if not original else dict(next=newer["scheduled"],target=newer["month"],recent=source("bls")+newer["prints"],
                 odds=odds(newer["hits"],12,newer["six"]),rows=cpi,total=evaluate(cpi),
                 splits={"2008–11":score(cpi[:48]),"2012–15":score(cpi[48:])}),
        fed=dict(**outlook["fed"],decisions=fed,indicators=policy_context(fed,old),
                 odds=odds(sum(hikes),8,smooth(sum(hikes[-4:]),4))),
        nyc=dict(**outlook["nyc"],rows=weather,audit=weather_audit(weather),excluded=excluded,eligible=len(history),
                 bias=fmean(errors),mae=fmean(map(abs,errors)),total=evaluate(weather,weather=True),
                 odds=odds(sum(r["y"] for r in months),len(months),None),
                 splits={label:score([r for r in weather if int(r["day"][5:7]) in season])
                         for label,season in (("Winter",(12,1,2)),("Spring",(3,4,5)),
                                              ("Summer",(6,7,8)),("Fall",(9,10,11)))}))


if __name__=="__main__":
    from physical import canonical
    print(canonical(release()))
