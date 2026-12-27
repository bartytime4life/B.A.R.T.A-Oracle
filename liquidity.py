"""Offline SEC accession replay. USD throughout. No order or account dependencies."""
from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path
import re
import sys

import asset_quality
import credit_study
import distress
from physical import canonical, digest, require

FILE = Path(__file__).parent / "evidence" / "liquidity.json"
PIN = "8d22ef9a48a9448b7ee86ba2aca6492ca19f41a172e87732be315b72a4e51887"
ISSUERS = dict(HTZ=1657853,YELL=716006,SAVE=1498710,PTRA=1820630,DAL=27904,LUV=92380,
               JBLU=1158463,ODFL=878927,JBHT=728535,CAR=723612,AAL=6201,UAL=100517)
EVENTS = dict(HTZ=("2020-05-22","2020-05-26"),YELL=("2023-08-06","2023-08-07"),
              SAVE=("2024-11-18","2024-11-18"),PTRA=("2023-08-07","2023-08-08"))
# Explicit, separately reviewed annotations. Limits below are not permission to draw.
NOTES = {
 "YELL2022": (["availability under our abl facility was $47.7 million", "managed accessibility was $6.7 million",
               "approximately 14% of our outstanding debt at fixed rates","springing maturity","adjusted ebitda of $200.0 million","$ 700.0 million to the company pursuant to the cares act","$93.1 million"],
              dict(facility=6700000,fixedPct=14,warning="Yellow reported $47.7m ABL availability, down from $93.1m. Management would access only $6.7m. Receivable eligibility, reserves and a springing maturity constrain the line. About 14% of debt was fixed. Management expected compliance with the $200m trailing EBITDA covenant. The $700m CARES commitment was existing financing, not new availability.")),
 "SAVE2023": (["300.0 million undrawn and available","minimum liquidity of at least $400.0 million",
               "did not have any outstanding variable-rate long term debt","purchase of property and equipment ( 255,563 )","short-term investment securities 112,501"],
              dict(facility=300000000,investments=112501000,capex=255563000,fixedPct=100,warning="Revolver secured by eligible collateral. Secured notes require $400m daily liquidity under a separate definition. No variable-rate long-term debt reported.")),
 "PTRA2022": (["substantial doubt","covenant default under the senior credit facility",
               "waiver of the minimum liquidity covenant","$170.8 million as of december 31, 2022, which will mature in august 2025",
               "suppliers could impose more onerous terms"],
              dict(warning="Going concern doubt and senior facility covenant default. The convertible liquidity waiver covered the quarter only. $170.8m including PIK due August 2025 unless accelerated. Current carrying value is not a maturity schedule. Supplier prepayment was a risk, not an observed demand.")),
 "HTZ2019": (["senior rcf $ 526 $ 526","total $ 2,802 $ 535","total $ (4,228","net capital expenditures 2019 $ (224 )"],
             dict(facility=526000000,capex=4452000000,warning="Only senior revolver capacity modeled. $2,802m total capacity fell to $535m under borrowing bases, including vehicle and LC lines. Investment proxy includes $4,228m net vehicle purchases and $224m gross nonvehicle spending.")),
 "DAL2020": (["$2.6 billion undrawn and available","capital expenditures 1,879 20 1,899","payroll support program, which totaled $5.6 billion"],
             dict(facility=2600000000,capex=1899000000,warning="Approximately $2.6bn undrawn on revolving facilities. CARES payroll support totaled $5.6bn. Do not add that assistance again.")),
 "DAL2022": (["capital expenditures 6,217 149 6,366"],dict(capex=6366000000,warning="Capital expenditure from consolidated segment totals."))
}
MAT="LongTermDebtMaturitiesRepaymentsOfPrincipal"
STOCK=dict(cash="CashAndCashEquivalentsAtCarryingValue",investments="ShortTermInvestments",
           restricted="RestrictedCashAndCashEquivalents RestrictedCashAndCashEquivalentsAtCarryingValue RestrictedCash RestrictedCashCurrent",
           capacity="LineOfCreditFacilityRemainingBorrowingCapacity",cp="CommercialPaper",
           assets="AssetsCurrent",liabilities="LiabilitiesCurrent",current="LongTermDebtCurrent",
           long="LongTermDebtNoncurrent",payables="AccountsPayableCurrent",receivables="AccountsReceivableNetCurrent")
FLOW=dict(cfo="NetCashProvidedByUsedInOperatingActivities",capex="PaymentsToAcquirePropertyPlantAndEquipment PaymentsToAcquireProductiveAssets",
          revenue="Revenues RevenueFromContractWithCustomerExcludingAssessedTax RevenueFromContractWithCustomerIncludingAssessedTax",
          income="OperatingIncomeLoss",interest="InterestExpense InterestExpenseDebt")
BUCKETS=["InNextTwelveMonths","InYearTwo","InYearThree","InYearFour","InYearFive","AfterYearFive"]
HORIZONS=(30,90,180,365,730)


def document(f,i,cik):
    a=f["accessionNumber"][i]
    return dict(accession=a,accepted=f["acceptanceDateTime"][i],filed=f["filingDate"][i],
                period=f["reportDate"][i],url=credit_study.ROOT+str(cik)+"/"+a.replace("-","")+"/"+f["primaryDocument"][i])


def extract(facts,report):
    """Only consolidated annual facts and same-accession prior comparatives."""
    tags={}
    end=date.fromisoformat(report["period"])
    def value(names, flow=False, prior=False):
        for tag in names.split():
            matches=[]
            for x in facts.get(tag,{}).get("units",{}).get("USD",[]):
                if x["accn"]!=report["accession"] or x["form"]!="10-K" or ("start" in x)!=flow:
                    continue
                day=date.fromisoformat(x["end"])
                if not (350<=(end-day).days<=378 if prior else day==end):
                    continue
                if flow and not 350<=(day-date.fromisoformat(x["start"])).days<=378:
                    continue
                matches.append(x["val"])
            if matches:
                require(len(matches)==1 and type(matches[0]) is int and abs(matches[0])<2**53,tag)
                tags[names.split()[0]]=tag
                return matches[0]
        return None
    r={k:value(v) for k,v in STOCK.items()}
    r.update({k:value(v,True) for k,v in FLOW.items()})
    r["prior"]={k:value(STOCK[k],prior=True) for k in ("cash","assets","liabilities","payables","current","long")}
    r["prior"]["cfo"]=value(FLOW["cfo"],True,True)
    r["schedule"]=[value(MAT+t) for t in BUCKETS]
    require(all(v is None or v>=0 for v in r["schedule"]),"Negative principal")
    r["tags"]={k:v for k,v in tags.items() if k!=v}
    return r


def sector(k):
    if k in ("CAR","HTZ"):
        return "Rental"
    if k in ("YELL","ODFL","JBHT"):
        return "Freight"
    return "Manufacturing" if k=="PTRA" else "Airlines"


FOLLOW = {
    "HTZ": ("2021-07-07","after",["june 30, 2021","emerged from the chapter 11 cases","89,049,029 warrants"],
            "Emergence · June 30, 2021. The plan issued warrants to qualifying former holders. No recovery value inferred."),
    "YELL": ("2023-08-25","after",["debtor-in-possession credit agreement","$17.9 million was drawn","$42.1 million was drawn"],
             "Emergency finance · two postpetition draws of $17.9m and $42.1m. This funding was unavailable to the prepetition screen."),
    "PTRA": ("2024-03-14","after",["march 13, 2024","emerged from the chapter 11 cases","rights attaching or relating thereto were canceled"],
             "Emergence · March 13, 2024. Existing common shares were canceled. Corporate survival and shareholder recovery are different outcomes."),
    "SAVE": ("2025-02-21","plan",["will receive no recovery or distribution","common stock, will be canceled"],
             "Plan terms · no distribution to existing common. This confirmation notice alone does not establish consummation.")
}


def subsequent(f,k,cik,read):
    day,key,tests,summary=FOLLOW[k]
    i,=[i for i,t in enumerate(f["form"]) if t=="8-K" and f["filingDate"][i]==day]
    report=document(f,i,cik)
    text=credit_study.text(read(key,report["url"])).lower()
    require(all(t in text for t in tests),"Review outcome "+k)
    return dict(report,summary=summary)


def companies(root,sources):
    for k,cik in ISSUERS.items():
        def read(suffix,url):
            path=("AA" if k=="AAL" else k)+suffix
            raw=(root/"sec25"/path).read_bytes()
            sources[path]=dict(url=url,sha256=digest(raw))
            return raw
        f=json.loads(read("sub",f"https://data.sec.gov/submissions/CIK{cik:010}.json"))["filings"]["recent"]
        facts=json.loads(read("facts",f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010}.json"))
        require(int(facts["cik"])==cik,"Issuer mismatch")
        event=None
        filings=[i for i,x in enumerate(f["items"]) if "1.03" in x and f["form"][i]=="8-K"]
        if k in EVENTS:
            day,filed=EVENTS[k]
            i=min(filings,key=lambda j:f["filingDate"][j])
            event=document(f,i,cik)
            require(event["filed"]==filed and day<=filed,"Check petition")
            s=credit_study.text(read(filed,event["url"])).lower()
            d=date.fromisoformat(day)
            require(f"{d:%B} {d.day}, {d.year}".lower() in s and "chapter 11" in s,"Petition text")
            event.update(day=day,subsequent=subsequent(f,k,cik,read))
        else:
            require(not filings,"Adjudicate new filing")
        for i,t in enumerate(f["form"]):
            yr=f["reportDate"][i][:4]
            if k=="PTRA" and yr=="2020":
                continue  # pre-combination SPAC
            if t!="10-K" or not "2017"<=yr<="2023" or (event and f["filingDate"][i]>=event["day"]):
                continue
            report=document(f,i,cik)
            require(report["period"]<report["filed"] and
                    report["period"]<report["accepted"][:10],"Check dates")
            r=extract(facts["facts"]["us-gaap"],report)
            key=k+yr
            if key in NOTES:
                checks,note=NOTES[key]
                text=credit_study.text(read(yr,report["url"])).lower()
                require(all(x in text for x in checks),key+" review disclosures")
                if "capex" in note:
                    require(r["capex"] in (None,note["capex"]),key+" capex disagreement")
                r.update(note)
            yield dict(key=key,symbol=k,cik=cik,sector=sector(k),report=report,
                       event=event,through=max(f["filingDate"]),**r)


def lenders(root):
    old=distress.release()
    rates={r["report"]["accession"]:r for r in asset_quality.release()["rows"]}
    for i,r in enumerate(old["rows"]):
        q=rates[r["report"]["accession"]]
        raw=(root/"raw"/q["key"]).read_bytes()
        require(digest(raw)==q["sha256"],"Lender evidence changed")
        label={1171825:"Unrestricted cash and cash equivalents, end of period",
               854711:"Cash",731288:"ASSETS Cash"}.get(r["cik"],"Cash and cash equivalents")
        if r["report"]["filed"]=="1999-03-02":
            label+=", end of year"
        m=re.search(label+r"[.]* \$? ?([0-9,.]+) \$? ?([0-9,.]+)",credit_study.text(raw),re.I)
        require(m is not None,label)
        scale=1000000 if r["cik"] in (1171825,764764,731288) else 1000
        a,b=[int(Decimal(x.replace(",",""))*scale) for x in m.groups()]
        yield dict(name=r["name"],cik=r["cik"],report=r["report"],label=r["label"],cash=[a,b],
                   debt=r["debt"],flags=r["flags"],loss=q["loss"],late=q["late"],field=label,
                   falling=a*r["debt"][1]<b*r["debt"][0],hash=q["sha256"])


def lag(r):
    return (date.fromisoformat(r["event"]["day"])-date.fromisoformat(r["report"]["filed"])).days if r["event"] else None


def target(r,days):
    ahead=lag(r)
    if ahead is not None:
        require(ahead>0,"Non-forward event")
        return ahead<=days
    if (date.fromisoformat(r["through"])-date.fromisoformat(r["report"]["filed"])).days<days:
        return None
    return False


def signals(r):
    cash,prior,flow=r["cash"],r["prior"]["cash"],r["cfo"]
    one,two=r["schedule"][:2]
    fall=None if None in (cash,prior) else cash<prior
    pressure=None if None in (cash,one,two) else one+two>cash
    return dict(cashDown=fall,negativeCfo=None if flow is None else flow<0,
                yearOne=None if None in (one,cash) else one>cash,
                twoYears=pressure,combined=None if None in (fall,pressure) else fall and pressure)


def matrix(pairs):
    tp=fp=fn=tn=missing=0
    for alert,y in pairs:
        if alert is None or y is None:
            missing+=1
        elif y:
            tp+=int(alert)
            fn+=int(not alert)
        else:
            fp+=int(alert)
            tn+=int(not alert)
    def ratio(a,b):
        return a/b if b else None
    return dict(tp=tp,fp=fp,fn=fn,tn=tn,missing=missing,precision=ratio(tp,tp+fp),
                recall=ratio(tp,tp+fn),fpr=ratio(fp,fp+tn),fnr=ratio(fn,tp+fn))


def lender_test(rows):
    def rises(a):
        return None if a is None else a[0]>a[1]
    def rules(r):
        issue=rises(r["late"])
        return dict(strict=all(r["flags"]),two=sum(r["flags"])>=2,problem=issue,loss=rises(r["loss"]),
                    cashDebt=r["falling"],both=issue and r["falling"])
    eligible=[r for r in rows if r["label"]!="Acquisition"]
    common=[r for r in eligible if None not in rules(r).values()]
    return {name:{k:matrix((rules(r)[k],r["label"]=="Chapter 11") for r in cohort)
                  for k in rules(rows[0])} for name,cohort in [("all",eligible),("matched",common)]}


def validation(rows):
    """Company-excluded walk forward. Fixed binary features, no learned thresholds."""
    import math
    cohort=[r for r in rows if None not in signals(r).values() and target(r,365) is not None]
    def fit(train,test,keys,penalty):
        def x(r):
            return [1]+[int(signals(r)[k]) for k in keys]
        cases=[(x(r),int(target(r,365))) for r in train]
        # Each issuer carries the same total weight, even with repeated filings.
        from collections import Counter
        counts=Counter(r["cik"] for r in train)
        weights=[1/counts[r["cik"]]/len(counts) for r in train]
        beta=[0.]*(1+len(keys))
        def prob(v):
            return 1/(1+math.exp(-sum(b*z for b,z in zip(beta,v))))
        for _ in range(300):
            errors=[w*(prob(v)-y) for (v,y),w in zip(cases,weights)]
            beta=[b-.8*(sum(e*v[j] for e,(v,_) in zip(errors,cases))+(penalty*b if j else 0))
                  for j,b in enumerate(beta)]
        return round(prob(x(test)),10)
    predictions=[]
    for r in cohort:
        d=date.fromisoformat(r["report"]["filed"])
        train=[t for t in cohort if t["cik"]!=r["cik"] and
               date.fromisoformat(t["report"]["filed"])+timedelta(days=395)<d and
               (not target(t,365) or t["event"]["filed"]<d.isoformat())]
        if len({target(t,365) for t in train})<2:
            continue
        keys=["negativeCfo","cashDown","twoYears"]
        predictions.append(dict(key=r["key"],actual=target(r,365),train=[t["key"] for t in train],
                                cfo=fit(train,r,keys[:1],.1),ridge=fit(train,r,keys,.1),plain=fit(train,r,keys,0)))
    def summary(key):
        n=len(predictions)
        return dict(brier=sum((p[key]-p["actual"])**2 for p in predictions)/n,
                    mean=sum(p[key] for p in predictions)/n,observed=sum(p["actual"] for p in predictions)/n)
    # Resample entire held-out issuers to preserve dependence within company.
    import random
    rng=random.Random(25)
    groups={}
    for p in predictions:
        groups.setdefault(p["key"][:-4],[]).append((p["ridge"]-p["actual"])**2-(p["cfo"]-p["actual"])**2)
    interval=None
    if len(groups)>1:
        samples=[]
        for _ in range(2000):
            sample=[v for group in rng.choices(list(groups.values()),k=len(groups)) for v in group]
            samples.append(sum(sample)/len(sample))
        samples.sort()
        interval=[samples[49],samples[1949]]
    return dict(issuers=len(groups),deltaInterval=interval,folds=predictions,metrics={k:summary(k) for k in ("cfo","ridge","plain")} if predictions else {})


def evaluate(rows):
    def compare(group,h):
        return {k:matrix((signals(r)[k],target(r,h)) for r in group) for k in signals(rows[0])}
    common=[r for r in rows if None not in signals(r).values()]
    m={str(h):compare(rows,h) for h in HORIZONS}
    for h in HORIZONS:
        for k,s in m[str(h)].items():
            s["leads"]=[[r["key"],lag(r)] for r in rows if signals(r)[k] and target(r,h)]
    return dict(horizons=m,matched=compare(common,365),
                sectors={k:compare([r for r in rows if r["sector"]==k],365) for k in sorted(set(r["sector"] for r in rows))},
                eras={str(year):compare([r for r in rows if year<=int(r["report"]["filed"][:4])<year+2],365)
                      for year in (2018,2020,2022,2024)},model=validation(rows))


def rebuild(root):
    sources={}
    rows=list(companies(root,sources))
    old=list(lenders(root))
    require(len(rows)==len({r["key"] for r in rows})==74,"Review annual coverage")
    return dict(rows=rows,lenders=old,lenderTest=lender_test(old),test=evaluate(rows),sources=sources,
                distressPin=distress.PIN,qualityPin=asset_quality.PIN,tradeEligible=False,verdict="ABSTAIN")


def release():
    raw=FILE.read_bytes()
    require(digest(raw)==PIN,"Review liquidity evidence")
    data=json.loads(raw)
    require(data["distressPin"]==distress.PIN and data["qualityPin"]==asset_quality.PIN,"Review dependencies")
    return dict(data,sha256=PIN)


if __name__=="__main__":
    data=release()
    if len(sys.argv)==2:
        require(canonical(rebuild(Path(sys.argv[1]))).encode()==FILE.read_bytes(),"Replay differs")
    print(canonical(data["test"]["matched"]))
