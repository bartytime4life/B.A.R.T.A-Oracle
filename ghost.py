"""Offline retrospective investigations. Never a feature or trading interface."""
import argparse
import base64
from collections import Counter,defaultdict
from contextlib import closing
from datetime import date,datetime
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sqlite3
import zlib
import chronology as cr
import filing_review
import reconstruct as rc
from physical import canonical,digest,require

ROOT=cr.ROOT
DESIGN="aacd72d67a3fc49bfb606b6b3e3ab3e99c81c537b40297810174d5b324ee86ed"
FILE=ROOT/"evidence/ghost.json"
PIN="87428af549cf9a223e65ec6c43f8eca444680180a963d6d0f4cf93a880a7c34b"
STATEMENTS=ROOT/"evidence/ghost-statements.json"
SEC=cr.pop.SEC+"edgar/data/"
CONFLICT={"0001491487-13-000010":"statement amount differs","0001017110-15-000016":"opposite statement sign"}


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables=[]
        self.stack=[]

    def handle_starttag(self,tag,attrs):
        if tag=="table":
            self.tables.append([])
            self.stack.append(self.tables[-1])
        elif tag=="tr" and self.stack:
            self.stack[-1].append([])

    def handle_endtag(self,tag):
        if tag=="table" and self.stack:
            self.stack.pop()

    def handle_data(self,data):
        if self.stack and self.stack[-1]:
            self.stack[-1][-1].append(data)


def statement(raw,proof):
    parser=Tables()
    parser.feed(raw.split(b"</DOCUMENT>",1)[0].decode("latin1"))
    row=" ".join(" ".join(parser.tables[proof["table"]-1][proof["row"]-1]).split())
    require(re.search(r"operating activit|used in operations",row,re.I),"cash flow caption")
    nums=re.findall(r"\(?\s*-?\d[\d,]*\s*\)?",row)
    token=nums[proof["column"]-1].replace(",","").replace(" ","")
    amount=int(token.replace("(","-").replace(")",""))
    require(amount==proof["displayed"] and proof["scale"] in (1,1000),"statement drift")
    return amount*proof["scale"]


def shares(cents,count):
    if cents is None or count is None:
        return None
    require(type(count) is int and 0<=count<=10**9 and type(cents) is int and cents>0,"whole eligible shares")
    return count*cents


def valid_amount(q,doc,proof):
    require(doc["fp"]=="Q1" and q["fy"].isdigit() and doc["fy"]==str(int(q["fy"])+1),"fiscal change")
    end=date.fromisoformat(doc["end"])
    require(350<=(end-date.fromisoformat(q["period"])).days<=380,"period gap")
    points=[v for v in doc["facts"].get("cfo",[]) if 77<=(end-date.fromisoformat(v[0])).days+1<=105]
    require(len({(v[0],v[1]) for v in points})==1,"no unique direct CFO")
    start,amount,decimals,context,taxonomy=points[0]
    require(proof and proof["end"]==doc["end"] and proof["displayed"]*proof["scale"]==amount,"statement review required")
    return dict(usd=amount,start=start,end=doc["end"],decimals=decimals,context=context,taxonomy=taxonomy,proof=proof)


def header(raw,cik,acc,form,signal):
    head=raw.split(b"</SEC-HEADER>",1)[0].decode("latin1")
    require(re.search(r"ACCESSION NUMBER:\s*"+re.escape(acc)+r"\s",head) and
            re.search(r"CONFORMED SUBMISSION TYPE:\s*"+form+r"\s",head) and
            cik in {int(i) for i in re.findall(r"CENTRAL INDEX KEY:\s*(\d+)",head)},"issuer or form")
    t=re.search(r"<ACCEPTANCE-DATETIME>(\d{14})",head)
    require(t,"no acceptance")
    day=datetime.strptime(t[1],"%Y%m%d%H%M%S").isoformat(sep=" ")
    require(signal["accepted"]<day<("2014" if signal["train"] else "2016"),"outside window")
    return day


def inspect(q,raw,a,form,proofs):
    info=dict(acc=a,form=form,url=SEC+str(q["cik"])+"/"+a+".txt",sha256=digest(raw))
    try:
        info["accepted"]=header(raw,q["cik"],a,form,q)
        if form=="8-K":
            info["result"]="event lead"
            return info
        if a in CONFLICT:
            return dict(info,result=CONFLICT[a])
        doc=rc.read_instance(raw,a,q["cik"],form)
        info.update(end=doc["end"],fy=doc["fy"],quarter=doc["fp"])
        p=proofs.get(a)
        amount=valid_amount(q,doc,p)
        require(statement(raw,p)==amount["usd"],"HTML disagreement")
        info.update(value=amount,result="corroborated")
    except (ValueError,ArithmeticError,rc.ET.ParseError,LookupError) as exc:
        info["result"]=str(exc)[:70]
    return info


EVENTS=ROOT/"evidence/ghost-events.json"


def originals(db):
    rows=[json.loads(x[0]) for x in db.execute("""select detail from forward_result
            where json_extract(detail,'$.reason')='first' order by id""")]
    require(len(rows)==len({q["cik"] for q in rows})==1574,"v12 cohort")
    return rows


def queue(db,indexes):
    rows=originals(db)
    missing={q["acc"]:q for q in rows if q["y"] is None}
    jobs=defaultdict(dict)
    for q in missing.values():
        if q["follow"]:
            jobs[q["cik"]][q["follow"]]="10-Q"
    for a,v in db.execute("select * from filing_lead"):
        q=missing[a]
        if not q["follow"]:
            for x in json.loads(v):
                if x["form"]=="10-Q" and 306<=x["days"]<=448:
                    jobs[q["cik"]][Path(x["key"]).stem]="10-Q"
    form={r["cik"]:r for r in filing_review.receipts()}
    leads=defaultdict(list)
    for name,receipt in cr.release()["study"]["indexes"].items():
        path=indexes/name
        require(cr.pop.xr.lab.recovery.sha(path)==receipt["sha256"],"index drift")
        with path.open(encoding="latin1") as f:
            for line in f:
                if "|8-K|" not in line:
                    continue
                c,_,_,day,key=line.strip().split("|")
                if int(c) in form:
                    delta=(date.fromisoformat(day)-date.fromisoformat(form[int(c)]["accepted"][:10])).days
                    if -24<=delta<=0:
                        leads[int(c)].append((delta,Path(key).stem))
    for cik,hits in leads.items():
        for _,a in sorted(hits,reverse=True)[:2]:
            jobs[cik][a]="8-K"
    return jobs


def resolve(q,docs):
    # No replacement using a fiscal change, multiple candidates or a corporate event.
    if q["status"] not in ("no matching quarter","unresolved cash flow"):
        return None
    reports=[d for d in docs if d["form"]=="10-Q" and d.get("quarter") not in ("Q2","Q3","Q4","FY")]
    if len(reports)!=1 or not reports[0].get("value"):
        return None
    d=reports[0]
    return dict(acc=d["acc"],accepted=d["accepted"],usd=d["value"]["usd"],y=int(d["value"]["usd"]>0))


def casebook(db,folder,indexes):
    jobs=queue(db,indexes)
    proofs=json.loads(STATEMENTS.read_bytes())
    events=json.loads(EVENTS.read_bytes())
    forms={r["cik"]:r for r in filing_review.receipts()}
    cases=[]
    for q in originals(db):
        if q["y"] is not None:
            continue
        c=q["cik"]
        docs=[inspect(q,(folder/(a+".txt")).read_bytes(),a,k,proofs) for a,k in sorted(jobs[c].items())]
        event=events.get(str(c))
        if event:
            doc=next(d for d in docs if d["acc"]==event["acc"])
            require(doc.get("result")=="event lead","event provenance "+event["acc"])
            event=dict(event,accepted=doc["accepted"],url=doc["url"])
            require(not event["eventDate"] or event["eventDate"]<=event["accepted"],"event timeline")
        result=resolve(q,docs)
        cases.append(dict(cik=c,signal=q["acc"],issuer=q["name"],accepted=q["accepted"],sector=q["sector"],
            train=q["train"],initial=q["status"],lead=q["indexClass"],filing=forms.get(c),event=event,
            docs=docs,outcome=result,tradeEligible=False,state="ANSWER" if result else "INVESTIGATE" if docs or event else "ABSTAIN"))
    require(len(cases)==461 and len(events)==sum(bool(q["event"]) for q in cases),"missing case")
    return cases


def reassess(rows,cases):
    recovered={q["signal"]:q["outcome"] for q in cases if q["outcome"]}
    updated=[dict(q,y=recovered[q["acc"]]["y"]) if q["acc"] in recovered else dict(q) for q in rows]
    train=[q for q in updated if q["train"] and q["cash"] is not None and q["y"] is not None]
    model=cr.tr.fit(train,2)
    model.update(n=len(train),positive=sum(r["y"] for r in train))
    old=cr.release()["study"]["model"]
    for r in updated:
        if not r["train"] and r["cash"] is not None:
            r["p"]=dict(forward=cr.tr.predict(model,r["values"]),frequency=model["positive"]/model["n"],
                        frozen=cr.tr.predict(old,r["values"]),priorFrequency=old["positive"]/old["n"])
    evaluation=[q for q in updated if "p" in q and q["y"] is not None]
    paired=[q for q in evaluation if q["acc"] not in recovered]
    require(len(paired)==377 and len(train)>=613,"denominator")
    diagnostics=cr.validate(evaluation)
    diagnostics["thresholds"]=[cr.matrix(evaluation,"forward",v) for v in (.5,old["positive"]/old["n"])]
    return dict(total=cr.rates(updated),model=model,original=cr.compare(paired),expanded=cr.compare(evaluation),
                diagnostics=diagnostics,missingDelta=cr.missing_bounds(updated),
                events=Counter(x["event"]["kind"] for x in cases if x["event"]),
                results=Counter(d["result"] for x in cases for d in x["docs"]),
                groups={k:dict(n=len(group),resolved=sum(bool(x["outcome"]) for x in group))
                        for k in sorted({x["lead"] for x in cases}) for group in [[x for x in cases if x["lead"]==k]]},
                recovered=len(recovered),observedTrain=cr.rates([q for q in updated if q["train"]]),
                observedTest=cr.rates([q for q in updated if not q["train"]]))


def release():
    payload=FILE.read_bytes()
    require(digest(payload)==PIN,"receipt changed")
    d=json.loads(zlib.decompress(base64.b64decode(json.loads(payload)["payload"])))
    require(d["base"]==cr.PIN and d["protocol"]==DESIGN==digest((ROOT/"docs/GHOST-DESIGN.md").read_bytes())
            and d["proofs"]==digest(STATEMENTS.read_bytes()) and d["events"]==digest(EVENTS.read_bytes())
            and d["tradeEligible"] is False,"research drift")
    return d


def verify(db):
    d=release()
    require(db.execute("pragma user_version").fetchone()[0]==13 and db.execute("pragma integrity_check").fetchone()[0]=="ok"
            and not db.execute("pragma foreign_key_check").fetchall(),"integrity")
    require(dict(db.execute("select * from policy_receipt"))["ghost"]==PIN,"receipt")
    require(cr.sha(cr.asof(db,"2015-12-31"))==cr.ROSTER,"feature drift")
    require(cr.sha([json.loads(r[0]) for r in db.execute("select detail from forward_result order by id")])==cr.release()["hashes"][0],"baseline drift")
    require(dict(db.execute("select cik,detail from ghost_case"))=={x["cik"]:canonical(x) for x in d["cases"]},"case drift")
    require([v for v, in db.execute("select detail from ghost_study")]==[canonical(d["stats"])],"study drift")
    require(tuple(db.execute("select count(*),sum(y),sum(y is null) from ghost_targets").fetchone())==(1574,241,433),"label reconciliation")
    print("v13 verified · 461 cases · 28 additions · 433 unknown · ABSTAIN")


def create(base,target,folder,indexes):
    d=release()
    with closing(cr.tr.open_base(base)) as src:
        cr.verify(src)
        if folder:
            require(indexes and casebook(src,folder,indexes)==d["cases"],"original evidence mismatch")
        require(reassess(originals(src),d["cases"])==d["stats"],"model drift")
        target.touch(exist_ok=False)
        try:
            with closing(sqlite3.connect(target)) as db:
                src.backup(db)
                db.executescript("""
                  BEGIN;
                  CREATE TABLE ghost_case(cik INTEGER PRIMARY KEY,detail TEXT NOT NULL) STRICT;
                  CREATE TABLE ghost_study(detail TEXT NOT NULL) STRICT;
                  CREATE VIEW ghost_targets AS
                    SELECT json_extract(f.detail,'$.cik') AS cik,json_extract(f.detail,'$.y') AS original,
                      coalesce(json_extract(f.detail,'$.y'),json_extract(g.detail,'$.outcome.y')) AS y,
                      json_extract(g.detail,'$.event.kind') AS corporate_event
                    FROM forward_result f LEFT JOIN ghost_case g ON g.cik=json_extract(f.detail,'$.cik')
                    WHERE json_extract(f.detail,'$.reason')='first';
                  CREATE VIEW ghost_documents AS SELECT c.cik,j.value AS receipt FROM ghost_case c,json_each(c.detail,'$.docs') j;
                  PRAGMA user_version=13;
                """)
                with db:
                    db.executemany("insert into ghost_case values(?,?)",[(q["cik"],canonical(q)) for q in d["cases"]])
                    db.execute("insert into ghost_study values(?)",(canonical(d["stats"]),))
                    db.execute("insert into policy_receipt values('ghost',?)",(PIN,))
                verify(db)
        except BaseException:
            target.unlink()
            raise


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("database",type=Path)
    group=ap.add_mutually_exclusive_group()
    group.add_argument("--create",type=Path)
    group.add_argument("--inventory",action="store_true")
    group.add_argument("--download",type=Path)
    ap.add_argument("--originals",type=Path)
    ap.add_argument("--indexes",type=Path)
    args=ap.parse_args()
    if args.inventory or args.download:
        import chronology_fetch as cf
        for q in release()["cases"]:
            for r in q["docs"]:
                name=r["acc"]+".txt"
                if args.inventory:
                    print(name,r["sha256"],r["url"])
                elif cf.obtain(args.download,name,r,cf.os.environ.get("SEC_CONTACT","")):
                    print("verified",name)
                    cf.time.sleep(1)
    elif args.create:
        create(args.database,args.create,args.originals,args.indexes)
    else:
        with closing(cr.tr.open_base(args.database)) as conn:
            verify(conn)
