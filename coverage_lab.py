"""Phase 8. Reconstruct SEC filing coverage and research attrition offline."""
import argparse
import csv
import io
import json
import sqlite3
import zipfile
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path

import recovery
from physical import canonical, digest, require

ROOT=Path(__file__).resolve().parent
DESIGN="94382bbb59219f701c512a536364a82c789ef68d4ca8c0fc9f0660a1b611babc"
FILE=ROOT/"evidence/coverage.json"
PIN="b8a4c602e328d8d5361cc88690690cfd279db17d28a36410a1d8006300b88fbf"
KEYS=[f"{year}q{q}" for year in range(2011,2016) for q in range(1,5)]
CONCEPTS={
    "cfo":("NetCashProvidedByUsedInOperatingActivities",4,"Primary operating cash flow"),
    "due":("LongTermDebtCurrent",0,"Primary current long-term debt"),
    "issued":("ProceedsFromIssuanceOfLongTermDebt",4,"Primary gross proceeds"),
    "paid":("RepaymentsOfLongTermDebt",4,"Primary principal repayment"),
    "continuing":("NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",4,"Narrower scope, sensitivity only"),
    "combined":("LongTermDebtAndCapitalLeaseObligationsCurrent",0,"Includes leases, review only"),
    "short":("ShortTermBorrowings",0,"Different instrument scope, review only"),
    "allDue":("DebtCurrent",0,"Broader scope, review only"),
    "totalDebt":("LongTermDebt",0,"No maturity split, review only"),
    "noncurrent":("LongTermDebtNoncurrent",0,"Residual long-term portion, review only"),
    "cash":("CashAndCashEquivalentsAtCarryingValue",0,"No proof of accessible liquidity"),
    "assets":("Assets",0,"Reported assets"),
    "balance":("LiabilitiesAndStockholdersEquity",0,"Reported balance sheet counterpart"),
    "revenue":("Revenues",4,"Do not substitute net sales automatically"),
    "income":("NetIncomeLoss",4,"Net income, not operating cash"),
    "capex":("PaymentsToAcquirePropertyPlantAndEquipment",4,"Capital spending, not debt repayment"),
    "interest":("InterestExpense",4,"Expense, not cash paid"),
    "dividends":("PaymentsOfDividends",4,"Company total, not per share"),
    "buybacks":("PaymentsForRepurchaseOfCommonStock",4,"Common stock only"),
}
BASE="https://www.sec.gov/files/dera/data/financial-statement-data-sets/"
FORMS=("10-K","10-Q","10-K/A","10-Q/A")


def extract(folder,key):
    require(key in KEYS,"Outside archive")
    path=folder/(key+".zip")
    docs={}
    facts=defaultdict(set)
    lookup={v[0].encode():(k,str(v[1]).encode()) for k,v in CONCEPTS.items()}
    with zipfile.ZipFile(path) as z:
        with z.open("sub.txt") as src:
            for r in csv.DictReader(io.TextIOWrapper(src,encoding="latin1"),delimiter="\t"):
                if r["form"] not in FORMS or r["countryba"]!="US" or not r["sic"].isdigit() or not 1000<=int(r["sic"])<6000:
                    continue
                if not r["period"] or not ("2010"<=r["period"]<=r["filed"]<"2016") or not r["accepted"]<"2016":
                    continue
                acc=r["adsh"]
                require(acc not in docs and r["accepted"],"Filing metadata")
                docs[acc]=dict(cik=int(r["cik"]),name=r["name"],sic=int(r["sic"]),form=r["form"],
                               end=date.fromisoformat(r["period"]).isoformat(),filed=r["filed"],accepted=r["accepted"],
                               acc=acc,key=key,values={},conflicts=[])
        annual={k.encode():v["end"].replace("-","").encode() for k,v in docs.items() if v["form"]=="10-K"}
        with z.open("num.txt") as src:
            require(src.readline().split()[:9]==b"adsh tag version ddate qtrs uom segments coreg value".split(),"Layout")
            for line in src:
                if line[:20] not in annual:
                    continue
                a=line.rstrip(b"\r\n").split(b"\t",9)
                if len(a)<9 or a[1] not in lookup or not a[2].startswith(b"us-gaap/"):
                    continue
                concept,quarters=lookup[a[1]]
                if a[3]!=annual[a[0]] or a[4]!=quarters or a[5:8]!=[b"USD",b"",b""] or not a[8]:
                    continue
                x=Decimal(a[8].decode())
                value=int(x) if x.is_finite() and x==int(x) and abs(x)<2**53 else None
                facts[a[0].decode(),concept].add((value,a[2].decode()))
    for (acc,k),pairs in facts.items():
        values={p[0] for p in pairs}
        if len(values)!=1 or None in values:
            docs[acc]["conflicts"].append(k)
        else:
            docs[acc]["values"][k]=[next(iter(values)),sorted(v for _,v in pairs)]
    return list(docs.values())


def read_all(folder):
    docs=[]
    receipts={}
    for key in KEYS:
        path=folder/(key+".zip")
        receipt=recovery.sha(path)
        rows=extract(folder,key)
        docs.extend(rows)
        receipts[key]=dict(sha256=receipt,bytes=path.stat().st_size,url=BASE+path.name,records=len(rows))
    require(len({x["acc"] for x in docs})==len(docs),"Cross-package duplicate")
    return docs,receipts


def val(r,k):
    return r["values"].get(k,[None])[0]


def cfo(r,proxy):
    amount=val(r,"cfo")
    if proxy and amount is None and "cfo" not in r["conflicts"]:
        return val(r,"continuing")
    return amount


def vintage():
    names=("cfo","due","issued","paid","cash")
    return [dict(cik=r[0],end=f"{r[1]}-12-31",name=r[2],acc=r[4],accepted=r[6],
                 values={k:[v] for k,v in zip(names,r[7:]) if v is not None},conflicts=[])
            for r in recovery.release()["rows"]]


def annual(docs):
    rows=[r for r in docs if r["form"]=="10-K"]
    counts=Counter((r["cik"],r["end"]) for r in rows)
    return [r for r in rows if counts[r["cik"],r["end"]]==1]


def design(rows,code):
    require(code in ("A","B","C","D"),"Design")
    proxy=code=="D"
    if code=="A":
        rows=vintage()
    elif code=="B":
        rows=[r for r in rows if r["end"].endswith("-12-31")]
    rows=sorted(rows,key=lambda r:(r["end"],r["cik"]))
    groups=defaultdict(list)
    for r in rows:
        groups[r["cik"]].append(r)
    stages=[]
    sample=rows
    def gate(label,kind,fn):
        nonlocal sample
        old=sample
        sample=[r for r in old if fn(r)]
        stages.append(dict(label=label,kind=kind,n=len(sample),entities=len({r["cik"] for r in sample}),
                           removed=len(old)-len(sample)))
    gate("Starting reports","scope",lambda r:True)
    gate("Signal period","scope",lambda r:r["end"]<"2014")
    gate("Prior cases withheld","scope",lambda r:r["cik"] not in recovery.PRIOR)
    gate("Operating cash flow reported","data",lambda r:cfo(r,proxy) is not None)
    gate("Negative operating cash flow","economics",lambda r:cfo(r,proxy)<0)
    missing=[r for r in sample if val(r,"due") is None]
    leads={k:sum(val(r,k) is not None for r in missing)
           for k in ("combined","short","allDue","totalDebt","noncurrent")}
    gate("Current long-term debt reported","data",lambda r:val(r,"due") is not None)
    gate("Positive current portion","economics",lambda r:val(r,"due")>0)
    gate("Issuance reported","data",lambda r:val(r,"issued") is not None)
    gate("Nonnegative issuance","quality",lambda r:val(r,"issued")>=0)
    gate("Repayments reported","data",lambda r:val(r,"paid") is not None)
    gate("Positive repayments","economics",lambda r:val(r,"paid")>0)
    first={}
    for r in sample:
        first.setdefault(r["cik"],r["acc"])
    gate("First qualifying per CIK","scope",lambda r:r["acc"]==first[r["cik"]])
    signals=[]
    for r in sample:
        start=date.fromisoformat(r["end"])
        matches=[f for f in groups[r["cik"]] if 350<=(date.fromisoformat(f["end"])-start).days<=380]
        follow=matches[0] if len(matches)==1 and matches[0]["accepted"]>r["accepted"] else None
        outcome=cfo(follow,proxy) if follow else None
        status=("No following period" if not matches else "Ambiguous or earlier filing" if not follow
                else "Cash flow absent" if outcome is None else "Positive" if outcome>0 else "Nonpositive")
        signals.append(dict(cik=r["cik"],name=r["name"],end=r["end"],accepted=r["accepted"],acc=r["acc"],
                            funded=val(r,"issued")>=val(r,"paid"),follow=follow["acc"] if follow else None,
                            nextCfo=outcome,positive=outcome>0 if outcome is not None else None,status=status,
                            inputs=[cfo(r,proxy),val(r,"due"),val(r,"issued"),val(r,"paid")],
                            proxySignal=val(r,"cfo") is None,
                            proxyOutcome=outcome is not None and val(follow,"cfo") is None))
    def stats(xs):
        return [recovery.rate([x for x in xs if (x["end"][:4]=="2013")==later and x["funded"]==covered])
                for later in (False,True) for covered in (True,False)]
    prior={x["cik"] for x in recovery.dashboard()["signals"]}
    new=[x for x in signals if x["cik"] not in prior]
    return dict(code=code,stages=stages,signals=signals,leads=leads,groups=stats(signals),new=len(new),
                newGroups=stats(new),counts=dict(Counter(x["status"] for x in signals)))


def security(folder):
    import html
    import re
    out=[]
    for acc,markers in [
        ("0000006201-14-000004",["January 5, 2012","AAMRQ","were canceled","December 9, 2013","AAL"]),
        ("0001193125-15-061145",["0.0665 shares","0.6776 shares","December 31, 2014","additional distributions"])]:
        path=folder/(acc+".txt")
        head=path.read_bytes().split(b"</DOCUMENT>")[0].decode("latin1")
        text=" ".join(html.unescape(re.sub("<[^>]*>"," ",head)).split())
        require(acc in head and all(s in text for s in markers) and
                int(re.search(r"CENTRAL INDEX KEY:\s*(\d+)",head)[1])==6201,"AMR review")
        file=re.search(r"<FILENAME>([A-Za-z0-9._-]+)",head)[1]
        out.append(dict(acc=acc,sha256=recovery.sha(path),accepted=re.search(r"<ACCEPTANCE-DATETIME>(\d{14})",head)[1],
                        url=f"https://www.sec.gov/Archives/edgar/data/6201/{acc.replace('-','')}/{file}"))
    return dict(cik=6201,fromId="6201:legacy-common",toId="6201:successor-common",old="AAMRQ",new="AAL",
                date="2013-12-09",until="2014-12-31",initialTenThousandths=665,additionalTenThousandths=6776,
                sources=out,finalValue=None,continuous=False)


def summarize(docs,receipts,identity):
    rows=annual(docs)
    names=defaultdict(set)
    for r in docs:
        names[r["cik"]].add(r["name"])
    forms=dict(Counter(r["form"] for r in docs))
    studies=[design(rows,k) for k in "ABCD"]
    a=studies[0]
    require({x["acc"]:(x["follow"],x["positive"]) for x in a["signals"]}==
            {x["accession"]:(x["follow"],x["positive"]) for x in recovery.dashboard()["signals"]},"Baseline drift")
    for s in studies:
        for x in s["signals"]:
            x["key"]=digest(canonical(x).encode())
    return dict(studies=studies,forms=forms,filers=len(names),annualCiks=len({r["cik"] for r in rows}),
                aliases=sum(len(v)>1 for v in names.values()),sources=receipts,security=identity,concepts=CONCEPTS,
                excludedDuplicates=forms["10-K"]-len(rows),tradeEligible=False,protocol=DESIGN,
                mismatches=sum(val(r,"assets") is not None and val(r,"balance") is not None
                               and val(r,"assets")!=val(r,"balance") for r in rows),
                conflicts=sum(bool(r["conflicts"]) for r in rows))


def release():
    import base64
    import zlib
    raw=FILE.read_bytes().replace(b"\r\n",b"\n")
    design=(ROOT/"docs/COVERAGE-PROTOCOL.md").read_bytes().replace(b"\r\n",b"\n")
    require(digest(raw)==PIN and digest(design)==DESIGN,"Coverage receipts")
    return json.loads(zlib.decompress(base64.b64decode(json.loads(raw)["payload"])))


def create(path,docs,data):
    recovery.create(path)
    try:
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
            PRAGMA foreign_keys=ON;
            BEGIN;
            CREATE TABLE archive_package(package TEXT PRIMARY KEY,source TEXT,sha256 TEXT) STRICT;
            CREATE TABLE submission(accession TEXT PRIMARY KEY,package TEXT REFERENCES archive_package,
              cik INTEGER,registrant TEXT,sic INTEGER,form TEXT,period TEXT,filed TEXT,accepted TEXT) STRICT;
            CREATE INDEX filing_history ON submission(cik,period,form);
            CREATE TABLE dictionary(concept TEXT PRIMARY KEY,tag TEXT,quarters INTEGER,definition TEXT) STRICT;
            CREATE TABLE reported_usd(accession TEXT REFERENCES submission,concept TEXT REFERENCES dictionary,
              amount INTEGER,taxonomy TEXT,status TEXT,PRIMARY KEY(accession,concept)) STRICT;
            CREATE TABLE coverage_signal(design TEXT,cik INTEGER,accession TEXT,follow TEXT,status TEXT,
              funded INTEGER,proxy_signal INTEGER,proxy_outcome INTEGER,PRIMARY KEY(design,cik)) STRICT;
            CREATE TABLE security_event(predecessor TEXT,successor TEXT,cik INTEGER,event_day TEXT,
              continuous INTEGER,detail TEXT,PRIMARY KEY(predecessor,successor)) STRICT;
            CREATE VIEW issuer_aliases AS SELECT cik,registrant,min(filed) AS first_seen,max(filed) AS last_seen
              FROM submission GROUP BY cik,registrant;
            PRAGMA user_version=6;
            """)
            with db:
                db.executemany("INSERT INTO archive_package VALUES(?,?,?)",
                               [(k,r["url"],r["sha256"]) for k,r in data["sources"].items()])
                db.executemany("INSERT INTO dictionary VALUES(?,?,?,?)",[(k,*v) for k,v in CONCEPTS.items()])
                db.executemany("INSERT INTO submission VALUES(?,?,?,?,?,?,?,?,?)",
                               ((r["acc"],r["key"],r["cik"],r["name"],r["sic"],r["form"],r["end"],r["filed"],r["accepted"]) for r in docs))
                db.executemany("INSERT INTO reported_usd VALUES(?,?,?,?,?)",
                               ((r["acc"],k,v,",".join(tags),"reported") for r in docs for k,(v,tags) in r["values"].items()))
                db.executemany("INSERT INTO reported_usd VALUES(?,?,NULL,NULL,'withheld')",
                               ((r["acc"],k) for r in docs for k in r["conflicts"]))
                db.executemany("INSERT INTO coverage_signal VALUES(?,?,?,?,?,?,?,?)",
                               ((s["code"],x["cik"],x["acc"],x["follow"],x["status"],x["funded"],x["proxySignal"],x["proxyOutcome"])
                                for s in data["studies"] for x in s["signals"]))
                e=data["security"]
                db.execute("INSERT INTO security_event VALUES(?,?,?,?,?,?)",
                           (e["fromId"],e["toId"],e["cik"],e["date"],e["continuous"],canonical(e)))
                db.executemany("INSERT INTO policy_receipt VALUES(?,?)",[("coverage",PIN),("coverage_design",DESIGN)])
            require(db.execute("PRAGMA integrity_check").fetchone()==("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall(),"Integrity")
    except Exception:
        Path(path).unlink()
        raise


def fetch(folder,contact):
    import time
    import urllib.request
    import shutil
    require("@" in contact and not any(c in contact for c in "\r\n"),"Set SEC_CONTACT to your real SEC user agent contact")
    data=release()
    folder.mkdir(parents=True,exist_ok=True)
    sources=[(k+".zip",BASE+k+".zip",v["sha256"]) for k,v in data["sources"].items()]
    sources.extend((e["acc"]+".txt","https://www.sec.gov/Archives/edgar/data/6201/"+e["acc"]+".txt",e["sha256"])
                   for e in data["security"]["sources"])
    for name,url,expected in sources:
        path=folder/name
        if path.exists():
            require(recovery.sha(path)==expected,"Existing source changed "+name)
            continue
        tmp=folder/(name+".partial")
        require(not tmp.exists(),"Review partial source "+str(tmp))
        time.sleep(1)
        request=urllib.request.Request(url,headers={"User-Agent":"BARTA Oracle research "+contact})
        with urllib.request.urlopen(request,timeout=120) as src,tmp.open("xb") as dst:
            shutil.copyfileobj(src,dst)
        require(recovery.sha(tmp)==expected,"Quarantined changed source "+name)
        tmp.rename(path)


if __name__=="__main__":
    import os
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path)
    parser.add_argument("--create",type=Path)
    parser.add_argument("--fetch",action="store_true")
    args=parser.parse_args()
    data=release()
    if args.fetch or args.create:
        require(args.archive,"Explicit archive directory required")
    if args.create:
        require(not args.create.exists(),"Choose a new database path")
    if args.fetch:
        fetch(args.archive,os.getenv("SEC_CONTACT",""))
    if args.archive:
        docs,receipts=read_all(args.archive)
        require(canonical(summarize(docs,receipts,security(args.archive)))==canonical(data),"Reconstruction drift")
        if args.create:
            create(args.create,docs,data)
    print(data["forms"],data["filers"])
