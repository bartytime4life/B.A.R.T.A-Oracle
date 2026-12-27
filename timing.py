"""Dated SEC events and non-reconstructive scenario returns. No order routing."""
from datetime import datetime, timedelta
from decimal import Decimal as D
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path
import re
import sys

import credit_study
import filings
import liquidity
from physical import canonical, digest, require
import surveillance
import terminal
from us_history import sessions

ROOT=Path(__file__).parent
FILE=ROOT/"evidence"/"timing.json"
PIN="f3b33c74fcc19a4ace3d5a336e11bc2bcea3374ad895eb748854638a3e04ec4e"
PROTOCOL="3588fc5c5605b70ec2d41c21b5c3824cbc3e817a9dff899fd10f469a30421fda"
# Reviewed periods only. Fixed DST transitions avoid a system tzdata dependency on Windows.
SPRING={2023:"2023-03-12",2025:"2025-03-09"}
DIV={
    "ODFL":("2025-03-05","0.28","2025-03-19","https://ir.odfl.com/sec-filings/annual-reports/content/0000950170-25-056056/0000950170-25-056056.pdf"),
    "LUV":("2025-03-12","0.18","2025-04-02","https://investors.southwest.com/news-events/press-releases/detail/6/southwest-airlines-declares-184th-quarterly-dividend"),
    "DAL":("2025-02-27","0.15","2025-03-20","https://ir.delta.com/stock-information/"),
    "JBHT":("2025-02-07","0.44","2025-02-21","https://investor.jbhunt.com/news/2025/01-23-2025-190023433")}
NOTES={"IRBT":"declared or paid any cash dividends","NKLA":"not paid any cash dividends",
       "ODFL":"$0.28 per share for each quarter of 2025","LUV":"$ 0.72 per share",
       "DAL":"$0.15 per share payments in the march 2025","JBHT":"record on february 7, 2025",
       "UAL":"no cash dividend payments during the year ended december 31, 2025",
       "JBLU":"not paid cash dividends","CAR":"pay any cash dividends in 2025 or 2024",
       "AAL":"no cash dividend payments during the years ended december 31, 2025"}
SPECIAL={"IRBT":(1159167,"0001159167-25-000011","substantial doubt","Going concern"),
         "NKLA":(1731289,"0001731289-25-000004","voluntary petitions","Chapter 11")}


@lru_cache(maxsize=2)
def calendar(year):
    require(year in SPRING,"Calendar not reviewed")
    return tuple(x for x in sessions(f"{year}-05-01") if x.startswith(str(year)))


def clock(accepted):
    utc=filings.instant(accepted)
    year=utc.year
    days=calendar(year)
    require(1<=utc.month<=3,"Outside reviewed event period")
    summer=utc>=filings.instant(SPRING[year]+"T07:00:00Z")
    local=utc-timedelta(hours=4 if summer else 5)
    day=local.date().isoformat()
    phase=("Closed" if day not in days else "Before open" if (local.hour,local.minute)<(9,30)
           else "Regular" if local.hour<16 else "After close")
    for d in days:
        opened=filings.instant(d+("T13:30:00Z" if d>=SPRING[year] else "T14:30:00Z"))
        if opened>=utc+timedelta(minutes=30):
            return dict(eastern=local.strftime("%Y-%m-%d %H:%M:%S"),phase=phase,first=d)
    raise ValueError("No eligible session")


def bars(root,k):
    raw=(root/k).read_bytes()
    headers={a.lower():v for a,v in json.loads((root/(k+".hdr")).read_bytes()).items()}
    end=terminal.CASES[k]["end"] if k in SPECIAL else "2025-05-01"
    stop=terminal.CASES[k]["suspension"] if k in SPECIAL else end
    days=[d for d in calendar(2025) if d<stop or (d==stop and k not in SPECIAL)]
    lines=raw.splitlines()
    expected={"x-hours":"regular","x-session":"exchange America/New_York 00:00",
              "x-format":"jsonl","x-feed":"consolidated","x-row-count":str(len(lines))}
    require(all(headers.get(key)==v for key,v in expected.items()),"Incomplete feed metadata")
    if k in SPECIAL:
        pin=next(x for x in terminal.catalog() if x["symbol"]==k)
        require(pin["sha256"]==digest(raw),"Changed legacy series")
        terminal.summarize(k,raw)
    else:
        require(len(lines)==len(days),"Incomplete calendar")
    alias=terminal.CASES[k]["alias"] if k in SPECIAL else k
    out={}
    provider=None
    for day,line in zip(days,lines[:len(days)],strict=True):
        r=json.loads(line,parse_float=D)
        if provider is None:
            provider=r["symbol_id"]
        require(type(provider) is int and provider>0 and r["symbol_id"]==provider and
                r["symbol"]==alias and r["is_gap"] is False and r["gap_fill_method"]==0,
                "Identity or gap")
        stamp=day+("T04:00:00Z" if day>=SPRING[2025] else "T05:00:00Z")
        require(r["timestamp"]==stamp,"Wrong session")
        o,h,l,c,v,n=(r[key] for key in ("open","high","low","close","volume","trade_count"))
        require(all(type(x) in (D,int) and D(x).is_finite() and x>0 for x in (o,h,l,c,v,n))
                and type(n) is int and l<=min(o,c)<=max(o,c)<=h,"Bad bar")
        out[day]=(D(o),D(c))
    return out,dict(providerId=provider,alias=alias,sha256=digest(raw),used=len(days),
                    first=days[0],last=days[-1],url=terminal.BASE+k+"/1d?start=2025-01-01&end="+end)


def windows(prices,first,div=None):
    days=calendar(2025)
    i=days.index(first)
    require(i>=1 and first in prices and days[i-1] in prices,"No initial reference")
    paths=[]
    for delay in (0,1,5):
        for length in (1,5,20):
            a,b=days[i+delay],days[i+delay+length]
            row=dict(delay=delay,length=length,entry=a,exit=b)
            paths.append(row)
            if not all(d in prices for d in days[i+delay:i+delay+length+1]):
                row["blocked"]="Incomplete or suspended"
                continue
            dist=D(div[1]) if div and a<div[0]<=b else D(0)
            # Distributions remain cash receivables. No sale cost on the cash.
            row.update(priceRatio=str(prices[b][0]/prices[a][0]),
                       incomeRatio=str(dist/prices[a][0]))
    return dict(gap=float(prices[first][0]/prices[days[i-1]][1]-1),paths=paths)


def net(path,cost):
    require(type(cost) is int and cost in (0,10,25,50,100),"Cost grid")
    if "blocked" in path:
        return None
    c=D(cost)/10000
    price,income=D(path["priceRatio"]),D(path["incomeRatio"])
    require(price.is_finite() and price>0 and income.is_finite() and income>=0,"Bad ratio")
    return (price*(1-c)+income)/(1+c)-1


def score(rows,rule,delay=0,length=20,cost=25):
    require(rule in ("cash","dual") and delay in (0,1,5) and length in (1,5,20),"Unknown rule")
    included=[]
    for x in rows:
        if x["group"]!="Repeat" or x.get("excluded"):
            continue
        require(type(x[rule]) is bool,"Unknown signal")
        path,=[p for p in x["paths"] if p["delay"]==delay and p["length"]==length]
        result=net(path,cost)
        if result is not None:
            included.append((x['symbol'],result,D(0) if x[rule] else result,not x[rule]))
    n=len(included)
    require(n>=2 and n==len({k for k,_,_,_ in included}),"Insufficient unique events")
    hold=sum(h for _,h,_,_ in included)
    screen=sum(s for _,_,s,_ in included)
    # Post-hoc diagnostic. Preserve the invested fraction and enumerate all
    # equally sized masks, including the observed mask. No significance claim.
    invested=sum(row[3] for row in included)
    require(n<=11,"Limit enumeration to the frozen cohort")
    outcomes=[sum(c) for c in combinations([row[1] for row in included],invested)]
    matched=hold*invested/(n*n)
    return dict(n=n,invested=invested,matched=float(matched),selection=float(screen/n-matched),
                masks=len(outcomes),atLeast=sum(v>=screen for v in outcomes),hold=float(hold/n),screen=float(screen/n),difference=float((screen-hold)/n),
                without={k:float((screen-hold-(s-h))/(n-1)) for k,h,s,_ in included})


def indexed(path,cik):
    raw=path.read_bytes()
    data=json.loads(raw)
    require(int(data["cik"])==cik,"Index identity")
    return data["filings"]["recent"],digest(raw)


def report(f,cik,i,path):
    item=liquidity.document(f,i,cik)
    raw=path.read_bytes()
    return dict(item,sha256=digest(raw),form=f["form"][i]),credit_study.text(raw).lower()


def results_notice(root,k,f,cik,annual):
    i=max((i for i,t in enumerate(f["form"]) if t=="8-K" and "2.02" in f["items"][i]
           and f["filingDate"][i][:4]==annual["filed"][:4]
           and filings.instant(f["acceptanceDateTime"][i])<=filings.instant(annual["accepted"])),
          key=lambda i:f["acceptanceDateTime"][i],default=None)
    if i is None:
        return None
    path=root/(k+"8-K"+f["filingDate"][i])
    item,text=report(f,cik,i,path)
    require("results of operations" in text,"Review 8-K")
    link=re.findall('href="([^"#/]+.htm)"',path.read_text(errors="replace"),re.I)[0]
    raw=Path(str(path)+".release").read_bytes()
    require(re.search(r"fourth[ -]quarter|4q",credit_study.text(raw),re.I),"Check earnings release")
    return dict(item,exhibit=item["url"].rsplit("/",1)[0]+"/"+link,exhibitHash=digest(raw))


def build(annual,documents,latest,private):
    require(digest((ROOT/"docs/TIMING-PROTOCOL.md").read_bytes().replace(b"\r\n",b"\n"))==PROTOCOL,
            "Protocol change")
    rows=[]
    for sample in surveillance.study()["365"]["samples"]:
        k=sample["symbol"]
        name="AA" if k=="AAL" else k
        cik=liquidity.ISSUERS[k]
        f,sha=indexed(annual/(name+"sub"),cik)
        r=sample["report"]
        notice=results_notice(latest,k,f,cik,r)
        rows.append(dict(symbol=k,cik=cik,group="Original",report=r,indexHash=sha,
                         notice=notice,excluded="No licensed 2023 bars",**clock(r["accepted"])))
        if k in ("PTRA","YELL","SAVE"):
            continue
        i,=[i for i,t in enumerate(f["form"]) if t=="10-K" and f["reportDate"][i]=="2024-12-31"]
        r,_=report(f,cik,i,documents/(k+"24"))
        require(r["filed"][:4]=="2025","Unexpected vintage")
        raw=(annual/(name+"facts")).read_bytes()
        facts=json.loads(raw)
        require(int(facts["cik"])==cik,"Facts identity")
        values=liquidity.extract(facts["facts"]["us-gaap"],r)
        current,prior=values["cash"],values["prior"]["cash"]
        flow,old=values["cfo"],values["prior"]["cfo"]
        known=None not in (current,prior,flow,old)
        j,=[i for i,t in enumerate(f["form"]) if t=="10-Q" and f["reportDate"][i]=="2025-03-31"]
        q,body=report(f,cik,j,latest/(k+"10-Q"+f["filingDate"][j]))
        require("stock split" not in body,"Review split")
        if k!="JBHT":
            j,=[i for i,t in enumerate(f["form"]) if t=="10-K" and f["reportDate"][i]=="2025-12-31"]
        action,body=report(f,cik,j,latest/(k+f["form"][j]+f["filingDate"][j]))
        require(NOTES[k] in body,"Check distribution "+k)
        row=dict(symbol=k,cik=cik,indexHash=sha,group="Repeat",report=r,
                 notice=results_notice(latest,k,f,cik,r),factsHash=digest(raw),
                 balances=[prior,current],flows=[old,flow],quarter=q,action=action,div=DIV.get(k),
                 cash=current<prior if known else None,dual=current<prior and flow<old if known else None,
                 **clock(r["accepted"]))
        if not known:
            row["excluded"]="Noncomparable cash input"
        rows.append(row)
    for k,(cik,a,anchor,label) in SPECIAL.items():
        f,sha=indexed(latest/(k+"sub"),cik)
        r,body=report(f,cik,f["accessionNumber"].index(a),latest/(k+a))
        require(anchor in body,"Check event")
        other=a if k=="IRBT" else "0001731289-25-000065"
        action,body=report(f,cik,f["accessionNumber"].index(other),latest/(k+other))
        require(NOTES[k] in body,"Check case dividends")
        rows.append(dict(symbol=k,cik=cik,indexHash=sha,group="Case",report=r,
                         action=action,label=label,**clock(r["accepted"])))
    for row in rows:
        k=row["symbol"]
        if row["group"]=="Original":
            continue
        prices,receipt=bars(private,k)
        row["receipt"]=receipt
        if not row.get("excluded"):
            row.update(windows(prices,row["first"],row.get("div")))
    return dict(rows=rows,protocol=PROTOCOL,annual=liquidity.PIN,inventory=surveillance.PIN,
                tradeEligible=False,state="ABSTAIN")


def release():
    raw=FILE.read_bytes()
    require(digest(raw)==PIN,"Check timing evidence")
    d=json.loads(raw)
    require((d["annual"],d["inventory"],d["protocol"])==(liquidity.PIN,surveillance.PIN,PROTOCOL),
            "Stale timing inputs")
    rows=d["rows"]
    scores={f"{r}-{a}-{h}-{b}":score(rows,r,a,h,b) for r in ("cash","dual")
            for a in (0,1,5) for h in (1,5,20) for b in (0,10,25,50,100)}
    for row in rows:
        for path in row.get("paths",[]):
            if "blocked" not in path:
                path["net"]={str(c):float(net(path,c)) for c in (0,10,25,50,100)}
    return dict(d,scores=scores,sha256=PIN)


if __name__=="__main__":
    if len(sys.argv)>1:
        require(digest(canonical(build(*map(Path,sys.argv[1:]))).encode())==PIN,"Timing replay differs")
    data=release()
    for rule in ("cash","dual"):
        print(rule,canonical(data["scores"][rule+"-0-20-25"]))
