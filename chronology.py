"""Phase 14. Offline source, signal and retrospective outcome layers."""
import argparse
import base64
from collections import Counter,defaultdict
from contextlib import closing
from datetime import date,datetime
import json
import math
from pathlib import Path
import random
import sqlite3
import zlib
import population as pop
from physical import canonical,digest,require

tr=pop.tr
ROOT=tr.ac.rc.ROOT
FILE=ROOT/"evidence/chronology.json"
PIN="REPLACE_ME"
DESIGN="a852ae9b2a16fecf7ae799faf4867bbb8f65beb02698cf08607e8095530ffdc8"
FIELDS=("cik","name","sic","acc","accepted","fy","period","assets","cash","cfo","package")
YEARS=range(2010,2016)


def sha(obj):
    return digest(canonical(obj).encode())


def source(db):
    for raw, in db.execute("select detail from early_report"):
        q=json.loads(raw)
        if q["form"]=="10-Q" and q["fp"]=="Q1":
            q.update(period=date.fromisoformat(q["end"]).isoformat(),facts=canonical(q["facts"]))
            yield tr.report(q)
    for q in db.execute("""select s.cik,s.registrant name,s.sic,s.accession acc,s.period,s.form,
        s.accepted,x.fp,x.fy,x.facts,s.package from submission s join xray_report x using(accession)
        where s.form='10-Q' and x.fp='Q1' and s.accepted<'2016'"""):
        yield tr.report(q)


def feature(q,cut):
    require("2009"<=cut<="2016" and "2009"<=q["accepted"]<cut,"outside frozen window")
    require(q["form"]=="10-Q" and q["fp"]=="Q1" and q["period"]<=q["accepted"][:10],"source")
    datetime.fromisoformat(q["accepted"])
    return {k:q[k] for k in FIELDS}


def roster(reports,cut="2015"):
    require("2009"<cut<="2015","holdout")
    inputs=[feature(q,cut) for q in reports if q["accepted"]<cut]
    inputs.sort(key=lambda q:(q["accepted"],q["acc"]))
    require(len(inputs)==len({q["acc"] for q in inputs}),"duplicate accession")
    def key(q):
        return q["cik"],q["period"],q["accepted"]
    ties=Counter(map(key,inputs))
    last={}
    ledger=[]
    for q in inputs:
        c=q["cik"]
        train=int(digest(str(c).encode())[0],16)<8
        yr=q["accepted"][:4]
        day=date.fromisoformat(q["accepted"][:10])
        if not (yr<="2012" if train else yr=="2014"):
            reason="outside partition window"
        elif ties[key(q)]>1:
            reason="simultaneous tie"
        elif (q["assets"] or 0)<=0:
            reason="assets unavailable or invalid"
        elif q["cfo"] is None:
            reason="unresolved operating cash flow"
        elif q["cfo"]>=0:
            reason="control candidate" if q["cfo"] else "zero operating cash flow"
        elif c not in last:
            reason="first"
        elif (day-last[c]).days>=540:
            reason="spaced repeat"
        else:
            reason="inside cooldown"
        if reason in ("first","spaced repeat"):
            last[c]=day
        ledger.append(dict(q,reason=reason,train=train,sector=str(q["sic"])[:2],
                           values=[tr.ratio(q[k],q["assets"]) for k in ("cash","cfo")]))
    return ledger


def freeze(db,folder):
    ledger=roster(source(db))
    target=folder/"roster.json"
    with target.open("x",encoding="ascii",newline="") as f:
        f.write(canonical(ledger))
    print(sha(ledger),len(ledger),Counter(q["reason"] for q in ledger))


def match_controls(ledger):
    def key(q):
        return q["sector"],q["accepted"][:4]
    pool=defaultdict(list)
    for q in ledger:
        if q["reason"]=="control candidate":
            pool[key(q)].append(q)
    used=set()
    pairs={}
    for q in ledger:
        if q["reason"]=="first":
            candidates=[x for x in pool[key(q)] if x["cik"]!=q["cik"] and x["cik"] not in used]
            if candidates:
                x=min(candidates,key=lambda x:(abs(math.log(x["assets"]/q["assets"])),x["acc"]))
                used.add(x["cik"])
                pairs[q["acc"]]=x["acc"]
    return pairs


def label(q,history,cut):
    require(q["accepted"]<cut<=("2014" if q["train"] else "2016"),"outcome cutoff")
    day=date.fromisoformat(q["period"])
    hits=[t for t in history if q["accepted"]<t["accepted"]<cut and t["cik"]==q["cik"]
          and 350<=(date.fromisoformat(t["period"])-day).days<=380]
    out=dict(y=None,incomePositive=None,fcfPositive=None,observed=None,follow=None)
    if len(hits)!=1:
        return dict(out,status="ambiguous" if hits else "no matching quarter")
    t=hits[0]
    if not q["fy"].isdigit() or t["fy"]!=str(int(q["fy"])+1):
        return dict(out,status="fiscal mismatch")
    out.update(observed=t["accepted"],follow=t["acc"])
    if t["income"] is not None:
        out["incomePositive"]=int(t["income"]>0)
    if t["cfo"] is None:
        return dict(out,status="unresolved cash flow")
    if t["capex"] is not None and t["capex"]>=0:
        out["fcfPositive"]=int(t["cfo"]>t["capex"])
    return dict(out,y=int(t["cfo"]>0),status="positive" if t["cfo"]>0 else "nonpositive")


ROSTER="40729bfd8602b2f0a1a3d03e0011e45bbe7f73fbd9f703b8490087c47ab3dd46"
