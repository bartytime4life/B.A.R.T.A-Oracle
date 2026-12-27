"""Retrospective SEC total-return comparison. No orders, prices or recommendations."""
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import re
import sys

import credit_study
import disposition
import liquidity
from physical import canonical, digest, require
import surveillance

PIN="bb1e4ed87c59fb13db795d3109e490f9665ffdfdd85a756b7a17d3e20ccbad15"
FILE=Path(__file__).parent/"evidence"/"preservation.json"
FAIL={
    "BBBY":(886158,"2023-04-23"),"RAD":(84129,"2023-10-15"),
    "WE":(1813756,"2023-11-06"),"BIG":(768835,"2024-09-09"),
    "NKLA":(1731289,"2025-02-19"),"PLCE":(1041859,"2026-11-08")}
OPERATING={
    "UBER":(1543151,2024,"income (loss) from operations ( 1,832 ) 1,110 2,799",[-1832,1110,2799]),
    "BKNG":(1075531,2022,"operating income (loss) 5,102 2,496 ( 631 )",[-631,2496,5102]),
    "EXPE":(1324424,2022,"operating income (loss) 1,085 186 (2,719)",[-2719,186,1085]),
    "DASH":(1792789,2024,"loss from operations ( 1,124 ) ( 579 ) ( 38 )",[-1124,-579,-38])}
# End-of-year wealth levels for a $100 investment at year-end 2019.
LEVELS={"JBLU":("JetBlue Airways Corporation","30","42"),
        "LUV":("Southwest Airlines Co.","55","66"),
        "ODFL":("Old Dominion Freight Line, Inc.","325","285"),
        "JBHT":("Hunt Transport Services, Inc.","177.00","152.66"),
        "CAR":("Avis Budget Group, Inc.","578.37","263.01"),
        "SAVE":("Spirit","40.66","0.83")}


def index(path,cik):
    raw=path.read_bytes()
    obj=json.loads(raw)
    require(int(obj["cik"])==cik,"Issuer")
    return obj["filings"]["recent"],digest(raw)


def read(root,file,f,i,cik):
    raw=(root/file).read_bytes()
    r=liquidity.document(f,i,cik)
    require(r["period"]<=r["filed"] and r["accepted"][:10]>=r["period"],"Dates")
    return dict(r,sha256=digest(raw)),credit_study.text(raw)


def population(root):
    failures=[]
    recoveries=[]
    for k,(cik,day) in FAIL.items():
        f,sha=index(root/(k+"sub"),cik)
        last=min((i for i,t in enumerate(f["form"]) if t=="8-K" and "1.03" in f["items"][i]),
                 key=lambda i:f["acceptanceDateTime"][i])
        event,body=read(root,k+"event",f,last,cik)
        d=date.fromisoformat(day)
        anchor=f"{d:%B} {d.day}, {d.year}"
        require(anchor in body.replace(" ,",",") and "voluntary petition" in body.lower()
                and day<=event["filed"],"Petition "+k)
        i=max((i for i,t in enumerate(f["form"]) if t=="10-K" and f["filingDate"][i]<day
               and f["acceptanceDateTime"][i][:10]<day),key=lambda i:f["acceptanceDateTime"][i])
        report,_=read(root,k+f["reportDate"][i][:4],f,i,cik)
        facts=(root/(k+"facts")).read_bytes()
        obj=json.loads(facts)
        require(int(obj["cik"])==cik,"Company facts")
        a=liquidity.extract(obj["facts"]["us-gaap"],report)
        failures.append(dict(symbol=k,day=day,event=event,report=report,indexHash=sha,
            factsHash=digest(facts),factsUrl=f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json",
            cash=[a["prior"]["cash"],a["cash"]],flow=[a["prior"]["cfo"],a["cfo"]],
            days=(d-date.fromisoformat(report["filed"])).days))
    for k,(cik,year,anchor,series) in OPERATING.items():
        f,sha=index(root/(k+"sub"),cik)
        i,=[i for i,t in enumerate(f["form"]) if t=="10-K" and f["reportDate"][i].startswith(str(year))]
        report,s=read(root,k+str(year),f,i,cik)
        require(anchor in s.lower(),"Operating comparison "+k)
        recoveries.append(dict(symbol=k,year=year,series=series,indexHash=sha,report=report))
    return failures,recoveries


def window(old,root):
    rows=[]
    for sample in surveillance.study()["365"]["samples"]:
        k=sample["symbol"]
        r=sample["report"]
        require(max(r["filed"],r["accepted"][:10])<"2023-12-29","Future information")
        entry=dict(symbol=k,report=r,cash=sample["rules"]["cashDown"],dual=sample["rules"]["dual"])
        rows.append(entry)
        if k not in LEVELS:
            entry["excluded"]={"DAL":"Graph only","UAL":"Graph only","AAL":"Missing comparable cash",
                               "YELL":"Petition before entry","PTRA":"Petition before entry"}[k]
            continue
        cik=liquidity.ISSUERS[k]
        f,sha=index(old/(k+"sub"),cik)
        i,=[i for i,t in enumerate(f["form"]) if t=="10-K" and f["reportDate"][i]=="2024-12-31"]
        report,s=read(root,k+"24",f,i,cik)
        label,start,end=LEVELS[k]
        match=re.search(re.escape(label)+r" \$ 100(?:\.00)?(?: \$ [\d.]+){3} \$ "+
                        re.escape(start)+r" \$ "+re.escape(end)+r" ",s)
        require(match is not None,"Annual levels "+k)
        before=s[max(0,match.start()-1800):match.start()].lower()
        require("dividends" in before and "2023" in before and "2024" in before,"Return basis")
        entry.update(start=start,end=end,source=report,indexHash=sha)
    return rows


def compare(rows,rule,bps):
    require(type(bps) is int and 0<=bps<=1000 and rule in ("cash","dual"),"Scenario")
    cost=Decimal(bps)/10000
    results=[]
    bounds=[Decimal(0),Decimal(0)]
    for x in rows:
        if "excluded" in x:
            continue
        require(type(x[rule]) is bool and Decimal(x["start"])>0 and Decimal(x["end"])>=0,"Invalid comparison")
        hold=Decimal(x["end"])/Decimal(x["start"])*(1-cost)/(1+cost)
        if x[rule]:
            # Bound the paired difference only for skipped slots. Held slots cancel.
            start,end=Decimal(x["start"]),Decimal(x["end"])
            half=lambda v: Decimal(5).scaleb(v.as_tuple().exponent-1)
            require(start>half(start),"Unstable denominator")
            for i,sign in enumerate((1,-1)):
                gross=max(0,end+sign*half(end))/(start-sign*half(start))
                bounds[i]+=1-gross*(1-cost)/(1+cost)
        screened=Decimal(1) if x[rule] else hold
        results.append((x["symbol"],hold,screened))
    require(len(results)>1 and len(set(x[0] for x in results))==len(results),"Coverage")
    n=len(results)
    base=sum(r[1] for r in results)/n
    active=sum(r[2] for r in results)/n
    return dict(rounding=[float(v/n) for v in bounds],hold=float(base-1),screen=float(active-1),difference=float(active-base),
                details=[dict(symbol=k,hold=float(h-1),screen=float(a-1),
                              without=float((sum(y-z for _,z,y in results)-(a-h))/(n-1))) for k,h,a in results])


def rebuild(old,primary,root):
    failures,recoveries=population(root)
    return dict(inventory=surveillance.PIN,verdict="ABSTAIN",tradeEligible=False,
                failures=failures,recoveries=recoveries,rows=window(old,root),
                review=disposition.review(primary,root))


def release():
    raw=FILE.read_bytes()
    require(digest(raw)==PIN,"Check preservation receipts")
    d=json.loads(raw)
    require(d["inventory"]==surveillance.PIN,"Inventory drift")
    return dict(d,sha256=PIN,tests={rule:{str(b):compare(d["rows"],rule,b) for b in (0,10,25,50,100)}
                                    for rule in ("cash","dual")})


if __name__=="__main__":
    if len(sys.argv)>1:
        require(digest(canonical(rebuild(*map(Path,sys.argv[1:]))).encode())==PIN,"Replay mismatch")
    print(canonical(release()["tests"]))


def reconcile(result):
    """Separate classified accessions from new ones without clearing the credit hold."""
    if result["asOf"]<"2026-12-27" or not result.get("pending"):
        return result
    pinned=surveillance.release()
    notes={r["accession"]:r for r in release()["review"]}
    records={r["accession"]:r for r in pinned["records"] if r["symbol"]==result["symbol"]}
    classified=[]
    pending=[]
    for r in result["pending"]:
        x=records.get(r["accession"])
        if x and (x["url"],x["form"],x["day"],x["accepted"])==(
                r["primaryUrl"],r["form"],r["filingDate"],r["acceptedRaw"]):
            classified.append(dict(accession=x["accession"],category=notes[x["accession"]]["category"]))
        else:
            pending.append(r)
    if classified:
        result.update(classified=classified,pending=pending,state="ABSTAIN")
        if not pending:
            result["alerts"].remove("Unreviewed SEC filings")
        result["alerts"].append("Historical classifications only. Contract terms not certified.")
    return result
