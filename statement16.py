"""Phase 16. Retrospective direct statement ledger and filing lag sensitivity."""
import argparse
import base64
from collections import Counter
from contextlib import closing
from datetime import date
from decimal import Decimal
from html import unescape
import json
from pathlib import Path
import re
import sqlite3
import zlib
import ghost as g
from physical import canonical,digest,require

cr=g.cr
tr=cr.tr
ROOT=g.ROOT
DESIGN="d14398879cf725cea695f9d9ecf02dfeda281bfd211c8da222431b1d389dadd1"
FILE=ROOT/"evidence/statement16.json"
PIN="d91a7ee3f9cd681891ccec4d20088f01d34ba436da79f6510d8982ec8f6e5c17"
KEYS={"O":"Operating","I":"Investing","F":"Financing","X":"Currency","D":"Net change","B":"Opening","E":"Closing"}
MANUAL=ROOT/"evidence/statement16-review.json"


def number(s):
    match=re.search(r'\(?\s*-?\d[\d,]*(?:\.\d+)?\s*\)?',s)
    require(match and not re.search('—|–|--',s[:match.start()]),"no unambiguous first amount")
    token=match[0].replace(" ","").replace(",","")
    require(token.startswith("(")==token.endswith(")"),"parentheses")
    return Decimal(token.replace("(","-").replace(")",""))


def bridge(amounts):
    require(set(amounts) in (set("OIFDBE"),set("OIFXDBE")),"incomplete bridge")
    # Missing FX rows are never manufactured as facts. Compare the disclosed components.
    return (sum(amounts[k] for k in "OIFX" if k in amounts)-amounts["D"],
            amounts["B"]+amounts["D"]-amounts["E"])


def extract(raw,q,doc,review):
    a=doc["acc"]
    require(digest(raw)==doc["sha256"],"receipt")
    stamp=g.header(raw,q["cik"],a,"10-Q",q)
    require(stamp==doc["accepted"],"acceptance")
    end=date.fromisoformat(re.search(rb"CONFORMED PERIOD OF REPORT:\s*(\d{8})",raw[:20000])[1].decode())
    require(350<=(end-date.fromisoformat(q["period"])).days<=380,"period gap")
    body=raw.split(b"</DOCUMENT>",1)[0].decode("latin1")
    tab=g.Tables()
    tab.feed(body)
    index=review["table"]
    rows=[" ".join(" ".join(v).split()) for v in tab.tables[index-1]]
    pos=list(re.finditer(r"<table[\s>]",body,re.I))[index-1].start()
    title=" ".join(unescape(re.sub("<[^>]+>"," ",body[:pos])).split())[-180:]+" "+" ".join(rows[:6])[:145]
    scope=title.lower()
    require(re.search(r"three\s+(?:months?|mos)",scope) and
            re.search("cash flows",scope) and "consolidated" in scope,"scope")
    scale=review["scale"]
    require(set(re.findall("millions?|thousands?",scope))=={ {1000:"thousands",1000000:"millions"}[scale] },"units")
    require(str(end.year) in title and title.find(str(end.year))<title.find(str(end.year-1))
            and end.strftime("%B").lower() in scope,"period order")
    fy=str(int(q["fy"])+1)
    if a=="0000844965-13-000052":
        require(fy=="2013" and end.isoformat()=="2013-03-31" and b"first quarter of 2013" in raw.lower(),"manual quarter")
    else:
        for field,want in (("DocumentFiscalYearFocus",fy),("DocumentFiscalPeriodFocus","Q1")):
            vals=set(re.findall(rb"<[^< ]*:"+field.encode()+rb"[^>]*>(\w+)",raw))
            require(vals=={want.encode()},"fiscal ambiguity")
    parts=review["rows"]
    label=rows[parts["O"]-1].lower()
    require("operating activities" in label and "cash" in label and "continuing" not in label
            and "discontinued" not in label,"scope")
    amounts={k:number(rows[j-1])*scale for k,j in parts.items()}
    require(all(v==int(v) and abs(v)<2**53 for v in amounts.values()),"non-integral USD")
    usd={k:int(v) for k,v in amounts.items()}
    require(bridge(usd)==(0,0),"unreconciled")
    return dict(acc=a,accepted=stamp,usd=usd["O"],y=int(usd["O"]>0),end=end.isoformat(),url=doc["url"],
                sha256=doc["sha256"],amounts=usd,review=review,classification="VERIFIED_DIRECT")


def recover(db,folder):
    reviews=json.loads(MANUAL.read_bytes())
    cases=g.release()["cases"]
    source={q["acc"]:q for q in g.originals(db)}
    found={}
    for case in cases:
        if case["outcome"] or case["initial"] not in ("no matching quarter","unresolved cash flow"):
            continue
        docs=[d for d in case["docs"] if d["form"]=="10-Q" and d.get("quarter") not in ("Q2","Q3","FY","Q4")]
        if len(docs)!=1 or docs[0]["acc"] not in reviews:
            continue
        doc=docs[0]
        s=case["signal"]
        a=doc["acc"]
        require(a not in g.CONFLICT and s not in found,"quarantine")
        found[s]=extract((folder/(a+".txt")).read_bytes(),source[s],doc,reviews[a])
    require(len(found)==len(reviews),"receipt count")
    return found


def lag(q):
    value=(date.fromisoformat(q["accepted"][:10])-date.fromisoformat(q["period"])).days
    require(value>=0,"negative filing lag")
    return value


def study(db,found):
    old={q["signal"]:q["outcome"] for q in g.release()["cases"] if q["outcome"]}
    require(not set(old)&set(found),"prior outcome")
    rows=g.originals(db)
    for q in rows:
        extra=old.get(q["acc"]) or found.get(q["acc"])
        if extra:
            require(q["y"] is None and extra["accepted"]<("2014" if q["train"] else "2016"),"leakage")
            q["y"]=extra["y"]
        q["values"]=[*q["values"],lag(q)]
    train=[q for q in rows if q["train"] and None not in q["values"] and q["y"] is not None]
    refit=tr.fit(train,2)
    timing=tr.fit(train,3)
    prev=g.release()["stats"]["model"]
    first=cr.release()["study"]["model"]
    for q in rows:
        if not q["train"] and None not in q["values"]:
            q["p"]={k:tr.predict(m,q["values"]) for k,m in [
                ("v12",first),("v13",prev),("forward",refit),("timing",timing)]}
            q["p"]["frequency"]=sum(t["y"] for t in train)/len(train)
    test=[q for q in rows if not q["train"] and "p" in q and q["y"] is not None]
    paired=[q for q in test if q["acc"] not in found]
    require(len(paired)==386 and len({q["cik"] for q in train+test})==len(train)+len(test),"population drift")
    lagloss=tr.contrast([dict(sector=q["sector"],y=q["y"],p=dict(velocity=q["p"]["timing"],levels=q["p"]["forward"])) for q in test])
    diagnostics=cr.validate(test)
    diagnostics["thresholds"]=[cr.matrix(test,"forward",t) for t in (.5,first["positive"]/first["n"])]
    return dict(training=len(train),positive=sum(x["y"] for x in train),labels=cr.rates(rows),same=cr.compare(paired),
                expanded=cr.compare(test),lagLoss=lagloss,diagnostics=diagnostics,missingDelta=cr.missing_bounds(rows),
                fit=refit,timing=timing)


def widen(indexes):
    empty={q["cik"]:q for q in g.release()["cases"] if not q["docs"]}
    out={str(c):[] for c in empty}
    for key,r in sorted(cr.release()["study"]["indexes"].items()):
        p=indexes/key
        require(cr.pop.xr.lab.recovery.sha(p)==r["sha256"],"index")
        with p.open(encoding="latin1") as f:
            for line in f:
                c,_,rest=line.partition("|")
                if not c.isdigit() or int(c) not in empty:
                    continue
                name,form,day,file=rest.strip().rsplit("|",3)
                q=empty[int(c)]
                if q["accepted"][:10]<day<("2014" if q["train"] else "2016") and form in (
                        "10-Q","10-Q/A","10-QT","10-K","8-K","15-12B","15-12G","25","25-NSE","10-KT","10-K/A","15-15D","NT 10-Q"):
                    gap=(date.fromisoformat(day)-date.fromisoformat(q["accepted"][:10])).days
                    if gap<=560:
                        require(re.fullmatch(r"edgar/data/\d+/\d{10}-\d\d-\d{6}\.txt",file),"filing key")
                        out[c].append([form,day,file,gap])
    return out


def expanded_documents(index,folder):
    out={}
    for c,rows in index.items():
        for form,day,key,gap in rows:
            if not (form=="10-Q" and 250<=gap<=520 or form.startswith(("15","25")) or
                    form=="8-K" and any(f.startswith(("15","25")) and 0<=n-gap<45 for f,_,_,n in rows)):
                continue
            a=Path(key).stem
            p=folder/(a+".txt")
            meta=dict(cik=int(c),form=form,day=day,url=cr.pop.SEC+key)
            out[a]=meta
            if not p.is_file():
                meta.update(state="missing")
                continue
            raw=p.read_bytes()
            q=next(t for t in g.release()["cases"] if t["cik"]==int(c))
            meta["sha256"]=digest(raw)
            try:
                meta["accepted"]=g.header(raw,int(c),a,re.escape(form),q)
                meta["state"]="verified header"
                if form=="10-Q":
                    end=date.fromisoformat(re.search(rb"CONFORMED PERIOD OF REPORT:\s*(\d{8})",raw[:20000])[1].decode())
                    signal=next(t[14] for t in cr.release()["records"] if t[0]==int(c))
                    meta.update(period=end.isoformat(),gap=(end-date.fromisoformat(signal)).days)
            except (ValueError,TypeError):
                meta["state"]="withheld"
    return out


# Manual annotations tied to the pinned original filings, never model inputs.
EVENTS={
    "0001354488-14-003778":["2014-07-28","Ambient filed a voluntary Chapter 11 petition. Item 1.03 does not establish shareholder recovery."],
    "0001493761-15-000006":["2014-01-15","Reverse acquisition. VTBH replaced Parametric as the historical accounting entity. Do not splice histories."],
}


def release():
    payload=FILE.read_bytes()
    require(digest(payload)==PIN,"receipt changed")
    d=json.loads(zlib.decompress(base64.b64decode(json.loads(payload)["payload"])))
    require(d["base"]==g.PIN and d["design"]==DESIGN==digest((ROOT/"docs/RECONSTRUCTION16-DESIGN.md").read_bytes())
            and d["review"]==digest(MANUAL.read_bytes()) and d["events"]==EVENTS
            and d["tradeEligible"] is False and d["state"]=="ABSTAIN","research drift")
    return d


def ledgers(d):
    for key in ("facts","index","docs","stats","events"):
        values=d[key] if key!="stats" else {"study":d[key]}
        yield "statement16_"+key, {k:canonical(v) for k,v in values.items()}


def verify(db):
    d=release()
    require(db.execute("pragma user_version").fetchone()[0]==14 and db.execute("pragma integrity_check").fetchone()[0]=="ok"
            and not db.execute("pragma foreign_key_check").fetchall(),"integrity")
    require(dict(db.execute("select * from policy_receipt"))["statement16"]==PIN,"receipt")
    require(cr.sha(cr.asof(db,"2015-12-31"))==cr.ROSTER,"feature drift")
    require(cr.sha([json.loads(r[0]) for r in db.execute("select detail from forward_result order by id")])==cr.release()["hashes"][0],"baseline drift")
    require(dict(db.execute("select cik,detail from ghost_case"))=={x["cik"]:canonical(x) for x in g.release()["cases"]},"case drift")
    for table,values in ledgers(d):
        require(dict(db.execute("select id,detail from "+table))==values,"ledger drift")
    expected={q["cik"]:q["y"] for q in g.originals(db)}
    for q in g.release()["cases"]:
        fact=q["outcome"] or d["facts"].get(q["signal"])
        if fact:
            expected[q["cik"]]=fact["y"]
    require(sorted(tuple(r) for r in db.execute("select cik,y from statement16_targets"))==sorted(expected.items()),"target drift")
    print("v14 verified · 28 additional cash bridges · 405 unknown · ABSTAIN")


def create(base,target,folder=None,indexes=None,extras=None):
    d=release()
    with closing(tr.open_base(base)) as src:
        g.verify(src)
        if folder or indexes or extras:
            require(folder and indexes and extras and recover(src,folder)==d["facts"] and widen(indexes)==d["index"]
                    and expanded_documents(d["index"],extras)==d["docs"],"original evidence mismatch")
        require(study(src,d["facts"])==d["stats"],"study drift")
        target.touch(exist_ok=False)
        try:
            with closing(sqlite3.connect(target)) as db:
                src.backup(db)
                with db:
                    db.execute("begin")
                    for table,values in ledgers(d):
                        db.execute("create table "+table+"(id TEXT PRIMARY KEY,detail TEXT NOT NULL) STRICT")
                        db.executemany("insert into "+table+" values(?,?)",values.items())
                    db.execute("""CREATE VIEW statement16_targets AS SELECT g.cik,g.y AS previous,
                      coalesce(g.y,json_extract(f.detail,'$.y')) AS y,g.corporate_event
                      FROM ghost_targets g LEFT JOIN ghost_case c ON g.cik=c.cik
                      LEFT JOIN statement16_facts f ON f.id=json_extract(c.detail,'$.signal')""")
                    db.execute("insert into policy_receipt values('statement16',?)",(PIN,))
                    db.execute("pragma user_version=14")
                verify(db)
        except BaseException:
            target.unlink()
            raise


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("database",type=Path)
    for arg in ("create","originals","indexes","extras"):
        ap.add_argument("--"+arg,type=Path)
    args=ap.parse_args()
    if args.create:
        create(args.database,args.create,args.originals,args.indexes,args.extras)
    else:
        require(not any((args.originals,args.indexes,args.extras)),"use --create for replay")
        with closing(tr.open_base(args.database)) as db:
            verify(db)
