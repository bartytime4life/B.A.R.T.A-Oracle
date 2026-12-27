"""Research only. Local SEC exhibit replay and annual return comparisons."""
import argparse
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from itertools import product
import json
from math import prod
from pathlib import Path
import re
import time
from urllib.request import Request, build_opener
from filings import RefuseRedirect
from statistics import mean

import credit_study as credit
from physical import amount, canonical, digest, require

FILE = Path(__file__).parent / "evidence"/"credit-returns.json"
PIN = "c91bd8c5898aacfba75ee94451d2ca9b5bba65546d46e8bc26c67c57bf8bc329"
YEARS = range(2014,2026)
SYMBOLS = ("CAT","PCAR")
ROOT = credit.ROOT
CASES = {"yrc":716006,"htz":1657853,"other":911177}
STATES = {"Delaware":"DE","Pennsylvania":"PA","Illinois":"IL","Kansas":"KS","Oregon":"OR"}
EXHIBITS = {
    "yrc":("0000716006-14-000006","yrcw-20131231xex1010.htm"),
    "other":("0001193125-16-739872","d69336dex101.htm")}
PETITIONS = {"yrc":("0001193125-23-204370","2023-08-06"),
             "htz":("0001104659-20-065674","2020-05-22")}
MARKS = {
    "yrc":[("yrcproxy14","0001193125-14-104101","2013-12-31"),
           ("yrcp2015","0001193125-15-095538","2014-12-31"),
           ("yrcp2016","0001193125-16-508610","2015-12-31"),
           ("yrcp2017","0001193125-17-089968","2016-12-30")],
    "htz":[("htzp2019","0001657853-19-000037","2018-12-31"),
           ("htzp2020","0001657853-20-000034","2019-12-31"),
           ("htz2020","0001657853-21-000006","2020-12-31")]}


def schedule(key,raw,accepted):
    """Two fixed historical corporate schedules. Exclude addresses, personal parties and free text."""
    rows,hold={},[]
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>",raw.decode(),re.I|re.S):
        t=[credit.text(x.encode()) for x in re.findall(r"<td\b[^>]*>(.*?)</td>",row,re.I|re.S)]
        cutoff=date.fromisoformat(accepted[:10])
        if key=="yrc":
            if len(t)!=6 or not t[0].startswith("Secretary of") or not t[1].startswith("UCC "):
                continue
            state=STATES[t[0].split(", ")[-1]]
            search=datetime.strptime(t[1][4:],"%m/%d/%Y").date()
            cutoff=min(cutoff,search)
            number,stamp=t[2].split()
            day=datetime.strptime(stamp,"%m/%d/%Y").date()
            party=None
        else:
            if len(t)!=13 or not t[6].endswith("-Secretary of State"):
                continue
            party=credit.identify(t[4])
            if party is None:
                continue
            state=t[6][:2]
            parts=t[8].split()
            day=datetime.strptime(parts[0],"%m-%d-%y").date()
            numbers=t[10].split()
            if state=="DE":
                require(len(numbers)==2*len(parts) and numbers[0]==str(day.year),"Check Delaware ID")
                number="".join(numbers[:2])
            else:
                require(len(numbers)==len(parts),"Check schedule")
                number=numbers[0]
        require(re.fullmatch(r"[A-Z]{2}",state) and re.fullmatch(r"[A-Za-z0-9-]+",number),"Check identifier")
        record=dict(state=state,number=number,day=day.isoformat(),party=party)
        if day>cutoff:
            hold.append(dict(record,cutoff=cutoff.isoformat()))
            continue
        require(rows.setdefault((state,number),record)==record,"Conflicting filing")
    require(rows,"Schedule unavailable")
    return dict(accepted=accepted,records=list(rows.values()),hold=hold,
                counts=dict(Counter(v["state"] for v in rows.values())))


def levels(symbol,year,raw):
    s=credit.text(raw).replace("$ ","")
    name={"CAT":r"Caterpillar Inc[.]","PCAR":"PACCAR Inc"}[symbol]
    dates=" ".join(str(y) for y in range(year-5,year+1))
    group=r"(100(?:[.]00)?(?: [0-9]+[.][0-9]{2}){5})"
    matches=list(re.finditer(dates+" "+name+" "+group+" S&P 500 (?:Index )?"+group,s))
    require(len(matches)==1,"Check annual return table "+symbol+str(year))
    m=matches[0]
    require("reinvestment of dividends" in s[m.start()-450:m.start()].lower(),"Check return basis")
    return [[int(Decimal(v)*100) for v in g.split()] for g in m.groups()]


def observations(data,read):
    tables={}
    for symbol in SYMBOLS:
        rows=data["issuers"][symbol]["history"]
        tables[symbol]={}
        for year in range(2015,2026):
            filing=rows[year-2011]["parent"]
            tables[symbol][year]=levels(symbol,year,read(symbol+str(year),filing["url"]))
    output=[]
    for year in YEARS:
        gains,signals,inputs={},{},{}
        for symbol in SYMBOLS:
            r=data["issuers"][symbol]["history"][year-2-2011]
            require(r["year"]==year-2 and r["known"]<str(year-1)+"-12-01" and
                    r["prior"]["financing"]>0,"Invalid timing or financing")
            signals[symbol]=r["financing"]/r["prior"]["financing"]-1
            tableYear=max(2015,year)
            pair=tables[symbol][tableYear]
            i=year-tableYear+5
            stock,index=[v[i-1:i+1] for v in pair]
            inputs[symbol]=dict(known=r["known"],stock=stock,index=index,report=tableYear)
            gains[symbol]=stock[1]/stock[0]
            broad=index[1]/index[0]
            if symbol=="CAT":
                gains["index"]=broad
            else:
                require(abs(broad-gains["index"])<.002,"Benchmark discrepancy")
        require(signals["CAT"]!=signals["PCAR"],"Review tie")
        output.append(dict(year=year,signals=signals,pick=max(signals,key=signals.get),
                           factors=gains,inputs=inputs))
    return output


def portfolio(rows,weights,bps):
    """Solve for after-cost wealth before assigning target weights to two positions."""
    require(len(rows)==len(weights)>0 and 0<=bps<=500,"Invalid assumptions")
    cost=bps/10000
    a=b=fees=0.0
    path=[]
    for i,(r,w) in enumerate(zip(rows,weights)):
        require(0<=w<=1 and all(r["factors"][s]>0 for s in SYMBOLS),"Invalid portfolio")
        before=a+b if i else 1.0
        net=before
        for _ in range(16):
            net=before-cost*(abs(w*net-a)+abs((1-w)*net-b))
        fees+=before-net
        a=w*net*r["factors"]["CAT"]
        b=(1-w)*net*r["factors"]["PCAR"]
        end=a+b
        if i==len(rows)-1:
            fees+=end*cost
            end*=1-cost
        path.append(end)
    return dict(wealth=end,cagr=end**(1/len(rows))-1,paid=fees,path=path)


def score(rows,bps):
    picks=[int(r["pick"]=="CAT") for r in rows]
    n=len(rows)
    active=portfolio(rows,picks,bps)
    half=portfolio(rows,[.5]*n,bps)
    hold=mean(prod(r["factors"][k] for r in rows) for k in SYMBOLS)*(1-bps/10000)/(1+bps/10000)
    broad=prod(r["factors"]["index"] for r in rows)*(1-bps/10000)/(1+bps/10000)
    return dict(bps=bps,active=active,equal=half,hold=hold,index=broad)


def trial(rows):
    require([r["year"] for r in rows]==list(YEARS),"Incomplete history")
    scores=[score(rows,b) for b in (0,10,25,50)]
    base=scores[1]["active"]["wealth"]
    # Enumerate equal-probability annual two-name picks, with identical entry, turnover and exit costs.
    alternatives=[]
    c=.001
    for choices in product(SYMBOLS,repeat=len(rows)):
        switches=sum(x!=y for x,y in zip(choices,choices[1:]))
        alternatives.append(prod(r["factors"][k] for r,k in zip(rows,choices))*((1-c)/(1+c))**(1+switches))
    wins=sum(r["factors"][r["pick"]]>min(r["factors"][k] for k in SYMBOLS) for r in rows)
    return dict(scores=scores,observations=rows,wins=wins,paths=len(alternatives),
                atLeast=sum(x>=base-1e-12 for x in alternatives),
                switches=sum(a["pick"]!=b["pick"] for a,b in zip(rows,rows[1:])))


def filings(key,read):
    cik=str(CASES[key]).zfill(10)
    doc=json.loads(read(key+"sub","https://data.sec.gov/submissions/CIK"+cik+".json"))
    require(int(doc["cik"])==CASES[key],"Wrong submissions")
    pages=[doc["filings"]["recent"]]
    if key=="yrc":
        pages.append(json.loads(read("yrcold","https://data.sec.gov/submissions/CIK0000716006-submissions-001.json")))
    result={}
    for page in pages:
        for i,acc in enumerate(page["accessionNumber"]):
            result[acc]=dict(form=page["form"][i],period=page["reportDate"][i],
                             accepted=page["acceptanceDateTime"][i],file=page["primaryDocument"][i])
    return result


def url(key,acc,entry):
    require(re.fullmatch(r"\d{10}-\d{2}-\d{6}",acc) and re.fullmatch(r"[\w.-]+[.]html?",entry),"Check SEC path")
    return ROOT+str(CASES[key])+"/"+acc.replace("-","")+"/"+entry


def mark(key,day,raw):
    stamp=date.fromisoformat(day).strftime("%B %d, %Y")
    price=r"\$([0-9]+[.][0-9]{2})"
    pattern=(r"closing price of our Common Stock of "+price+" on "+stamp if key=="yrc" else
             r"closing market price of the Company.s common stock on "+stamp+" (?:of|was) "+price)
    matches=set(re.findall(pattern,credit.text(raw),re.I))
    require(len(matches)==1,"Price disclosure missing or ambiguous for "+day)
    return int(Decimal(matches.pop())*100)


def distress(key,index,read):
    cik=str(CASES[key]).zfill(10)
    doc=json.loads(read(key+"facts","https://data.sec.gov/api/xbrl/companyfacts/CIK"+cik+".json"))
    require(int(doc["cik"])==CASES[key],"Wrong XBRL issuer")
    acc,day=PETITIONS[key]
    filing=index[acc]
    bk=credit.text(read(key+"bk",url(key,acc,filing["file"])))
    require(filing["form"]=="8-K" and date.fromisoformat(day).strftime("%B %d, %Y").replace(" 0"," ") in bk
            and "chapter 11" in bk.lower(),"Review bankruptcy")
    marks=[]
    for filename,num,stamp in MARKS[key]:
        f=index[num]
        require(f["accepted"][:10]>stamp and f["form"] in ("DEF 14A","10-K"),"Check mark")
        value=mark(key,stamp,read(filename,url(key,num,f["file"])))
        marks.append(dict(day=stamp,cents=value,source=filename,accepted=f["accepted"]))
    cases=[]
    for a,b in zip(marks,marks[1:]):
        year=int(b["day"][:4])-2
        ids=[num for num,f in index.items() if f["form"]=="10-K" and f["period"]==str(year)+"-12-31"]
        require(len(ids)==1,"Check borrower annual report")
        num=ids[0]
        f=index[num]
        require(str(year)+"-12-31"<f["accepted"][:10]<a["day"],"Late lease observation")
        def leases(y):
            return amount(doc["facts"]["us-gaap"],"CapitalLeaseObligationsIncurred",y,num)
        current=leases(year)
        # 2012 YRC comparative starts 2010-12-31. Keep that anomaly outside the delta.
        prior=None if num=="0000716006-13-000003" else leases(year-1)
        require(current>=0 and (prior is None or prior>=0) and 0<a["cents"] and 0<b["cents"],"Bad lease or price")
        cases.append(dict(year=year+2,known=f["accepted"],prior=prior,current=current,
                          filing=url(key,num,f["file"]),entry=a,exit=b,
                          priceNet=b["cents"]/a["cents"]*.999/1.001-1))
    return dict(cik=cik,petition=day,accepted=filing["accepted"],cases=cases,
                recovery=None,pooled=False)


def compile_panel(folder):
    sources={}
    def read(k,link):
        raw=(folder/k).read_bytes()
        sources[k]=dict(url=link,sha256=digest(raw))
        return raw
    history=credit.release()
    main=trial(observations(history,read))
    schedules,failed={},{}
    for k in CASES:
        idx=filings(k,read)
        if k in EXHIBITS:
            acc,doc=EXHIBITS[k]
            schedules[k]=schedule(k,read(k,url(k,acc,doc)),idx[acc]["accepted"])
        if k in PETITIONS:
            failed[k]=distress(k,idx,read)
    return dict(asOf="2026-12-26",sources=sources,creditSha256=history["sha256"],test=main,
                schedules=schedules,failed=failed,tradeEligible=False,rule="higher-finance-growth-v1",
                verdict="REJECT" if main["scores"][1]["active"]["wealth"]<=main["scores"][1]["equal"]["wealth"] else "REVIEW")


def release():
    raw=FILE.read_bytes()
    require(digest(raw)==PIN,"Return study requires review")
    data=json.loads(raw)
    require(data["creditSha256"]==credit.release()["sha256"],"Financing release mismatch")
    return dict(data,sha256=PIN)


def download(folder,contact):
    require(contact.isascii() and re.fullmatch(r"[^\s@]+@[^\s@]+",contact),"Specify SEC contact")
    folder.mkdir(parents=True,exist_ok=False)
    for k,r in release()["sources"].items():
        require(re.fullmatch("[A-Za-z0-9]+",k) and r["url"].startswith(
            ("https://www.sec.gov/Archives/edgar/data/","https://data.sec.gov/")),"Check source")
        time.sleep(.75)
        request=Request(r["url"],headers={"User-Agent":"Oracle research "+contact,"Accept-Encoding":"identity"})
        with build_opener(RefuseRedirect()).open(request,timeout=90) as response:
            require(response.status==200,"Check HTTP response")
            raw=response.read(20000001)
        require(0<len(raw)<=20000000,"Review source size")
        with (folder/k).open("xb") as f:
            f.write(raw)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path,nargs="?")
    parser.add_argument("--contact",help="Explicit SEC pull into a new private archive folder")
    args=parser.parse_args()
    if args.contact:
        require(args.archive is not None,"Specify private target")
        download(args.archive,args.contact)
    data=release()
    del data["sha256"]
    if args.archive:
        require(compile_panel(args.archive)==data,"Archive mismatch")
    require(trial(data["test"]["observations"])==data["test"],"Calculation mismatch")
    print(canonical(dict(verdict=data["verdict"],verified="archive" if args.archive else "returns",
                         tradeEligible=False,sha256=PIN)))
