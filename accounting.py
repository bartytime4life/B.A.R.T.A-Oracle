"""Offline v9 proof ledger. No promotion, network or brokerage interfaces."""
import argparse
import base64
from collections import Counter
from contextlib import closing
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
import xml.etree.ElementTree as ET
import zlib
import reconstruct as rc
from physical import canonical,digest,require

DESIGN="bd1eb8125bc24330ca99f637dcff78b614608bc2fb80bf4fc695c950bd512915"
PIN="5d236f050e4a0648d3398b1cc210ae478ec24710c487a3bed8560943833a5291"
FILE=rc.ROOT/"evidence/accounting.json"
CFO="NetCashProvidedByUsedInOperatingActivities"
YEARS=(2009,2011,2012,2013,2014)
EXACT="EXACT_EQUIVALENCE"
LIMITED="CONDITIONAL_EQUIVALENCE"


def fingerprint(folder,year):
    require(year in YEARS,"unregistered version")
    host="xbrl.us" if year==2009 else "xbrl.fasb.org"
    base=f"https://{host}/us-gaap/{year}/elts/"
    files=[f"us-gaap-{year}-01-31.xsd",f"us-gaap-doc-{year}-01-31.xml"]
    receipt={}
    definitions={}
    elements={}
    tags={v[0] for v in rc.xray.TAGS.values()}
    for name in files:
        raw=(folder/name).read_bytes()
        receipt[base+name]=digest(raw)
        require(b"<!DOCTYPE" not in raw.upper() and b"<!ENTITY" not in raw.upper(),"unsafe schema")
        tree=ET.fromstring(raw)
        if name.endswith("xsd"):
            ns=tree.get("targetNamespace")
            require(ns==f"http://{'xbrl.us' if year==2009 else 'fasb.org'}/us-gaap/{year}-01-31","unexpected namespace")
            for node in tree.findall("{http://www.w3.org/2001/XMLSchema}element"):
                tag=node.get("name")
                if tag in tags:
                    require(tag not in elements,"duplicate concept")
                    elements[tag]={k.split('}')[-1]:v for k,v in node.attrib.items() if k.split('}')[-1] in
                                   ("type","substitutionGroup","periodType","balance","abstract","nillable")}
        else:
            for n in tree.iter("{http://www.xbrl.org/2003/linkbase}label"):
                if n.get("{http://www.w3.org/1999/xlink}role")!="http://www.xbrl.org/2003/role/documentation":
                    continue
                tag=n.get("{http://www.w3.org/1999/xlink}label","").removeprefix("lab_")
                if tag in tags:
                    text=" ".join("".join(n.itertext()).split())
                    require(tag not in definitions or definitions[tag]==text,"multiple definitions")
                    definitions[tag]=text
    require(CFO in elements and CFO in definitions,"missing CFO")
    c=definitions[CFO].lower()
    return dict(namespace=ns,files=receipt,year=year,scope=all(w in c for w in
                ("operating activities","discontinued operations","investing","financing")),
                concepts={k:dict(attrs=v,definition=digest(definitions[k].encode()) if k in definitions else None)
                          for k,v in elements.items()})


def classify(a,b,tag=CFO):
    if not a or not b:
        return "UNKNOWN"
    x,y=a["concepts"].get(tag),b["concepts"].get(tag)
    if not x or not y or not x["definition"] or not y["definition"]:
        return "UNKNOWN"
    if x["attrs"]!=y["attrs"]:
        return "INCOMPATIBLE"
    if x["definition"]==y["definition"]:
        return EXACT
    if tag==CFO and a["scope"] and b["scope"]:
        return LIMITED
    return "UNKNOWN"


def corroborate(entries,value):
    hits=[]
    for e in entries:
        for unit in ([e["scale"]] if e["scale"] else [1,1000,1000000]):
            if Decimal(e["value"])*unit==value:
                hits.append(dict(e,multiplier=unit))
    if len(hits)!=1:
        return dict(state="multiple" if hits else "unmatched")
    return dict(state="explicit" if hits[0]["scale"] and len(entries)==1 else "lead",**hits[0])


def bridge(s,a,b,registry):
    start={t[0] for t in a["facts"]["cfo"] if t[1]==s["cfo"]}
    require(len(start)==1,"ambiguous Q1")
    start=next(iter(start))
    one,two=rc.pick(a,"cfo",start),rc.pick(b,"cfo",start)
    require(one and two,"missing fiscal start")
    left,right=one[4],two[4]
    status=classify(registry.get(left),registry.get(right))
    result=dict(pair=left[-10:-6]+" → "+right[-10:-6],mapping=status)
    if status not in (EXACT,LIMITED):
        return result
    # Apply the frozen fiscal checks to a temporary CFO-only alignment.
    # Never edit the input or align unrelated concepts.
    aligned=dict(b,facts={"cfo":[[*t[:4],left if t[4]==right else t[4]] for t in b["facts"]["cfo"]]})
    require(all(t[4]==right for t in b["facts"]["cfo"]),"mixed namespaces")
    check=rc.reconcile(a,aligned,dict(cfo=s["cfo"],ytd=s["rawYtd"]),s)
    result["check"]=check["status"]
    if check["status"]==rc.PROVISIONAL:
        result["calc"]=check["cfo"]
    return result


def disagreements(s,a,b):
    out=[]
    for key,v in s.get("flows",{}).items():
        if v.get("agrees") is not False:
            continue
        prior=rc.pick(a,key,s["fiscalStart"])
        ytd=rc.pick(b,key,s["fiscalStart"])
        direct=rc.pick(b,key,v["start"])
        require((prior[1],ytd[1],direct[1])==(v["prior"],v["ytd"],v["direct"]),"line mismatch")
        radius=sum(rc.tolerance(x) for x in (prior,ytd,direct))
        implied=ytd[1]-direct[1]
        require(implied-prior[1]==v["delta"] and abs(v["delta"])>radius,"delta mismatch")
        scale=max(abs(ytd[1]),abs(direct[1]),abs(prior[1]),1)
        out.append(dict(acc=s["acc"],follow=s["follow"],cik=s["cik"],name=s["name"],key=key,
                        implied=implied,delta=v["delta"],original=v["prior"],ytd=v["ytd"],direct=v["direct"],
                        directRef=direct[3],priorRef=prior[3],ytdRef=ytd[3],radius=str(radius),
                        relative=round(abs(v["delta"])/scale,8),state="INVESTIGATE"))
    return out


def compute(db,folder,cache):
    registry={t["namespace"]:t for t in (fingerprint(folder,y) for y in YEARS)}
    docs={a:json.loads(s) for a,s in db.execute("select accession,doc from original_instance")}
    old=json.loads(db.execute("select payload from reconstruction_study").fetchone()[0])
    require(digest(canonical(docs).encode())==rc.release()["documents"] and
            digest(canonical(old).encode())==rc.release()["ledger"],"base drift")
    html={a:json.loads((cache/a).read_bytes()) for a in docs}
    require(all(html[a]["sha256"]==r["sha256"] for a,r in docs.items()),"HTML lineage")
    rows=[]
    flags=[]
    for s in old["rows"]:
        a,b=docs.get(s["acc"]),docs.get(s["follow"])
        x={k:s[k] for k in ("name","acc","follow","end","accepted","sector","cik","covered","G","cfo","reason","candidate","nextCfo")}
        x.update(state="ABSTAIN",strict=s["G"],conditional=s["G"])
        if a and b:
            x["rawYtd"]=db.execute("select cfo_ytd from xray_quarter where accession=?",(s["follow"],)).fetchone()[0]
            flags.extend(disagreements(s,a,b))
            x["alerts"]=sorted(set(html[s["acc"]]["alerts"]+html[s["follow"]]["alerts"]))
            x["first"]=corroborate(html[s["acc"]]["cash"],s["cfo"])
            x["second"]=corroborate(html[s["follow"]]["cash"],x["rawYtd"])
            if s.get("calc"):
                x.update(calc=s["calc"],mapping="SAME_VERSION")
            if s["reason"]=="taxonomy change":
                x.update(bridge(x,a,b,registry))
                if "calc" in x and s["candidate"]:
                    x["conditional"]=x["calc"]["value"]>0
                    if x["mapping"]==EXACT:
                        x["strict"]=x["conditional"]
            if "calc" in x:
                x.update(fiscalStart=rc.pick(a,"cfo",next(t[0] for t in a["facts"]["cfo"] if t[3]==x["calc"]["priorRef"]))[0],
                         end1=a["end"],end2=b["end"],time1=a["accepted"],time2=b["accepted"])
        rows.append(x)
    debt=[dict(r,locations=html[r["acc"]]["debt"]) for r in old["reviews"]]
    return dict(base=rc.PIN,protocol=DESIGN,registry=registry,rows=rows,disagreements=flags,debt=debt,
                studies={k:rc.study(rows,k) for k in ["G","strict","conditional"]},tradeEligible=False,
                htmlHash=digest(canonical(html).encode()),state="ABSTAIN"),html


def explain(flag):
    # Q2 filing, table 14 (one-based HTML), U.S. Pipe discontinued segment.
    # Signed USD in tenths of millions, presented YTD and three months.
    segment={"sales":(1970,1009),"cost":(1979,1008),"gross":(-9,1),
             "opex":(107,29),"operating":(-116,-28),"tax":(-221,-186)}
    if flag["follow"]=="0001350593-12-000033" and flag["key"] in segment:
        y,q=segment[flag["key"]]
        require((q-y)*100000==flag["delta"],"discontinued reconciliation")
        return dict(state="SCOPE_TIE",table=14,segmentYtd=y*100000,segmentQ2=q*100000)
    if flag["original"]*flag["implied"]<0:
        return dict(state="SIGN_REVIEW")
    return dict(state="INVESTIGATE")


def summarize(data):
    return {**data,"disagreements":[{**f,**explain(f)} for f in data["disagreements"]]}


def release():
    raw=FILE.read_bytes()
    require(digest(raw)==PIN and digest((rc.ROOT/"docs/PROOF-DESIGN.md").read_bytes())==DESIGN,"accounting receipts")
    result=json.loads(zlib.decompress(base64.b64decode(json.loads(raw)["payload"])))
    require(result["tradeEligible"] is False and result["base"]==rc.PIN and result["protocol"]==DESIGN,"chain")
    return result


def verify(db):
    require(db.execute("pragma user_version").fetchone()==(9,) and
            db.execute("pragma integrity_check").fetchall()==[("ok",)] and
            not db.execute("pragma foreign_key_check").fetchall(),"v9 integrity")
    d=release()
    require(dict(db.execute("select * from policy_receipt"))["proof"]==PIN,"pin")
    for t,key,idfield in [("taxonomy_registry","registry","namespace"),("proof","rows","acc"),
                          ("line_review","disagreements",None),("debt_review","debt","acc")]:
        records=d[key].values() if key=="registry" else d[key]
        expected={v[idfield] if idfield else v["acc"]+"/"+v["key"]:canonical(v) for v in records}
        require(expected==dict(db.execute("select * from "+t)),t)
    html={k:json.loads(v) for k,v in db.execute("select * from html_review")}
    require(digest(canonical(html).encode())==d["htmlHash"],"rendered receipts")
    require(db.execute("select count(*) from proof_math where amount!=ytd-prior or amount is null").fetchone()==(0,),"arithmetic")
    require(db.execute("select count(*) from proof_math").fetchone()==(331,),"proof count")
    require(db.execute("select count(*) from line_review where json_extract(detail,'$.delta')!=json_extract(detail,'$.ytd')-json_extract(detail,'$.direct')-json_extract(detail,'$.original')").fetchone()==(0,),"disagreements")
    print("v9 verified",PIN)


def create(base,target,data,html):
    require(data==release() and digest(canonical(html).encode())==data["htmlHash"],"rebuild drift")
    with closing(sqlite3.connect(base.resolve().as_uri()+"?mode=ro",uri=True)) as source:
        rc.verify(source)
        target.touch(exist_ok=False)
        try:
            with closing(sqlite3.connect(target)) as db:
                source.backup(db)
                db.executescript("""
                PRAGMA foreign_keys=ON;
                BEGIN;
                CREATE TABLE taxonomy_registry(namespace TEXT PRIMARY KEY,detail TEXT) STRICT;
                CREATE TABLE proof(accession TEXT PRIMARY KEY REFERENCES submission,detail TEXT) STRICT;
                CREATE TABLE html_review(accession TEXT PRIMARY KEY REFERENCES submission,detail TEXT) STRICT;
                CREATE TABLE line_review(id TEXT PRIMARY KEY,detail TEXT) STRICT;
                CREATE TABLE debt_review(accession TEXT PRIMARY KEY REFERENCES submission,detail TEXT) STRICT;
                CREATE VIEW proof_math AS SELECT accession,json_extract(detail,'$.follow') follow,
                    json_extract(detail,'$.mapping') mapping,json_extract(detail,'$.calc.prior') prior,
                    json_extract(detail,'$.calc.ytd') ytd,json_extract(detail,'$.calc.value') amount,
                    json_extract(detail,'$.calc.radius') radius FROM proof WHERE json_type(detail,'$.calc')='object';
                CREATE VIEW accounting_trajectory AS SELECT m.*,amount-prior AS change_usd,
                    CASE WHEN amount>0 THEN 'positive' WHEN amount<0 THEN 'negative' ELSE 'zero' END AS direction
                    FROM proof_math m;
                CREATE VIEW registry_concept AS SELECT namespace,f.key concept,f.value properties
                    FROM taxonomy_registry,json_each(detail,'$.concepts') f;
                CREATE VIEW false_alarm_review AS SELECT p.accession,t.cik,
                    json_extract(p.detail,'$.covered') predicted_recovery,
                    json_extract(p.detail,'$.conditional') diagnostic_recovery
                    FROM proof p JOIN submission t USING(accession)
                    WHERE json_extract(p.detail,'$.conditional')!=json_extract(p.detail,'$.covered');
                PRAGMA user_version=9;
                """)
                with db:
                    for t,values in [("taxonomy_registry",data["registry"].items()),("html_review",html.items()),
                                ("proof",[(s["acc"],s) for s in data["rows"]]),
                                ("debt_review",[(s["acc"],s) for s in data["debt"]]),
                                ("line_review",[(s["acc"]+"/"+s["key"],s) for s in data["disagreements"]])]:
                        db.executemany("insert into "+t+" values(?,?)",((k,canonical(v)) for k,v in values))
                    db.execute("insert into policy_receipt values('proof',?)",(PIN,))
                verify(db)
        except BaseException:
            target.unlink()
            raise


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("database",type=Path)
    for key in ("create","taxonomy","cache"):
        ap.add_argument("--"+key,type=Path)
    args=ap.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        if args.create:
            require(args.taxonomy and args.cache,"need taxonomy and cache")
            d,h=compute(db,args.taxonomy,args.cache)
            create(args.database,args.create,summarize(d),h)
        else:
            verify(db)
