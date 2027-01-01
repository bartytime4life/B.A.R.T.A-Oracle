"""A second look at three published studies for leaks and overclaims (issue 111). Changes no result.

Each function reproduces one finding in docs/STUDY-REVIEW.md from the saved receipts alone.
"""
from collections import Counter

import accounting as ac
import missing_intervals as mi
import population as pop
import trajectory as tr
from physical import require

FIELDS=("cik","name","acc","accepted","source","train","status","cash","assets","cfo","y","gaps")


def loss(row,key):
    return (row["p"][key]-row["y"])**2


def contrast(rows,a,b):
    """Mean loss difference with a 95% interval that counts a few large industries as few."""
    mean,error,groups,effective=mi.clustered([loss(r,a)-loss(r,b) for r in rows],[r["sector"] for r in rows])
    k=mi.widest(effective)
    return dict(delta=mean,interval=[mean-k*error,mean+k*error],industries=groups,effective=effective)


def trajectories():
    d=tr.release()
    found=contrast(d["examples"],"velocity","levels")
    require(abs(found["delta"]-d["stats"]["primary"]["delta"])<1e-12,"published difference")
    return dict(found,published=d["stats"]["primary"]["interval"])


def evaluation():
    """The 244 signals of 2014 with complete inputs, scored again by the published models."""
    d=pop.release()
    models=d["experiment"]["models"]
    sector={r["cik"]:r["sector"] for r in tr.release()["examples"]}
    rows=[]
    for raw in d["records"]:
        r=dict(zip(FIELDS,raw))
        if r["train"] or r["gaps"]:
            continue
        values=[tr.ratio(r[k],r["assets"]) for k in ("cash","cfo")]
        r.update(sector=sector.get(r["cik"]),p={k:tr.predict(m,values) for k,m in models.items()})
        r["p"]["constant"]=models["original"]["positive"]/models["original"]["n"]
        rows.append(r)
    known=[r for r in rows if r["y"] is not None]
    for k,m in d["experiment"]["paired"].items():
        if k in models:
            require(abs(sum(loss(r,k) for r in known)/len(known)-m["brier"])<1e-12,"published score")
    return rows,known


def population():
    rows,known=evaluation()
    ends=[mi.spread(dict(r,p=dict(forward=r["p"]["expanded"],frequency=r["p"]["original"]))) for r in rows]
    return dict(unknown=len(rows)-len(known),bounds=[sum(v)/len(rows) for v in zip(*ends)],
                **{name:contrast(known,a,b) for name,a,b in (
                    ("published","expanded","original"),("sameYears","reduced","original"),
                    ("earlierRows","expanded","reduced"),("constant","expanded","constant"))})


def training_years():
    """Signals and known outcomes by signal year in the original training partition."""
    rows=[dict(zip(FIELDS,r)) for r in pop.release()["records"]]
    rows=[r for r in rows if r["train"] and r["source"]=="v10"]
    return {year:(n,sum(r["y"] is not None for r in rows if r["accepted"][:4]==year))
            for year,n in sorted(Counter(r["accepted"][:4] for r in rows).items())}


def uses():
    """How many different forecasts were scored on the same 159 companies. Equal scores are one forecast."""
    scored=[*tr.release()["stats"]["metrics"].values(),*pop.release()["experiment"]["paired"].values()]
    return len({round(m["brier"],9) for m in scored})


def coverage():
    """What the accounting table leaves out: 2014 companies, known outcomes, and the industry forecast's loss."""
    return {k:(v["later"]["n"],v["later"]["seen"],[arm["bounds"] for arm in v["later"]["arms"]],v["brier"]["sector"])
            for k,v in ac.release()["studies"].items()}


if __name__=="__main__":
    for finding in (trajectories,population,training_years,uses,coverage):
        print(finding.__name__,finding())
