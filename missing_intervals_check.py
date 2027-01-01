"""Simulated coverage of the intervals in missing_intervals.py. Needs NumPy and SciPy. Writes nothing.

Uses the real forecasts and real industry sizes, with invented outcomes, so the true value is known.
Industries share a random shock. Missing outcomes are hidden at random, or always on one side, which puts
the truth exactly on a bound and is the hardest case. "none" hides nothing, so both bounds are the truth.
A method passes only if it covers the truth at least 95% of the time in every setting.
"""
import math

import numpy as np
from scipy import stats

import missing_intervals as mi

DRAWS,BATCH=20_000,1000
SHOCKS,RATES,HIDDEN=(0,.5,1,1.5),(-.7,0,.7),.35
CASES=("none","random","lower","upper")


def setting(rng,data,shock,rate,case):
    forward=np.array([r["p"]["forward"] for r in data])
    base=data[0]["p"]["frequency"]
    names=sorted({r["sector"] for r in data})
    group=np.array([names.index(r["sector"]) for r in data])
    n,g=len(data),len(names)
    member=np.zeros((n,g))
    member[np.arange(n),group]=1
    negative,positive=forward**2-base**2,(forward-1)**2-(base-1)**2
    low,high=np.minimum(negative,positive),np.maximum(negative,positive)
    lean=np.log(forward/(1-forward))+rate
    nodes,weights=np.polynomial.hermite_e.hermegauss(60)
    chance=(1/(1+np.exp(-(lean[:,None]+shock*nodes)))*(weights/weights.sum())).sum(1)
    truth=(chance*positive+(1-chance)*negative).mean()
    effective=n*n/(member.sum(0)**2).sum()
    wide=stats.t.ppf((1+mi.LEVEL)/2,effective-1)
    gaps=np.linspace(0,12,601)
    narrow=np.array([mi.solve(lambda x:mi.normal(x+gap)-mi.normal(-x)>=mi.LEVEL) for gap in gaps])
    hit=np.zeros(2)
    for _ in range(DRAWS//BATCH):
        y=rng.random((BATCH,n))<1/(1+np.exp(-(lean+shock*rng.standard_normal((BATCH,g))[:,group])))
        value=np.where(y,positive,negative)
        hidden=rng.random((BATCH,n))<HIDDEN
        if case=="none":
            hidden[:]=False
        elif case!="random":
            hidden&=value==(low if case=="lower" else high)
        ends=[np.where(hidden,limit,value) for limit in (low,high)]
        means=[v.mean(1) for v in ends]
        errors=[np.sqrt(g/(g-1)*(((v-m[:,None])@member)**2).sum(1))/n for v,m in zip(ends,means)]
        factor=np.interp((means[1]-means[0])/np.maximum(*errors),gaps,narrow)
        for i,k in enumerate((wide,factor)):
            hit[i]+=((means[0]-k*errors[0]<=truth)&(truth<=means[1]+k*errors[1])).sum()
    return hit/DRAWS


def main():
    data=mi.rows("v12")
    one=mi.interval(data)
    assert math.isclose(stats.t.ppf((1+mi.LEVEL)/2,one["effective"]-1),
                        (one["shown"][1]-one["bounds"][1])/one["errors"][1],rel_tol=1e-6)
    worst=np.ones(2)
    rng=np.random.default_rng(107)
    for shock in SHOCKS:
        for rate in RATES:
            for case in CASES:
                found=setting(rng,data,shock,rate,case)
                worst=np.minimum(worst,found)
                print(shock,rate,case,"shown %.4f rejected %.4f"%tuple(found),flush=True)
    print("Lowest coverage: shown %.4f, Imbens-Manski %.4f"%tuple(worst))


if __name__=="__main__":
    main()
