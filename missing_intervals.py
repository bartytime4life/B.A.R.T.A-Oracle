"""Sampling error for the best and worst cases when outcomes are missing (issue 107).

Three studies report how far a Brier difference could move if every unknown outcome were known.
Those bounds ignore chance. This rebuilds each study's rows from its saved receipt, checks that they
give the published bounds exactly, and adds an interval beside them. Published results stay as they are.
Chance is counted by industry, because companies in one industry tend to share their outcomes.
"""
from collections import defaultdict
from functools import cache
import math

import chronology as cr
import ghost
import statement16
from physical import require

LEVEL=.95
STUDIES=("v12","v15","v16")


def _rows():
    """The 1,574 first signals as the v12 study saw them."""
    d=cr.release()
    model=d["study"]["model"]
    for r in d["records"]:
        q=dict(acc=r[2],accepted=r[3],assets=r[4],cash=r[5],sector=r[7],train=r[8],y=r[12],period=r[14])
        q["values"]=[cr.tr.ratio(r[i],r[4]) for i in (5,6)]
        if r[15] is not None:
            q["p"]=dict(forward=r[15],frequency=model["positive"]/model["n"])
        yield q


@cache
def rows(study):
    data=list(_rows())
    if study=="v12":
        published=cr.release()["study"]["missingDelta"]
    else:
        known={q["signal"]:q["outcome"]["y"] for q in ghost.release()["cases"] if q["outcome"]}
        if study=="v15":
            stats=ghost.release()["stats"]
            model,base=stats["model"],stats["model"]["positive"]/stats["model"]["n"]
        else:
            d=statement16.release()
            stats=d["stats"]
            model,base=stats["fit"],stats["positive"]/stats["training"]
            known.update({k:v["y"] for k,v in d["facts"].items()})
        for q in data:
            q["y"]=known.get(q["acc"],q["y"])
            if not q["train"] and None not in q["values"]:
                q["p"]=dict(forward=cr.tr.predict(model,q["values"]),frequency=base)
        published=stats["missingDelta"]
    data=[q for q in data if "p" in q]
    require(all(abs(a-b)<1e-12 for a,b in zip(cr.missing_bounds(data),published)),"published bounds")
    return data


def spread(row):
    """The smallest and largest loss difference this company could have."""
    p=row["p"]
    v=[(p["forward"]-y)**2-(p["frequency"]-y)**2 for y in ((0,1) if row["y"] is None else (row["y"],))]
    return min(v),max(v)


def student(x,df):
    """Chance that a t value is at most x, for x of at least zero. Simpson's rule on the density."""
    c=math.exp(math.lgamma((df+1)/2)-math.lgamma(df/2))/math.sqrt(df*math.pi)
    n=400
    h=x/n
    return .5+c*h/3*sum((1 if i in (0,n) else 4 if i%2 else 2)*(1+(i*h)**2/df)**(-(df+1)/2) for i in range(n+1))


def solve(reached):
    low,high=0.,50.
    for _ in range(60):
        middle=(low+high)/2
        low,high=(low,middle) if reached(middle) else (middle,high)
    return high


def normal(x):
    return .5*(1+math.erf(x/math.sqrt(2)))


def clustered(values,groups):
    """A mean, its error when members of a group move together, the number of groups and how many they count as."""
    n=len(values)
    mean=sum(values)/n
    sums,sizes=defaultdict(float),defaultdict(int)
    for g,v in zip(groups,values):
        sizes[g]+=1
        sums[g]+=v-mean
    g=len(sizes)
    return mean,math.sqrt(g/(g-1)*sum(s*s for s in sums.values()))/n,g,n*n/sum(k*k for k in sizes.values())


def widest(effective):
    """How many errors wide a 95% interval is when the groups count as this many."""
    return solve(lambda x:student(x,effective-1)>=(1+LEVEL)/2)


def interval(data):
    """Bounds, then the interval Oracle shows and the Imbens-Manski one it rejected.

    The shown interval covers the whole range between the bounds. It uses a t value for the effective
    number of industries, because a few industries hold most of the companies.
    """
    sectors=[r["sector"] for r in data]
    (low,below,g,effective),(high,above,_,_)=[clustered(v,sectors) for v in zip(*map(spread,data))]
    wide=widest(effective)
    gap=(high-low)/max(below,above)
    narrow=solve(lambda x:normal(x+gap)-normal(-x)>=LEVEL)
    return dict(n=len(data),unknown=sum(r["y"] is None for r in data),industries=g,effective=effective,
                bounds=[low,high],errors=[below,above],shown=[low-wide*below,high+wide*above],
                rejected=[low-narrow*below,high+narrow*above])


if __name__=="__main__":
    for name in STUDIES:
        print(name,interval(rows(name)))
