"""Offline SEC duration reconciliation. No order interface."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
import json
import math
from pathlib import Path
import re
import sqlite3
import xml.etree.ElementTree as ET
import xray
from physical import canonical,digest,require

ROOT=xray.lab.ROOT
DESIGN="2fb2798b069255731604b1418cbe33fcb69df9f91e2a96446f0f1de5619e0f16"
PIN="142d2e9b6455403a34bb1c70e13cb81b5f9d1b9ec0046e519fc03b133eba26ed"
EVIDENCE=ROOT/"evidence/reconstruction.json"
XI="{http://www.xbrl.org/2003/instance}"
USD="http://www.xbrl.org/2003/iso4217"
FLOWS={v[0]:k for k,v in xray.TAGS.items() if v[1]=="USD" and not v[2]}
INSTANT={"Assets","LiabilitiesAndStockholdersEquity","Liabilities","StockholdersEquity",
         "TemporaryEquityCarryingAmount","MinorityInterest","StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
         "LongTermDebtCurrent","LongTermDebtAndCapitalLeaseObligationsCurrent","CapitalLeaseObligationsCurrent"}
PROVISIONAL="RECONSTRUCTED_PROVISIONAL"
DIRECT="DIRECTLY_REPORTED"
MISSING="INSUFFICIENT_EVIDENCE"
CONFLICT="CONFLICTING_EVIDENCE"
VERIFIED="RECONSTRUCTED_VERIFIED"


def read_instance(raw,acc,cik,form):
    header=raw[:20000].decode("latin1")
    def get(p):
        m=re.search(p,header)
        require(m is not None,"missing header")
        return m[1]
    require(get(r"ACCESSION NUMBER:\s*(\S+)")==acc and get(r"CONFORMED SUBMISSION TYPE:\s*(\S+)")==form,"identity")
    accepted=get(r"<ACCEPTANCE-DATETIME>(\d{14})")
    require(accepted<"2016","holdout")
    end=date.fromisoformat(get(r"CONFORMED PERIOD OF REPORT:\s*(\d{8})")).isoformat()
    parts=raw.split(b"<TYPE>EX-101.INS")
    require(len(parts)==2,"instance count")
    xml=parts[1].split(b"<XBRL>",1)[-1].split(b"</XBRL>",1)[0].strip()
    require(xml.startswith(b"<") and b"<!" + b"DOCTYPE" not in xml.upper() and b"<!ENTITY" not in xml.upper() and b"\x00" not in xml,"instance format")
    root=ET.fromstring(xml)
    require(root.tag==XI+"xbrl","instance root")
    units=set()
    for u in root.findall(XI+"unit"):
        if len(u)==1 and u[0].tag==XI+"measure" and (u[0].text or "").endswith(":USD"):
            pref=u[0].text.split(":")[0]
            matches=re.findall(rb'xmlns:'+re.escape(pref.encode())+rb"""\s*=\s*["']([^"']+)""",xml)
            if set(matches)=={USD.encode()}:
                units.add(u.get("id"))
    contexts={}
    for c in root.findall(XI+"context"):
        if c.find(".//"+XI+"segment") is not None or c.find(XI+"scenario") is not None:
            continue
        ident=c.find(XI+"entity/"+XI+"identifier")
        if ident is None or not (ident.text or "").isdigit() or int(ident.text)!=cik or ident.get("scheme","").rstrip("/")!="http://www.sec.gov/CIK":
            continue
        p=c.find(XI+"period")
        if p is None or (p.findtext(XI+"endDate") or p.findtext(XI+"instant"))!=end:
            continue
        require(c.get("id") not in contexts,"duplicate context")
        contexts[c.get("id")]=p.findtext(XI+"startDate")
    require(contexts,"no consolidated context")
    facts=defaultdict(list)
    dei=defaultdict(set)
    for node in root:
        ref=node.get("contextRef")
        if ref not in contexts or not node.text:
            continue
        ns,_,tag=node.tag.partition("}")
        if "/dei/" in ns:
            dei[tag].add(node.text.strip())
        if not re.fullmatch(r"\{https?://(?:fasb.org|xbrl.us)/us-gaap/\d{4}-\d\d-\d\d",ns) or node.get("unitRef") not in units:
            continue
        if tag not in FLOWS and tag not in INSTANT:
            continue
        start=contexts[ref]
        if (tag in FLOWS)!=bool(start):
            continue
        value=Decimal(node.text.strip())
        precision=node.get("decimals","")
        if not value.is_finite() or value!=int(value) or abs(value)>=2**53 or not re.fullmatch(r"INF|-?\d{1,2}",precision):
            continue
        facts[FLOWS.get(tag,tag)].append([start,int(value),precision,ref,ns[1:]])
    def one(k):
        vals=dei[k]
        return next(iter(vals)) if len(vals)==1 else None
    require(one("DocumentPeriodEndDate")==end and one("DocumentType")==form,"document metadata")
    require(one("AmendmentFlag") in ("false","0"),"amended or unknown")
    return dict(acc=acc,cik=cik,accepted=accepted,end=end,fp=one("DocumentFiscalPeriodFocus"),
                fy=one("DocumentFiscalYearFocus"),yearEnd=one("CurrentFiscalYearEndDate"),facts=dict(facts))


def source(folder,row):
    acc=row["accession"]
    p=folder/(acc+".txt")
    meta=dict(acc=acc,cik=row["cik"],url=f'https://www.sec.gov/Archives/edgar/data/{row["cik"]}/{acc}.txt')
    if acc=="0001096906-11-002202":
        meta["url"]=meta["url"].replace("/"+acc+".txt","/"+acc.replace("-","")+"/"+acc+".txt")
    if not p.exists():
        return dict(meta,error="missing document")
    raw=p.read_bytes()
    meta["sha256"]=digest(raw)
    try:
        result=read_instance(raw,acc,row["cik"],row["form"])
        require(abs((date.fromisoformat(result["end"])-date.fromisoformat(row["period"])).days)<=15,"rounded period drift")
        return {**meta,**result}
    except (ValueError,ET.ParseError,ArithmeticError,LookupError) as e:
        return dict(meta,error=str(e)[:90])


def pick(r,key,start):
    matches=[f for f in r["facts"].get(key,[]) if f[0]==start]
    if not matches:
        return None
    require(len({(f[1],f[2],f[4]) for f in matches})==1,"conflicting "+key)
    return matches[0]


def tolerance(f):
    return Decimal(0) if f[2]=="INF" else Decimal("0.5")*Decimal(10)**(-int(f[2]))


def derive(a,b,k,start):
    x,y=pick(a,k,start),pick(b,k,start)
    if not x or not y:
        return None
    require(x[4]==y[4],"taxonomy change")
    value=y[1]-x[1]
    err=tolerance(x)+tolerance(y)
    if abs(value)>=2**53:
        raise ValueError("unsafe amount")
    nextStart=date.fromordinal(date.fromisoformat(a["end"]).toordinal()+1).isoformat()
    direct=pick(b,k,nextStart)
    result=dict(prior=x[1],ytd=y[1],value=value,radius=str(err),start=nextStart,priorRef=x[3],ytdRef=y[3])
    if direct:
        result.update(direct=direct[1],delta=value-direct[1],agrees=abs(value-direct[1])<=err+tolerance(direct))
    return result


def reconcile(a,b,row,study):
    if a.get("error") or b.get("error"):
        return dict(status=MISSING,reason=a.get("error") or b.get("error"))
    try:
        require(a["cik"]==b["cik"] and a["accepted"]<b["accepted"]<"2016","identity or timing")
        require(a["fp"]=="Q1" and b["fp"]=="Q2" and a["fy"] and a["fy"]==b["fy"],"fiscal period")
        require(a["yearEnd"] and a["yearEnd"]==b["yearEnd"],"fiscal calendar")
        ends=[date.fromisoformat(r["end"]) for r in (a,b)]
        require(77<=(ends[1]-ends[0]).days<=105,"quarter length")
        starts=[{f[0] for f in r["facts"].get("cfo",[]) if 77<=(ends[0]-date.fromisoformat(f[0])).days+1<=105} for r in (a,b)]
        require(starts[0]==starts[1] and len(starts[0])==1,"incompatible fiscal start")
        start=next(iter(starts[0]))
        result=derive(a,b,"cfo",start)
        require(result and result["prior"]==row["cfo"] and result["ytd"]==row["ytd"],"v7 amount disagreement")
        flows={}
        conflicts=[]
        for k in sorted(set(a["facts"])&set(b["facts"])&set(FLOWS.values())-{"cfo"}):
            try:
                v=derive(a,b,k,start)
                if v:
                    flows[k]=v
            except ValueError:
                conflicts.append(k)
        status,reason=PROVISIONAL,"scope and revisions pending review"
        if result.get("agrees") is False or (study["nextCfo"] is not None and result.get("direct")!=study["nextCfo"]):
            status,reason=CONFLICT,"direct amount disagreement"
        elif abs(result["value"])<=Decimal(result["radius"]):
            status,reason="REJECTED","sign unresolved at reported precision"
        return dict(status=status,reason=reason,fiscalStart=start,cfo=result,flows=flows,excluded=conflicts)
    except ValueError as e:
        return dict(status=CONFLICT,reason=str(e))


def calculate(db,docs):
    signals=xray.release()["signals"]
    rows=[]
    for s in signals:
        a,b=s["acc"],s["follow"]
        r=db.execute("""select a.fp,q.cfo,f.cfo_ytd ytd,t.sic,t.period,
          cast(json_extract(a.facts,'$."assets:0"[0][0]') as integer) size
          from submission t join xray_report a using(accession) join xray_quarter q using(accession)
          left join xray_quarter f on f.accession=? where t.accession=?""",(b,a)).fetchone()
        candidate=r["fp"]=="Q1" and r["ytd"] is not None
        out=dict(status=MISSING,reason="no eligible follow-up" if not b else "no eligible Q1 pair")
        if candidate:
            out=reconcile(docs[a],docs[b],r,s)
        row=dict(s,assets=r["size"],sector=str(r["sic"])[:2],candidate=candidate and s["nextCfo"] is None)
        if "cfo" in out:
            out["calc"]=out.pop("cfo")
        row.update(out)
        if s["nextCfo"] is not None:
            row.update(check=out["status"],status=DIRECT)
        row["E"]=s["positive"]
        row["F"]=row["E"]
        row["G"]=row["F"] if row["status"]!=PROVISIONAL else row["calc"]["value"]>0
        rows.append(row)
    return rows


def div(a,b):
    return round(a/b,6) if b else None


def evaluate(rows,key):
    observed=[s for s in rows if s[key] is not None]
    tp,fp,fn,tn=[sum(s["covered"]==c and s[key]==v for s in observed)
                 for c,v in [(True,True),(True,False),(False,True),(False,False)]]
    recall,spec=div(tp,tp+fn),div(tn,tn+fp)
    arms=[xray.lab.recovery.rate([dict(s,positive=s[key]) for s in rows if s["covered"]==arm]) for arm in (True,False)]
    return dict(n=len(rows),seen=len(observed),matrix=[tp,fp,fn,tn],precision=div(tp,tp+fp),recall=recall,
                specificity=spec,balanced=div(recall+spec,2) if recall is not None and spec is not None else None,
                mcc=div(tp*tn-fp*fn,math.sqrt((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn))),arms=arms)


def study(rows,key):
    train=[s for s in rows if s["end"]<"2014"]
    test=[s for s in rows if s["end"]>="2014"]
    def rate(a):
        v=[int(s[key]) for s in a if s[key] is not None]
        return sum(v)/len(v) if v else None
    result={}
    for feature in (None,"sector","covered"):
        loss=[]
        for r in test:
            if r[key] is None:
                continue
            p=rate([x for x in train if not feature or x[feature]==r[feature]])
            if p is None and feature=="sector":
                p=rate(train)
            if p is None:
                loss=[]
                break
            loss.append((p-int(r[key]))**2)
        result[feature or "unconditional"]=div(sum(loss),len(loss))
    return dict(early=evaluate(train,key),later=evaluate(test,key),brier=result)


def ids(db):
    return [v for pair in db.execute("""select s.accession,s.follow from xray_signal s
      join xray_report a on a.accession=s.accession join xray_quarter b on b.accession=s.follow
      where a.fp='Q1' and b.cfo_ytd is not null order by s.cik""") for v in pair]


def load_doc(db,folder,acc):
    row=db.execute("select * from submission where accession=?",(acc,)).fetchone()
    return source(folder,row)


def balances(doc):
    if doc.get("error"):
        return doc["error"]
    try:
        a=pick(doc,"Assets",None)
        b=pick(doc,"LiabilitiesAndStockholdersEquity",None)
        if not a or not b:
            return "original totals unavailable"
        if a[1]==b[1]:
            return "original totals agree, investigate extraction"
        if abs(a[1]-b[1])<=tolerance(a)+tolerance(b):
            return "within rounding envelope"
        for key in ("TemporaryEquityCarryingAmount","MinorityInterest"):
            v=pick(doc,key,None)
            if v and abs(a[1]-b[1])==abs(v[1]):
                return key+" matches gap, inspect scope"
        return "unequal original totals"
    except ValueError:
        return "ambiguous original facts"


def audit_debt(folder,prior,doc):
    import html
    p=folder/(prior["acc"]+".txt")
    if not p.exists():
        return dict(prior,screen="source missing")
    raw=p.read_bytes()
    sha=digest(raw)
    require(sha==prior.get("sha256",sha),"debt receipt")
    body=" ".join(html.unescape(re.sub("<[^>]*>"," ",raw.split(b"</DOCUMENT>",1)[0].decode("latin1"))).split())
    r=dict(prior,sha256=sha)
    if "anchor" in r:
        require(r["anchor"] in body,"anchor mismatch")
        r["screen"]="original line rechecked, external adjudication pending"
    elif r["status"]!="Pending":
        r["screen"]="mixed obligation withheld"
    elif "Current maturities of long-term debt 5,606,432 473,826" in body and "Total long-term debt 6,654,543 6,050,884 Less current maturities 5,606,432" in body:
        r.update(screen="separate line and schedule reconcile",candidateUSD=5606432)
    elif "Equipment financing facility" in body and any(x in body for x in ["Total debt 11,061 14,677 Less current portion (2,384","Total debt 8,677 11,061 Less current portion (3,507"]):
        r.update(screen="term loan and equipment facility, review discounts",
                 candidateUSD=2384000 if "Total debt 11,061 14,677 Less current portion (2,384" in body else 3507000)
    elif re.search(r"(?:capital lease|capitalized lease).{0,280}(?:less:? current|current maturities)",body,re.I):
        r["screen"]="possible mixed leases"
    elif re.search(r"current (?:portion|maturities) of long.term debt (?:\(See Note 8\) )?\$? ?[—-] ",body,re.I):
        r["screen"]="dash or missing value, no zero imputed"
    elif re.search(r"current (?:portion|maturities) of long.term debt|less:? current (portion|maturities)",body,re.I):
        r["screen"]="maturity language requires scope review"
    else:
        r["screen"]="no decisive standard line identified"
    r["sourceState"]=doc.get("error","parsed")
    return r


def summarize(db,docs,debt):
    d=xray.release()
    rows=calculate(db,docs)
    flags=[dict(r,review=balances(docs[r["acc"]])) for r in d["exceptions"]+d["previous"]]
    reviews=[audit_debt(debt,r,docs[r["acc"]]) for r in d["reviews"]]
    controls=[(k,v) for s in rows for k,v in [("cfo",s.get("calc",{})),*s.get("flows",{}).items()] if "direct" in v]
    def errors(pairs):
        return dict(n=len(pairs),exact=sum(v["delta"]==0 for k,v in pairs),within=sum(v["agrees"] for k,v in pairs),
                    reversal=sum(v["value"]*v["direct"]<0 for k,v in pairs),
                    meanAbsolute=div(sum(abs(v["delta"]) for k,v in pairs),len(pairs)),
                    medianRelative=median([abs(v["delta"]/v["direct"]) for k,v in pairs if v["direct"]]))
    def median(values):
        import statistics
        return statistics.median(values) if values else None
    groups=defaultdict(list)
    for s in rows:
        size=s["assets"]
        groups["size:unknown" if size is None else "size:<100m" if size<100000000 else "size:>=100m"].append(s)
        groups["sic:"+s["sector"]].append(s)
        groups["year:"+s["end"][:4]].append(s)
    coverage={g:[len(v),sum(s["E"] is not None for s in v),sum(s["G"] is not None for s in v)] for g,v in groups.items()}
    counts=Counter(s["status"] for s in rows if s["candidate"])
    require(len(rows)==443 and sum(counts.values())==375,"universe")
    return dict(design=DESIGN,base=xray.PIN,tradeEligible=False,state="ABSTAIN",counts=counts,coverage=coverage,
                studies={k:study(rows,k) for k in "EFG"},flags=flags,reviews=reviews,
                controls={k:errors([v for v in controls if k=="all" or v[0]==k]) for k in ["all","cfo",*sorted({v[0] for v in controls}-{"cfo"})]},
                rows=rows)


def release():
    import base64,zlib
    raw=EVIDENCE.read_bytes()
    require(digest(raw)==PIN and digest((ROOT/"docs/RECONSTRUCTION-PROTOCOL.md").read_bytes())==DESIGN,"reconstruction receipt")
    data=json.loads(zlib.decompress(base64.b64decode(json.loads(raw)["payload"])))
    require(data["base"]==xray.PIN and data["design"]==DESIGN and data["tradeEligible"] is False,"lineage")
    return data


def preview(data,docs):
    result={k:v for k,v in data.items() if k!="rows"}
    result["rows"]=[]
    for row in data["rows"]:
        item={k:v for k,v in row.items() if k not in ("flows","excluded")}
        for field in ("acc","follow"):
            if row[field] in docs:
                doc=docs[row[field]]
                item[field+"Time"]=doc.get("accepted")
                item[field+"End"]=doc.get("end")
        result["rows"].append(item)
    result["documents"]=digest(canonical(docs).encode())
    result["ledger"]=digest(canonical(data).encode())
    return result


def verify(db):
    require(db.execute("pragma integrity_check").fetchall()==[("ok",)] and
            not db.execute("pragma foreign_key_check").fetchall(),"database integrity")
    require(db.execute("pragma user_version").fetchone()==(8,),"database version")
    require(dict(db.execute("select * from policy_receipt"))["reconstruction"]==PIN,"version pin")
    docs={a:json.loads(doc) for a,doc in db.execute("select accession,doc from original_instance")}
    require(digest(canonical(docs).encode())==release()["documents"],"source receipts")
    data=json.loads(db.execute("select payload from reconstruction_study").fetchone()[0])
    require(digest(canonical(data).encode())==release()["ledger"],"ledger drift")
    actual=dict(db.execute("select accession,detail from reconstruction_review"))
    require(db.execute("select count(*) from reconstruction_review where status!=json_extract(detail,'$.status') or follow is not json_extract(detail,'$.follow')").fetchone()[0]==0,"review columns")
    require(actual=={s["acc"]:canonical(s) for s in data["rows"]},"review drift")
    check_math(db, data)


def check_math(db, data):
    # Reperform subtraction using raw XBRL context values, independently of derive().
    q="""WITH vals AS (
        SELECT accession, f.key k, json_extract(x.value,'$[0]') start,
               json_extract(x.value,'$[1]') amount,json_extract(x.value,'$[3]') ref
        FROM original_instance,json_each(doc,'$.facts') f,json_each(f.value) x
        ), calc AS (
        SELECT r.accession, r.follow, j.key k,j.value v FROM reconstruction_review r,
             json_each(json_set(coalesce(json_extract(detail,'$.flows'),'{}'),'$.cfo',json_extract(detail,'$.calc'))) j
        WHERE json_type(detail,'$.calc')='object')
        SELECT count(*),sum(a.amount IS NULL OR b.amount IS NULL OR b.start!=a.start OR
          b.amount-a.amount!=json_extract(c.v,'$.value') OR a.amount!=json_extract(c.v,'$.prior') OR
          b.amount!=json_extract(c.v,'$.ytd'))
        FROM calc c LEFT JOIN vals a ON a.accession=c.accession AND a.k=c.k AND a.ref=json_extract(c.v,'$.priorRef')
        LEFT JOIN vals b ON b.accession=c.follow AND b.k=c.k AND b.ref=json_extract(c.v,'$.ytdRef')"""
    n,errors=db.execute(q).fetchone()
    require(n==sum(len(s.get("flows",{}))+int("calc" in s) for s in data["rows"]) and errors==0,"SQL replication")
    print(n,"subtractions independently matched")


def create(base,target,docs,data):
    require(preview(data,docs)==release(),"evidence drift")
    with closing(sqlite3.connect(base.resolve().as_uri()+"?mode=ro",uri=True)) as src:
        require(src.execute("pragma user_version").fetchone()==(7,) and
                dict(src.execute("select * from policy_receipt"))["xray"]==xray.PIN,"expected v7")
        target.touch(exist_ok=False)
        try:
            with closing(sqlite3.connect(target)) as db:
                src.backup(db)
                db.executescript("""
                PRAGMA foreign_keys=ON;
                BEGIN;
                CREATE TABLE original_instance(accession TEXT PRIMARY KEY REFERENCES submission,doc TEXT) STRICT;
                CREATE TABLE reconstruction_review(accession TEXT PRIMARY KEY REFERENCES submission,follow TEXT REFERENCES submission,
                   status TEXT,detail TEXT) STRICT;
                CREATE TABLE reconstruction_study(payload TEXT) STRICT;
                CREATE VIEW filing_revisions AS SELECT s.accession,r.accession amendment,r.accepted
                   FROM submission s JOIN submission r ON s.cik=r.cik AND s.period=r.period
                   AND r.form=s.form||'/A' AND r.accepted>s.accepted;
                CREATE VIEW flow_candidates AS SELECT accession,follow,f.key concept,
                   json_extract(f.value,'$.value') amount,json_extract(f.value,'$.radius') uncertainty,
                   json_extract(f.value,'$.direct') direct,json_extract(f.value,'$.agrees') consistent
                   FROM reconstruction_review,json_each(json_set(coalesce(json_extract(detail,'$.flows'),'{}'),
                   '$.cfo',json_extract(detail,'$.calc'))) f WHERE f.type='object';
                CREATE VIEW outcome_history AS SELECT accession,follow,status,json_extract(detail,'$.covered') prediction,
                   json_extract(detail,'$.E') direct,json_extract(detail,'$.F') verified,json_extract(detail,'$.G') sensitivity
                   FROM reconstruction_review;
                CREATE VIEW quarterly_trajectory AS
                  WITH amounts AS (
                    SELECT s.cik,s.period,s.accepted,r.accession,r.follow,r.status,q.cfo prior,
                     json_extract(r.detail,'$.nextCfo') reported,
                     CASE WHEN r.status='RECONSTRUCTED_PROVISIONAL' THEN json_extract(r.detail,'$.calc.value') END estimate
                    FROM reconstruction_review r JOIN submission s USING(accession)
                    JOIN xray_quarter q USING(accession))
                  SELECT *,reported-prior reported_change,estimate-prior provisional_change FROM amounts;
                CREATE VIEW economic_value_gate AS
                  SELECT accession,follow,'ABSTAIN' state,'No verified security, executable price and terminal proceeds chain' reason
                  FROM reconstruction_review;
                PRAGMA user_version=8;
                """)
                with db:
                    db.executemany("insert into original_instance values(?,?)",[(a,canonical(doc)) for a,doc in docs.items()])
                    db.executemany("insert into reconstruction_review values(?,?,?,?)",[(s["acc"],s["follow"],s["status"],canonical(s)) for s in data["rows"]])
                    db.execute("insert into reconstruction_study values(?)",(canonical(data),))
                    db.executemany("insert into policy_receipt values(?,?)",[("reconstruction",PIN),("reconstruction_design",DESIGN)])
                verify(db)
        except BaseException:
            target.unlink()
            raise


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("database",type=Path)
    ap.add_argument("--sources",type=Path)
    ap.add_argument("--create",type=Path)
    args=ap.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri()+"?mode=ro",uri=True)) as conn:
        if args.create:
            require(args.sources is not None,"supply raw filings")
            conn.row_factory=sqlite3.Row
            prior=xray.release()
            keys=set(ids(conn))|{r["acc"] for k in ("exceptions","previous","reviews") for r in prior[k]}
            docs={a:load_doc(conn,args.sources,a) for a in sorted(keys)}
            create(args.database,args.create,docs,summarize(conn,docs,args.sources))
        else:
            verify(conn)
