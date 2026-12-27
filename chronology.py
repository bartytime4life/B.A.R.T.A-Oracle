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
PIN="79c9420878fc4ac09e7152a521d2240e672d051012e89e627f8e6145a3ced7c1"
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


def rates(rows,key="y"):
    n=len(rows)
    yes=sum(x[key]==1 for x in rows)
    no=sum(x[key]==0 for x in rows)
    return dict(n=n,ciks=len({x["cik"] for x in rows}),yes=yes,no=no,unknown=n-yes-no,
                bounds=[tr.ratio(yes,n),tr.ratio(n-no,n)])


def matrix(rows,k,t):
    tp,fp,fn,tn=[sum((r["p"][k]>=t)==a and r["y"]==b for r in rows) for a,b in [(1,1),(1,0),(0,1),(0,0)]]
    return dict(threshold=t,matrix=[tp,fp,fn,tn],precision=tr.ratio(tp,tp+fp),recall=tr.ratio(tp,tp+fn),
                specificity=tr.ratio(tn,tn+fp))


def calibration(rows):
    a=b=0.
    for _ in range(40):
        g=h=i=j=k=0.
        for r in rows:
            p=r["p"]["forward"]
            x=math.log(p/(1-p))
            u=1/(1+math.exp(-max(-30,min(30,a+b*x))))
            w=u*(1-u)
            g+=r["y"]-u
            h+=x*(r["y"]-u)
            i+=w
            j+=w*x
            k+=w*x*x
        det=i*k-j*j
        if det<=1e-10:
            return None
        da,db=(g*k-h*j)/det,(h*i-g*j)/det
        a+=da
        b+=db
        if abs(da)+abs(db)<1e-8:
            return [a,b]
    return None


def loss(rows,k):
    return sum((r["p"][k]-r["y"])**2 for r in rows)/len(rows)


def compare(rows):
    metrics={k:tr.score(rows,k) for k in rows[0]["p"]}
    base=metrics["frequency"]["brier"]
    for m in metrics.values():
        m["skill"]=1-m["brier"]/base
    proxy=[dict(sector=r["sector"],y=r["y"],p=dict(velocity=r["p"]["forward"],levels=r["p"]["frequency"])) for r in rows]
    return dict(scores=metrics,contrast=tr.contrast(proxy))


def validate(rows):
    rng=random.Random(43014)
    diff=[(r["p"]["forward"]-r["y"])**2-(r["p"]["frequency"]-r["y"])**2 for r in rows]
    n=len(rows)
    means=sorted(sum(rng.choices(diff,k=n))/n for _ in range(2000))
    y=[r["y"] for r in rows]
    null=[]
    for _ in range(999):
        rng.shuffle(y)
        null.append(sum((r["p"]["forward"]-t)**2-(r["p"]["frequency"]-t)**2 for r,t in zip(rows,y))/n)
    by=defaultdict(list)
    for r,v in zip(rows,diff):
        by[r["sector"]].append(v)
    g=len(by)
    se=math.sqrt(g/(g-1)*sum((sum(v)-len(v)*sum(diff)/n)**2 for v in by.values()))/n
    return dict(issuerInterval=[means[49],means[1949]],permutationTail=(1+sum(v<=sum(diff)/n for v in null))/1000,
                planningMDE=2.801585*se,calibration=calibration(rows),
                industry={k:[len(v),sum(v)/len(v)] for k,v in by.items()},
                thresholds=[matrix(rows,"forward",t) for t in [.5,rows[0]["p"]["frequency"]]],
                bins=[dict(lower=i/10,n=len(b),pred=sum(r["p"]["forward"] for r in b)/len(b),
                           observed=sum(r["y"] for r in b)/len(b)) for i in range(10)
                      for b in [[r for r in rows if int(10*r["p"]["forward"])==i]] if b])


def walk(rows,history):
    result={}
    for yr in ("2011","2012","2014"):
        sample=[dict(r,**label(r,history[r["cik"]],yr)) for r in rows
                if r["train"] and r["accepted"]<yr and None not in r["values"]]
        sample=[r for r in sample if r["y"] is not None]
        test=[r for r in rows if r["accepted"].startswith(yr) and r["y"] is not None and None not in r["values"]]
        if len({r["y"] for r in sample})<2 or not test:
            result[yr]=dict(n=len(sample),state="ABSTAIN")
            continue
        require(not {r["cik"] for r in sample}&{r["cik"] for r in test},"overlap")
        m=tr.fit(sample,2)
        p=sum(r["y"] for r in sample)/len(sample)
        predictions=[dict(y=r["y"],p=dict(forward=tr.predict(m,r["values"]),frequency=p)) for r in test]
        result[yr]=dict(n=len(sample),test=len(test),forward=loss(predictions,"forward"),frequency=loss(predictions,"frequency"))
    return result


def study(rows,history):
    first=[r for r in rows if r["reason"]=="first"]
    paired=[r for r in first if r["y"] is not None and None not in r["values"]]
    train=[r for r in paired if r["train"]]
    test=[r for r in paired if not r["train"]]
    require(len(first)==len({r["cik"] for r in first}),"issuer overlap")
    model=tr.fit(train,2)
    model.update(n=len(train),positive=sum(r["y"] for r in train))
    old=pop.release()
    old159={r[2] for r in old["records"] if not r[5] and r[10] is not None and not r[11]}
    for r in first:
        if not r["train"] and None not in r["values"]:
            r["p"]={k:tr.predict(m,r["values"]) for k,m in dict(old["experiment"]["models"],forward=model).items()}
            r["p"]["frequency"]=model["positive"]/model["n"]
    original=[r for r in test if r["acc"] in old159]
    groups={}
    matches={q["match"] for q in first}
    for name,fn in [
        ("all",lambda x:x["reason"]!="control candidate"),
        ("spaced",lambda x:x["reason"] in ("first","spaced repeat")),
        ("first",lambda x:x["reason"]=="first"),
        ("matched",lambda x:x["acc"] in matches),
        ("paired distress",lambda x:x["reason"]=="first" and x["match"]),
        ("training",lambda x:x["reason"]=="first" and x["train"]),
        ("evaluation",lambda x:x["reason"]=="first" and not x["train"]),
        ("fit",lambda x:x["reason"]=="first" and x["train"] and x["cash"] is not None),
        ("scoreable",lambda x:"p" in x)]:
        s=[r for r in rows if fn(r)]
        groups[name]={k:rates(s,k) for k in ("y","incomePositive","fcfPositive")}
    return dict(model=model,groups=groups,primary=compare(test),same159=compare(original),
                diagnostics=validate(test),walk=walk(first,history),status=Counter(x["status"] for x in first),
                years={y:rates([x for x in first if x["accepted"].startswith(y)]) for y in sorted({r["accepted"][:4] for r in first})})


def attach(db,folder):
    ledger=json.loads((folder/"roster.json").read_bytes())
    require(sha(ledger)==ROSTER and ledger==roster(source(db)),"population drift")
    pairs=match_controls(ledger)
    matched=set(pairs.values())
    hist=defaultdict(list)
    for q in source(db):
        hist[q["cik"]].append(q)
    rows=[]
    for q in ledger:
        if q["reason"] in ("first","spaced repeat","inside cooldown") or q["acc"] in matched:
            rows.append(dict(q,match=pairs.get(q["acc"]),**label(q,hist[q["cik"]],"2014" if q["train"] else "2016")))
    return ledger,rows,study(rows,hist)


def index_manifest():
    return {f"{y}-{q}.idx":pop.SEC+f"edgar/full-index/{y}/QTR{q}/master.idx" for y in YEARS for q in range(1,5)}


def investigate(rows,folder):
    """Post-study evidence only. Index days never stand in for acceptance times."""
    missing={r["cik"]:r for r in rows if r["reason"]=="first" and r["y"] is None}
    leads=defaultdict(list)
    manifest={}
    for name,url in index_manifest().items():
        path=folder/name
        manifest[name]=dict(url=url,sha256=pop.xr.lab.recovery.sha(path))
        with path.open(encoding="latin1") as f:
            for line in f:
                c,sep,_=line.partition("|")
                if not sep or not c.isdigit() or int(c) not in missing:
                    continue
                q=missing[int(c)]
                _,form,day,key=line.strip().rsplit("|",3)
                if not (form.startswith(("25-","15-","15F-")) or form in ("25","10-Q","NT 10-Q","10-K")):
                    continue
                if not q["accepted"][:10]<day<("2014" if q["train"] else "2016"):
                    continue
                days=(date.fromisoformat(day)-date.fromisoformat(q["accepted"][:10])).days
                if days<=540:
                    require(key.startswith("edgar/data/") and day[:4]==name[:4],"index identity")
                    leads[q["acc"]].append(dict(form=form,day=day,key=key,package=name,days=days))
    for q in missing.values():
        items=sorted(leads[q["acc"]],key=lambda x:(x["day"],x["key"]))
        def rank(t):
            return 0 if t["form"].startswith(("25","15")) else 1 if t["form"]=="NT 10-Q" else 2
        if items:
            m=min(items,key=lambda x:(rank(x),abs(x["days"]-365)))
            q["lead"]=m
        q["indexClass"]=("Form 15 or 25" if items and rank(m)==0 else "late report notice" if items and rank(m)==1
                         else "periodic filing" if items else "no selected entry")
    return manifest,dict(leads)


def missing_bounds(rows):
    changes=[]
    for r in rows:
        if "p" in r:
            changes.append([(r["p"]["forward"]-y)**2-(r["p"]["frequency"]-y)**2
                            for y in ([0,1] if r["y"] is None else [r["y"]])])
    return [sum(map(f,changes))/len(changes) for f in (min,max)]


def evidence(rows,study,folder):
    manifest,leads=investigate(rows,folder)
    study.update(indexes=manifest,missingDelta=missing_bounds(rows),
                 leadCounts=Counter(r["indexClass"] for r in rows if "indexClass" in r),
                 unknownByCash={k:rates([x for x in rows if x["reason"]=="first" and not x["train"] and
                   (x["cash"] is None if k=="unknown" else x["cash"] is not None and (x["values"][0]<.1)==(k=="below10"))])
                   for k in ("unknown","below10","other")})
    return leads


def asof(db,day):
    """Feature-only end-of-day interface. No outcome, lead, prediction or future membership columns."""
    require(date.fromisoformat(day).isoformat()==day and "2009"<=day<"2016","reserved date")
    return [json.loads(r[0]) for r in db.execute("""select detail from forward_decision
            where substr(accepted,1,10)<=? order by id""",(day,))]


def archive_summary(db,ledger,rows,study,leads):
    files={k:dict(sha256=v["sha256"],url=v["url"]) for k,v in pop.release()["packages"].items()}
    for k,url,h in db.execute("select package,source,sha256 from archive_package"):
        files[k]=dict(url=url,sha256=h)
    records=[]
    for r in rows:
        if r["reason"]!="first":
            continue
        records.append([r[k] for k in ("cik","name","acc","accepted","assets","cash","cfo","sector","train",
                                      "status","follow","observed","y","package","period")]+
                       [r.get("p",{}).get("forward"),r.get("indexClass"),r.get("lead",{}).get("key")])
    return dict(study=study,files=files,records=records,base=pop.PIN,design=DESIGN,roster=sha(ledger),
                hashes=[sha(rows),sha(leads)],counts=Counter(q["reason"] for q in ledger),state="ABSTAIN",tradeEligible=False)


def release():
    content=FILE.read_bytes()
    require(digest(content)==PIN and digest((ROOT/"docs/CHRONOLOGY-DESIGN.md").read_bytes())==DESIGN,"receipts")
    d=json.loads(zlib.decompress(base64.b64decode(json.loads(content)["payload"])))
    require(d["base"]==pop.PIN and d["design"]==DESIGN and d["roster"]==ROSTER and d["tradeEligible"] is False,"lineage")
    return d


def verify(db):
    d=release()
    require(db.execute("pragma user_version").fetchone()[0]==12 and db.execute("pragma integrity_check").fetchone()[0]=="ok"
            and not db.execute("pragma foreign_key_check").fetchall(),"v12 integrity")
    require(dict(db.execute("select * from policy_receipt"))["chronology"]==PIN,"version")
    require([x for x, in db.execute("select detail from forward_study")]==[canonical(d)],"study drift")
    ledger=asof(db,"2015-12-31")
    require(sha(ledger)==ROSTER and ledger==roster(source(db)),"frozen roster")
    rows=[json.loads(raw) for raw, in db.execute("select detail from forward_result order by id")]
    leads={k:json.loads(v) for k,v in db.execute("select * from filing_lead")}
    require([sha(rows),sha(leads)]==d["hashes"],"linked data drift")
    n,loss0=db.execute("""select count(*),avg((p-y)*(p-y)) from forward_evaluation
                            where p is not null and y is not null""").fetchone()
    m=d["study"]["primary"]["scores"]["forward"]
    require(n==m["n"] and abs(loss0-m["brier"])<1e-10,"SQL score")
    print("Verified v12",len(ledger),n,loss0,"ABSTAIN")


def create(base,folder,indexes,target):
    d=release()
    require(all(pop.xr.lab.recovery.sha(indexes/k)==v["sha256"] for k,v in d["study"]["indexes"].items()),"index drift")
    with closing(tr.open_base(base)) as src:
        pop.verify(src)
        ledger,rows,stats=attach(src,folder)
        leads=evidence(rows,stats,indexes)
        require(archive_summary(src,ledger,rows,stats,leads)==d,"research drift")
        target.touch(exist_ok=False)
        try:
            with closing(sqlite3.connect(target)) as db:
                src.backup(db)
                db.row_factory=sqlite3.Row
                db.executescript("""
                    BEGIN;
                    CREATE TABLE forward_decision(id INTEGER PRIMARY KEY,detail TEXT NOT NULL,
                        accepted TEXT GENERATED ALWAYS AS (json_extract(detail,'$.accepted')) VIRTUAL) STRICT;
                    CREATE INDEX decision_time ON forward_decision(accepted);
                    CREATE UNIQUE INDEX decision_accession ON forward_decision(json_extract(detail,'$.acc'));
                    CREATE TABLE forward_result(id INTEGER PRIMARY KEY,detail TEXT NOT NULL) STRICT;
                    CREATE TABLE filing_lead(accession TEXT PRIMARY KEY,detail TEXT NOT NULL) STRICT;
                    CREATE TABLE forward_study(detail TEXT NOT NULL) STRICT;
                    CREATE VIEW forward_evaluation AS SELECT json_extract(detail,'$.cik') cik,
                        json_extract(detail,'$.p.forward') p,json_extract(detail,'$.y') y,
                        json_extract(detail,'$.observed') available FROM forward_result
                        WHERE json_extract(detail,'$.reason')='first' AND json_extract(detail,'$.train')=0;
                    PRAGMA user_version=12;
                """)
                with db:
                    for table,data in [("forward_decision",ledger),("forward_result",rows)]:
                        db.executemany(f"insert into {table}(detail) values(?)",((canonical(x),) for x in data))
                    db.executemany("insert into filing_lead values(?,?)",((k,canonical(v)) for k,v in leads.items()))
                    db.execute("insert into forward_study values(?)",(canonical(d),))
                    db.execute("insert into policy_receipt values('chronology',?)",(PIN,))
                verify(db)
        except BaseException:
            target.unlink()
            raise


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("database",type=Path)
    ap.add_argument("--folder",type=Path)
    ap.add_argument("--indexes",type=Path)
    options=ap.add_mutually_exclusive_group()
    options.add_argument("--create",type=Path)
    options.add_argument("--freeze",action="store_true")
    options.add_argument("--as-of")
    options.add_argument("--inventory",action="store_true")
    args=ap.parse_args()
    if args.create:
        require(args.folder and args.indexes,"provide frozen folder and indexes")
        create(args.database,args.folder,args.indexes,args.create)
    elif args.inventory:
        for name,row in release()["study"]["indexes"].items():
            if not args.indexes or not (args.indexes/name).is_file() or pop.xr.lab.recovery.sha(args.indexes/name)!=row["sha256"]:
                print(name,row["url"],row["sha256"])
    else:
        with closing(tr.open_base(args.database)) as conn:
            if args.freeze:
                require(args.folder and args.folder.is_dir(),"provide folder")
                freeze(conn,args.folder)
            elif args.as_of:
                require(sha([json.loads(v) for v, in conn.execute("select detail from forward_decision order by id")])==ROSTER,
                        "untrusted decision table")
                print(canonical(asof(conn,args.as_of)))
            else:
                verify(conn)
