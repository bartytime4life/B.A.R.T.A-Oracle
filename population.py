"""Offline v11 study and source registry. Frozen windows, no price inference."""
import argparse
import base64
from collections import Counter,defaultdict
from contextlib import closing
from datetime import date
from decimal import Decimal
import json
import math
from pathlib import Path
import re
import sqlite3
import zipfile
import zlib
import trajectory as tr
from physical import canonical,digest,require

xr=tr.ac.rc.xray
DESIGN="360e8db5f768a95768b5e39bc6edbf31a0b5cd2e50c453eac41b4e274176884a"
FILE=tr.ac.rc.ROOT/"evidence/population.json"
PIN="16069b9bc3c72b8e8cd1560d486e039d0503576d14dbf8c51b883b7958cf270a"
YEARS=(1998,2007)
PACKAGES=[f"{y}q{q}.zip" for y in (2009,2010) for q in range(1,5)]
SEC="https://www.sec.gov/Archives/"
FAMILIES={
    "A health":["cash","assets","cfo","liabilities"],
    "B liquidity":["currentAssets","currentLiabilities","working","cash","due"],
    "C profitability":["revenue","operating","income"],
    "D debt":["due","noncurrent","interest","issued","paid"],
    "E cash":["cfo","capex","income"],
    "lean":["cash","assets","cfo"],
}
LABELS=["working ratio","cash ratio","CFO ratio","working change","cash change",
        "working acceleration","cash acceleration","annual CFO change","operating ratio"]


def early(folder):
    archive={}
    reports=[]
    for k in PACKAGES:
        p=folder/k
        rows=xr.read_package(p,"2008","2011")
        with zipfile.ZipFile(p) as z:
            with z.open("sub.txt") as f:
                n=sum(1 for line in f)-1
        archive[k]=dict(url=xr.lab.BASE+k,sha256=xr.lab.recovery.sha(p),total=n,selected=len(rows),
                        facts=sum(len(f) for r in rows for f in r["facts"].values()))
        for r in rows:
            require(k[:4]==r["filed"][:4] and r["accepted"][:4] in ("2009","2010"),"archive dates")
            reports.append(dict(r,package=k))
    require(len(set(x["acc"] for x in reports))==len(reports),"duplicate accession")
    return archive,reports


def legacy_values(raw):
    # Historical Financial Data Schedules. Preserve signs and multipliers as review leads only.
    text=raw.decode("latin1")
    blocks=re.findall(r"<ARTICLE>\s*5\s*(.*?)(?=</TABLE>|<ARTICLE>|</DOCUMENT>)",text,re.S|re.I)
    rows=[]
    for block in blocks:
        if "<PERIOD-END>" not in block.upper():
            continue
        def get(key):
            items=re.findall("<"+key+r">[ \t]*([^<\r\n]+)",block,re.I)
            return items[0].strip() if len(items)==1 else None
        mult=get("MULTIPLIER")
        scale=mult.replace(",","") if mult else ""
        def money(k):
            v=get(k)
            if scale not in ("1","1000","1000000") or not v:
                return None
            if not re.fullmatch(r"(?:-?\d+|\(\d+\))",v.replace(",","")):
                return None
            return int(v.replace(",","").replace("(","-").replace(")",""))*int(scale)
        rows.append(dict(period=get("PERIOD-END"),currency=get("CURRENCY"),scale=mult,
                         assets=money("TOTAL-ASSETS"),income=money("NET-INCOME"),cash=money("CASH")))
    return rows


def index_rows(path,year):
    require(year in YEARS,"index unavailable")
    with path.open(encoding="latin1") as f:
        for line in f:
            parts=line.strip().split("|")
            if len(parts)!=5 or parts[2] not in ("10-K","10-K/A","10-Q","10-Q/A","8-K","20-F","6-K"):
                continue
            cik,name,form,day,key=parts
            require(cik.isdigit() and day.startswith(str(year)) and date.fromisoformat(day).month<=3 and
                    re.fullmatch(r"edgar/data/[0-9]+/[0-9]{10}-[0-9]{2}-[0-9]{6}\.txt",key),"index schema")
            yield dict(cik=int(cik),name=name,form=form,day=day,key=key)


def history(folder):
    indexes=[]
    summary={}
    pilots=[]
    for y in YEARS:
        path=folder/(str(y)+".idx")
        rows=list(index_rows(path,y))
        indexes.extend(rows)
        summary[path.name]=dict(sha256=xr.lab.recovery.sha(path),url=SEC+f"edgar/full-index/{y}/QTR1/master.idx",
                                counts=Counter(r["form"] for r in rows),ciks=len({r["cik"] for r in rows}))
        for r in sorted([r for r in rows if r["form"]=="10-K"],key=lambda x:digest(x["key"].encode()))[:12]:
            p=folder/Path(r["key"]).name
            t=dict(r,url=SEC+r["key"],state="missing",schedules=[])
            if p.exists():
                raw=p.read_bytes()
                require(p.stem.encode() in raw[:8000],"legacy identity")
                t.update(state="review",sha256=digest(raw),schedules=legacy_values(raw))
            pilots.append(t)
    return summary,indexes,pilots


def transaction(folder):
    p=folder/"dell.txt"
    raw=p.read_bytes()
    require(all(s in raw for s in (b"0001193125-13-416110",b"$13.75",b"$0.13",b"20131029165923")),"Dell receipt")
    return dict(cik=826083,acc="0001193125-13-416110",sha256=digest(raw),url=SEC+"edgar/data/826083/0001193125-13-416110.txt",
                accepted="2013-10-29 16:59:23",effective="2013-10-29",record="2013-10-28",
                cashCents=1375,dividendCents=13,eligible="Non-excluded, non-dissenting shares. Dividend requires separate record-date entitlement.",
                tradeEligible=False)


def entitlement(event,converted,record):
    if converted is None or record is None:
        return None
    require(all(type(x) is int and x>=0 for x in (converted,record)),"invalid share count")
    return converted*event["cashCents"]+record*event["dividendCents"]


def extra(db,old,docs):
    excluded={x["cik"] for x in old}|{c for c, in db.execute("select cik from principal union select cik from coverage_signal union select cik from xray_signal")}
    groups=defaultdict(list)
    def add(row):
        cik=row["cik"]
        if cik not in excluded and int(digest(str(cik).encode())[0],16)<8:
            groups[cik].append(tr.report(row))
    for d in docs:
        if d["form"]=="10-Q" and d["fp"]=="Q1":
            add(dict(cik=d["cik"],name=d["name"],sic=d["sic"],acc=d["acc"],period=date.fromisoformat(d["end"]).isoformat(),
                     form=d["form"],accepted=d["accepted"],fp=d["fp"],fy=d["fy"],facts=canonical(d["facts"])))
    for row in db.execute("""select s.cik,s.registrant name,s.sic,s.accession acc,s.period,s.form,s.accepted,x.fp,x.fy,x.facts
         from submission s join xray_report x using(accession)
         where s.form='10-Q' and x.fp='Q1' and s.accepted<'2014' order by s.cik,s.accepted"""):
        add(row)
    result=[]
    for cik,h in sorted(groups.items()):
        for r in sorted(h,key=lambda x:(x["accepted"],x["acc"])):
            if not ("2009"<=r["accepted"]<"2012" and (r["assets"] or 0)>0 and (r["cfo"] or 0)<0
                    and sum(t["period"]==r["period"] and t["accepted"]==r["accepted"] for t in h)==1):
                continue
            yr=int(r["fy"]) if r["fy"].isdigit() else -1
            follow=tr.window_match(h,r,"Q1",yr+1,(350,380),False)
            result.append(dict(acc=r["acc"],cik=cik,name=r["name"],accepted=r["accepted"],train=True,
                               sector=str(r["sic"])[:2],window=[None,None,r],values=[None]*9,follow=follow,
                               y=int(follow["cfo"]>0) if follow and follow["cfo"] is not None else None))
            break
    return result


def classify(db,signal,added):
    q=signal["window"][2]
    data=dict(q)
    if not added or signal["accepted"]>="2011":
        raw=db.execute("select facts from xray_report where accession=?",(signal["acc"],)).fetchone()
        if raw:
            f=json.loads(raw[0])
            for k in ("liabilities","paid","issued"):
                vals=f.get(k+(":0" if k=="liabilities" else ":1"),[])
                data[k]=int(vals[0][0]) if len(vals)==1 and vals[0][0].lstrip("-").isdigit() else None
    missing={key:[k for k in fields if data.get(k) is None] for key,fields in FAMILIES.items()}
    if data.get("due") is not None and data["due"]<=0:
        missing["B liquidity"].append("positive due")
    if data.get("capex") is not None and data["capex"]<0:
        missing["E cash"].append("capex sign")
    missing["F full history"]=[k for k,x in zip(LABELS,signal["values"]) if x is None]
    missing["G physical"]=["no point-in-time link"]
    lean=[tr.ratio(data[k],data["assets"]) for k in ("cash","cfo")]
    outcome=signal["y"]
    status="observed"
    if outcome is None:
        status="missing CFO" if signal["follow"] is not None else "no eligible follow-up"
        if signal["train"] and not signal["follow"]:
            for day,accepted in db.execute("""select period,accepted from submission join xray_report using(accession)
                where cik=? and fp='Q1' and form='10-Q' and accepted>='2014'""",(signal["cik"],)):
                if 350<=(date.fromisoformat(day)-date.fromisoformat(q["period"])).days<=380:
                    status="later candidate past cutoff"
    return dict(acc=signal["acc"],name=signal["name"],cik=signal["cik"],accepted=q["accepted"],sector=signal["sector"],
                source="earlier" if added else "v10",train=signal["train"],values=lean,missing=missing,y=outcome,
                assets=q["assets"],cash=q["cash"],cfo=q["cfo"],follow=signal["follow"]["acc"] if signal["follow"] else None,
                status=status,chain=signal["window"][0] is not None,prior=bool(signal.get("previous")))


def fit_study(rows):
    complete=[r for r in rows if None not in r["values"] and r["y"] is not None]
    train=[r for r in complete if r["train"]]
    test=[r for r in complete if not r["train"]]
    paired=[r for r in test if not r["missing"]["F full history"]]
    old=[r for r in train if r["source"]=="v10"]
    models={}
    for name,sample in [("original",[r for r in old if not r["missing"]["F full history"]]),("reduced",old),("expanded",train)]:
        m=tr.fit(sample,2)
        m.update(n=len(sample),positive=sum(r["y"] for r in sample))
        models[name]=m
    for r in test:
        r["p"]={k:tr.predict(m,r["values"]) for k,m in models.items()}
        for k,m in models.items():
            r["p"][k+"Base"]=m["positive"]/m["n"]
    proxy=[dict(r,p={"velocity":r["p"]["expanded"],"levels":r["p"]["original"]}) for r in paired]
    comparison=tr.contrast(proxy)
    diff=defaultdict(list)
    for r in proxy:
        diff[r["sector"]].append((r["p"]["velocity"]-r["y"])**2-(r["p"]["levels"]-r["y"])**2)
    g=len(diff)
    se=math.sqrt(g/(g-1)*sum((sum(v)-len(v)*comparison["delta"])**2 for v in diff.values()))/len(proxy)
    comparison.update(clusterSE=se,planningMDE=2.801585*se)
    return dict(models=models,primary=comparison,
                paired={k:tr.score(paired,k) for k in paired[0]["p"]},
                wider={k:tr.score(test,k) for k in test[0]["p"]})


def counts(rows):
    groups={}
    for name,subset in (("train",[r for r in rows if r["train"] and r["source"]=="v10"]),
                        ("test",[r for r in rows if not r["train"]]),("earlier",[r for r in rows if r["source"]=="earlier"])):
        steps=[("Eligible signals",subset)]
        if name!="earlier":
            for k,label in (("chain","Q3 and FY chain"),("prior","Prior Q1"),("full","Complete ratios"),("target","Observed target")):
                steps.append((label,[r for r in steps[-1][1] if (not r["missing"]["F full history"] if k=="full" else
                                                       r["y"] is not None if k=="target" else r[k])]))
        if name=="train":
            require([len(v) for k,v in steps][-1]==65,"training drift")
        families={}
        for k in subset[0]["missing"]:
            if name=="earlier" and k!="lean":
                continue
            eligible=[r for r in subset if not r["missing"][k]]
            families[k]=tr.ac.rc.xray.lab.recovery.rate([dict(positive=bool(r["y"]) if r["y"] is not None else None) for r in eligible])
        blockers=Counter(v for r in subset if len(r["missing"]["F full history"])==1 and r["y"] is not None for v in r["missing"]["F full history"])
        groups[name]=dict(steps=[(k,len(v)) for k,v in steps],families=families,blockers=blockers,status=Counter(r["status"] for r in subset))
    return groups


def build(db,folder):
    archives,docs=early(folder)
    idx,indexes,pilots=history(folder)
    old=[json.loads(r[0]) for r in db.execute("select detail from trajectory_sample order by cik")]
    additional=extra(db,old,docs)
    rows=[classify(db,r,False) for r in old]+[classify(db,r,True) for r in additional]
    require(len(rows)==len(set(r["cik"] for r in rows)),"CIK overlap")
    stats=fit_study(rows)
    stats["paired"]["oldCombined"]=tr.release()["stats"]["metrics"]["combined"]
    known={r[0] for r in db.execute("select distinct cik from submission")}
    counts0=counts(rows)
    result=dict(base=tr.PIN,protocol=DESIGN,packages=archives,index=idx,pilot=pilots,event=transaction(folder),
                structure=counts0,experiment=stats,earlyCIKs=len({r["cik"] for r in docs}),
                addedCIKs=len({r["cik"] for r in docs}-known),signals=len(rows),state="ABSTAIN",tradeEligible=False,
                hashes=[digest(canonical(s).encode()) for s in (rows,docs,indexes)])
    return json.loads(canonical(result)),rows,docs,indexes


def diagnostic(db,docs,rows):
    before=extra(db,[],docs)
    def tally(items):
        return {y:dict(n=len(g),observed=sum(r["y"] is not None for r in g),positive=sum(r["y"]==1 for r in g),
                       sectors=len({r["sector"] for r in g})) for y in sorted({r["accepted"][:4] for r in items})
                for g in [[r for r in items if r["accepted"].startswith(y)]]}
    return dict(before=tally(before),after=tally([r for r in rows if r["source"]=="earlier"]),all=tally(rows))


def cards(r,rows,docs,db):
    out=dict(r,selection=diagnostic(db,docs,rows))
    out["records"]=[[x[k] for k in ("cik","name","acc","accepted","source","train","status","cash","assets","cfo","y")]+
                    [x["missing"]["F full history"] if x["source"]=="v10" else None] for x in rows]
    return out


def release():
    content=FILE.read_bytes()
    require(digest(content)==PIN and digest((tr.ac.rc.ROOT/"docs/POPULATION-DESIGN.md").read_bytes())==DESIGN,"receipts")
    result=json.loads(zlib.decompress(base64.b64decode(json.loads(content)["payload"])))
    require(result["base"]==tr.PIN and result["protocol"]==DESIGN and result["tradeEligible"] is False,"lineage")
    return result


TABLES=("population_signal","early_report","legacy_index")


def verify(db):
    r=release()
    require(db.execute("pragma user_version").fetchone()[0]==11 and
            db.execute("pragma integrity_check").fetchone()[0]=="ok" and not db.execute("pragma foreign_key_check").fetchall(),"v11 integrity")
    require(dict(db.execute("select * from policy_receipt"))["population"]==PIN,"receipt")
    require([v for v, in db.execute("select detail from population_study")]==[canonical(r)],"summary")
    for name,sha in zip(TABLES,r["hashes"]):
        data=[json.loads(v) for v, in db.execute(f"select detail from {name} order by id")]
        require(digest(canonical(data).encode())==sha,name)
    for key in ("original","expanded","reduced"):
        n,loss=db.execute(f"""select count(*),avg(({key}-actual)*({key}-actual))
            from population_predictions where paired=1""").fetchone()
        require(n==159 and abs(loss-r["experiment"]["paired"][key]["brier"])<1e-10,"score")
    print("v11 verified",r["signals"],"signals • 159 paired • ABSTAIN")


def manifest():
    r=release()
    sources={**r["packages"],**r["index"],"dell.txt":r["event"]}
    sources.update({Path(x["key"]).name:x for x in r["pilot"]})
    return {k:dict(url=v["url"],sha256=v["sha256"]) for k,v in sources.items()}


def check_files(folder):
    return {name:v for name,v in manifest().items() if not (folder/name).is_file()
            or xr.lab.recovery.sha(folder/name)!=v["sha256"]}


def create(base,target,folder):
    require(not check_files(folder),"missing or changed inputs, use --inventory")
    with closing(tr.open_base(base)) as src:
        tr.verify(src)
        r,rows,docs,idx=build(src,folder)
        require(cards(r,rows,docs,src)==release(),"study or source drift")
        target.touch(exist_ok=False)
        try:
            with closing(sqlite3.connect(target)) as db:
                src.backup(db)
                with db:
                    for name,items in zip(TABLES,(rows,docs,idx)):
                        db.execute(f"create table {name}(id INTEGER PRIMARY KEY, detail TEXT NOT NULL) STRICT")
                        db.executemany(f"insert into {name}(detail) values(?)",((canonical(v),) for v in items))
                    db.execute("create unique index one_issuer on population_signal(json_extract(detail,'$.cik'))")
                    db.execute("create unique index early_accession on early_report(json_extract(detail,'$.acc'))")
                    db.execute("create index legacy_issuer on legacy_index(json_extract(detail,'$.cik'))")
                    db.execute("create table population_study(detail TEXT NOT NULL) STRICT")
                    db.execute("insert into population_study values(?)",(canonical(release()),))
                    db.execute("insert into policy_receipt values('population',?)",(PIN,))
                    db.execute("""create view population_predictions as select json_extract(detail,'$.cik') cik,
                        json_extract(detail,'$.y') actual,json_extract(detail,'$.p.original') original,
                        json_extract(detail,'$.p.reduced') reduced,json_extract(detail,'$.p.expanded') expanded,
                        json_array_length(detail,'$.missing."F full history"')=0 paired
                        from population_signal where json_type(detail,'$.p')='object'""")
                    db.execute("pragma user_version=11")
                verify(db)
        except BaseException:
            target.unlink()
            raise


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("database",type=Path)
    ap.add_argument("--archive",type=Path)
    ap.add_argument("--create",type=Path)
    ap.add_argument("--inventory",action="store_true")
    args=ap.parse_args()
    if args.inventory:
        print(json.dumps(check_files(args.archive) if args.archive else manifest(),indent=2))
        raise SystemExit
    if args.create:
        require(args.archive is not None,"provide archive")
        create(args.database,args.create,args.archive)
    else:
        with closing(tr.open_base(args.database)) as db:
            verify(db)
