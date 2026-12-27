"""Offline accounting evidence. Commission extracts are retrospective, never order inputs."""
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

import coverage_lab as lab
from physical import canonical, digest, require

DESIGN="a1614c5af7d0ec5981dd0d27d19b2b7a08997f0ed4d647b588b8fb2af68fb866"
PIN="c4d9e5e0e85d53d40f2918eb13a6b3b7e767662f76d60053c04526e010edec3c"
FILE=lab.ROOT/"evidence/xray.json"
# Keep competing concepts separate. Period 0 is an instant. Other periods are flows.
TAGS={k:(tag,"USD",n==0) for k,(tag,n,_) in lab.CONCEPTS.items()}
for instant,entries in [
    (True,dict(currentAssets="AssetsCurrent",currentLiabilities="LiabilitiesCurrent",
               liabilities="Liabilities",equity="StockholdersEquity",inventory="InventoryNet",
               receivables="AccountsReceivableNetCurrent",payables="AccountsPayableCurrent",
               investments="ShortTermInvestments",restricted="RestrictedCashAndCashEquivalentsCurrent",
               ppe="PropertyPlantAndEquipmentNet",goodwill="Goodwill",
               leases="CapitalLeaseObligationsCurrent",accrued="AccruedLiabilitiesCurrent",
               intangibles="FiniteLivedIntangibleAssetsNet",preferred="PreferredStockValue")),
    (False,dict(sales="SalesRevenueNet",cost="CostOfRevenue",gross="GrossProfit",
                operating="OperatingIncomeLoss",opex="OperatingExpenses",
                research="ResearchAndDevelopmentExpense",sga="SellingGeneralAndAdministrativeExpense",
                pretax="IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                tax="IncomeTaxExpenseBenefit",investing="NetCashProvidedByUsedInInvestingActivities",
                financing="NetCashProvidedByUsedInFinancingActivities",acquisitions="PaymentsToAcquireBusinessesNetOfCashAcquired",
                disposals="ProceedsFromSaleOfPropertyPlantAndEquipment",stockPay="ShareBasedCompensation",
                sharesIssued="ProceedsFromIssuanceOfCommonStock",depreciation="DepreciationDepletionAndAmortization",
                interestPaid="InterestPaidNet",cashChange="CashAndCashEquivalentsPeriodIncreaseDecrease",
                fx="EffectOfExchangeRateOnCashAndCashEquivalents"))]:
    TAGS.update({k:(v,"USD",instant) for k,v in entries.items()})
TAGS.update(eps=("EarningsPerShareBasic","USD/shares",False),
            diluted=("EarningsPerShareDiluted","USD/shares",False),
            weighted=("WeightedAverageNumberOfSharesOutstandingBasic","shares",False),
            weightedDiluted=("WeightedAverageNumberOfDilutedSharesOutstanding","shares",False),
            outstanding=("CommonStockSharesOutstanding","shares",True))
LOOKUP={tag.encode():(k,u.encode(),instant) for k,(tag,u,instant) in TAGS.items()}


def extract(folder,key):
    require(key in lab.KEYS,"Reserved")
    src=folder/(key+".zip")
    require(lab.recovery.sha(src)==lab.release()["sources"][key]["sha256"],"Archive receipt "+key)
    rows=read_package(src,"2010","2016")
    require(len(rows)==lab.release()["sources"][key]["records"],"Roster")
    return rows


def read_package(src,first,until):
    require("2008"<=first<until<="2016","Reserved")
    reports={}
    with zipfile.ZipFile(src) as z:
        with z.open("sub.txt") as f:
            for r in csv.DictReader(io.TextIOWrapper(f,encoding="latin1"),delimiter="\t"):
                if r["form"] not in lab.FORMS or r["countryba"]!="US" or not r["sic"].isdigit() or not 1000<=int(r["sic"])<6000:
                    continue
                if not r["period"] or not (first<=r["period"]<=r["filed"]<until) or not r["accepted"]<until:
                    continue
                acc=r["adsh"]
                require(acc.encode() not in reports and len(acc)==20 and r["accepted"],"Submission")
                reports[acc.encode()]=dict(acc=acc,cik=int(r["cik"]),name=r["name"],form=r["form"],sic=int(r["sic"]),
                    accepted=r["accepted"],filed=r["filed"],end=r["period"],fy=r["fy"],fp=r["fp"],facts={})
        ends={a:r["end"].encode() for a,r in reports.items()}
        with z.open("num.txt") as f:
            require(f.readline().split()[:9]==b"adsh tag version ddate qtrs uom segments coreg value".split(),"Layout")
            for line in f:
                if line[:20] not in ends:
                    continue
                fields=line.rstrip(b"\r\n").split(b"\t",9)
                if len(fields)<9 or fields[1] not in LOOKUP or not fields[2].startswith(b"us-gaap/"):
                    continue
                acc,_,version,end,q,unit,segment,coreg,value=fields[:9]
                k,u,instant=LOOKUP[fields[1]]
                if segment or coreg or not value or end!=ends[acc] or unit!=u:
                    continue
                if q not in ((b"0",) if instant else (b"1",b"2",b"3",b"4")):
                    continue
                amount=Decimal(value.decode("ascii"))
                require(amount.is_finite(),"Nonfinite")
                number=format(amount,"f")
                if "." in number:
                    number=number.rstrip("0").rstrip(".")
                slot=reports[acc]["facts"].setdefault(k+":"+q.decode(),[])
                item=["0" if amount==0 else number,version.decode()]
                if item not in slot:
                    slot.append(item)
    return list(reports.values())


def number(r,concept,q=0):
    items=r["facts"].get(concept+":"+str(q),[])
    vals={Decimal(v) for v,_ in items}
    return next(iter(vals)) if len(vals)==1 else None


def compact(r):
    fp=r["fp"]
    data={k:r[k] for k in ("acc","cik","name","end","accepted","filed","fy","fp","sic","form")}
    for k,(_,_,instant) in TAGS.items():
        n=number(r,k,0 if instant else 1)
        if n is not None and n==int(n) and abs(n)<2**53:
            data[k]=int(n)
    q={"Q1":1,"Q2":2,"Q3":3}.get(fp)
    if q:
        for k in ("cfo","capex","issued","paid"):
            n=number(r,k,q)
            if n is not None and n==int(n) and abs(n)<2**53:
                data[k+"Ytd"]=int(n)
    return data


def ratio(a,b):
    if a is None or b is None or b<=0:
        return None
    return str((Decimal(a)/Decimal(b)).quantize(Decimal("0.000001")))


def metrics(r):
    def diff(a,b):
        if r.get(a) is not None and r.get(b) is not None:
            return r[a]-r[b]
    return dict(current=ratio(r.get("currentAssets"),r.get("currentLiabilities")),
                working=diff("currentAssets","currentLiabilities"),cashCoverage=ratio(r.get("cash"),r.get("due")),
                interestCover=ratio(r.get("operating"),r.get("interest")),
                margin=ratio(r.get("operating"),r.get("revenue")),
                freeCash=diff("cfo","capex") if r.get("capex",-1)>=0 else None,
                balanceDifference=diff("assets","balance"))


def screen(rows):
    prior=lab.recovery.PRIOR|{x["cik"] for s in lab.release()["studies"] for x in s["signals"]}
    periods=Counter((r["cik"],r["end"]) for r in rows)
    groups=defaultdict(list)
    signals=[]
    for r in sorted(rows,key=lambda x:x["end"]):
        if r["cik"] not in prior:
            groups[r["cik"]].append(r)
    for cik,history in sorted(groups.items()):
        for r in history:
            if not ("2011"<=r["end"]<"2015" and periods[cik,r["end"]]==1 and r["fp"] in ("Q1","Q2")
                    and r["fy"].isdigit() and r.get("cfo",0)<0 and r.get("due",0)>0 and r.get("cash",-1)>=0):
                continue
            start=date.fromisoformat(r["end"])
            matches=[x for x in history if 77<=(date.fromisoformat(x["end"])-start).days<=105]
            f=matches[0] if len(matches)==1 else None
            if f and (f["accepted"]<=r["accepted"] or f["fy"]!=r["fy"] or f["fp"]!={"Q1":"Q2","Q2":"Q3"}[r["fp"]]):
                f=None
            outcome=f.get("cfo") if f else None
            signals.append(dict(cik=cik,acc=r["acc"],end=r["end"],name=r["name"],accepted=r["accepted"],
                                cash=r["cash"],due=r["due"],cfo=r["cfo"],covered=r["cash"]>=r["due"],
                                follow=f["acc"] if f else None,nextCfo=outcome,
                                positive=None if outcome is None else outcome>0))
            break
    stats=[]
    for later in (False,True):
        part=[s for s in signals if s["end"].startswith("2014")==later]
        stats.append([lab.recovery.rate([s for s in part if arm is None or s["covered"]==arm])
                      for arm in (True,False,None)])
    return signals,stats


def audit(folder):
    quarter=[]
    byform=defaultdict(Counter)
    counts=Counter()
    issues=[]
    hashes={}
    annual=[]
    for key in lab.KEYS:
        hashes[key]=lab.recovery.sha(folder/key)
        with (folder/key).open(encoding="utf8") as f:
            for line in f:
                r=json.loads(line)
                a=byform[r["form"]]
                a["indexed"]+=1
                a["withFacts"]+=bool(r["facts"])
                a["raw"]+=sum(map(len,r["facts"].values()))
                a["conflicts"]+=sum(len({v for v,t in pairs})>1 for pairs in r["facts"].values())
                if r["form"]=="10-K":
                    annual.append(r)
                if r["form"]!="10-Q":
                    continue
                c=compact(r)
                quarter.append(c)
                for k in ("cfo","cfoYtd","assets","due","cash","issuedYtd","paidYtd","operating","revenue","sales"):
                    counts[k]+=k in c
                m=metrics(c)
                for k,v in m.items():
                    counts[k]+=v is not None
                if m["balanceDifference"]:
                    issues.append({k:c[k] for k in ("acc","name","cik","end","assets","balance")})
    require({k:v["indexed"] for k,v in byform.items()}==lab.release()["forms"],"Incomplete population")
    signals,stats=screen(quarter)
    # Audit earlier flags without changing the original database or silently repairing totals.
    previous=[]
    for r in annual:
        a,b=number(r,"assets"),number(r,"balance")
        if a is not None and b is not None and a!=b:
            previous.append(dict(cik=r["cik"],name=r["name"],acc=r["acc"],end=r["end"],difference=str(a-b)))
    return dict(forms=byform,counts=counts,entities=len(set(r["cik"] for r in quarter)),signals=signals,
                study=stats,hashes=hashes,exceptions=issues,previous=previous,protocol=DESIGN,tradeEligible=False)


def release():
    import zlib,base64
    raw=FILE.read_bytes()
    require(digest(raw)==PIN and digest((lab.ROOT/"docs/XRAY-PROTOCOL.md").read_bytes().replace(b"\r\n",b"\n"))==DESIGN,"X-ray receipts")
    data=json.loads(zlib.decompress(base64.b64decode(json.loads(raw)["payload"])))
    require(data["protocol"]==DESIGN and data["tradeEligible"] is False and data["tags"]==json.loads(canonical(TAGS)),"X-ray definition")
    return data


def cache_files(cache,archives,data):
    cache.mkdir(parents=True,exist_ok=True)
    for key in lab.KEYS:
        p=cache/key
        if not p.exists():
            require(archives is not None,"Need original archive "+key)
            content=b"".join((canonical(r)+"\n").encode() for r in extract(archives,key))
            require(digest(content)==data["hashes"][key],"Extraction drift "+key)
            with p.open("xb") as f:
                f.write(content)
        require(lab.recovery.sha(p)==data["hashes"][key],"Cache mismatch "+key)


def create(base,target,cache,data):
    with closing(sqlite3.connect(base.resolve().as_uri()+"?mode=ro",uri=True)) as src:
        require(src.execute("pragma user_version").fetchone()==(6,) and
                dict(src.execute("select * from policy_receipt"))["coverage"]==lab.PIN,"Expected v6")
        target.touch(exist_ok=False)
        try:
            with closing(sqlite3.connect(target)) as db:
                src.backup(db)
                populate(db,cache,data)
        except BaseException:
            target.unlink()
            raise


def populate(db,cache,data):
    db.executescript("""
    PRAGMA foreign_keys=ON;
    BEGIN;
    CREATE TABLE xray_tag(concept TEXT PRIMARY KEY,tag TEXT,unit TEXT,instant INTEGER) STRICT;
    CREATE TABLE xray_report(accession TEXT PRIMARY KEY REFERENCES submission,fy TEXT,fp TEXT,facts TEXT CHECK(json_valid(facts))) STRICT;
    CREATE VIEW xray_fact AS
      SELECT r.accession,t.concept,t.tag,t.unit,cast(substr(f.key,instr(f.key,':')+1) AS INTEGER) AS quarters,
      json_extract(v.value,'$[0]') AS amount_text,json_extract(v.value,'$[1]') AS taxonomy
      FROM xray_report r,json_each(r.facts) f,json_each(f.value) v
      JOIN xray_tag t ON t.concept=substr(f.key,1,instr(f.key,':')-1);
    CREATE TABLE xray_quarter(accession TEXT PRIMARY KEY REFERENCES submission,cfo INTEGER,cfo_ytd INTEGER,
       working INTEGER,current_ratio TEXT,cash_coverage TEXT,interest_cover TEXT,margin TEXT,free_cash INTEGER,balance_difference INTEGER) STRICT;
    CREATE TABLE xray_signal(cik INTEGER PRIMARY KEY,accession TEXT REFERENCES submission,follow TEXT REFERENCES submission,
       covered INTEGER,next_cfo INTEGER) STRICT;
    CREATE TABLE xray_review(accession TEXT PRIMARY KEY REFERENCES submission,status TEXT,detail TEXT) STRICT;
    PRAGMA user_version=7;
    """)
    roster={a:tuple(row) for a,*row in db.execute("select * from submission")}
    with db:
        db.executemany("insert into xray_tag values(?,?,?,?)",[(k,*v) for k,v in TAGS.items()])
        for key in lab.KEYS:
            require(lab.recovery.sha(cache/key)==data["hashes"][key],"Cache drift")
            with (cache/key).open(encoding="utf8") as f:
                for line in f:
                    r=json.loads(line)
                    a=r["acc"]
                    require(roster.pop(a)==(key,r["cik"],r["name"],r["sic"],r["form"],date.fromisoformat(r["end"]).isoformat(),r["filed"],r["accepted"]),"Roster drift "+a)
                    db.execute("insert into xray_report values(?,?,?,?)",(a,r["fy"],r["fp"],canonical(r["facts"])))
                    if r["form"]=="10-Q":
                        c=compact(r)
                        m=metrics(c)
                        db.execute("insert into xray_quarter values(?,?,?,?,?,?,?,?,?,?)",
                                   (a,c.get("cfo"),c.get("cfoYtd"),m["working"],m["current"],m["cashCoverage"],
                                    m["interestCover"],m["margin"],m["freeCash"],m["balanceDifference"]))
        require(not roster,"Missing submissions")
        db.executemany("insert into xray_signal values(?,?,?,?,?)",[(s["cik"],s["acc"],s["follow"],s["covered"],s["nextCfo"]) for s in data["signals"]])
        db.executemany("insert into xray_review values(?,?,?)",[(s["acc"],s["status"],canonical(s)) for s in data["reviews"]])
        db.executemany("insert into policy_receipt values(?,?)",[("xray",PIN),("xray_design",DESIGN),*data["hashes"].items()])
        require(db.execute("pragma integrity_check").fetchall()==[("ok",)] and not db.execute("pragma foreign_key_check").fetchall(),"Integrity")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for flag in ("base","create","archive","cache"):
        ap.add_argument("--"+flag,type=Path,required=flag!="archive")
    args=ap.parse_args()
    d=release()
    cache_files(args.cache,args.archive,d)
    for k,v in audit(args.cache).items():
        require(canonical(v)==canonical(d[k]),"Audit mismatch "+k)
    create(args.base,args.create,args.cache,d)
    print("Verified v7",args.create,PIN)
