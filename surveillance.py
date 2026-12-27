"""Offline disclosure triage and single-landmark research. No investment actions."""
from datetime import date
import json
from pathlib import Path
import re
import statistics

import credit_study
import filings
import liquidity
import quarterly
from physical import canonical, digest, require

PIN = "cfac9e3923a6a048d6be4b1b872a7e5a3d30603849053a07137242ffbf881640"
FILE = Path(__file__).parent / "evidence" / "surveillance.json"
DAY = "2026-12-26"
# Candidates only. Repeated mentions, hypothetical risks and negation are possible.
PATTERNS = {
    "Going concern": r"going concern|substantial doubt",
    "Covenants": r"covenant|waiver of|forbearance",
    "Debt terms": r"maturity date|refinanc|credit (?:agreement|facility)|revolving loans?",
    "Liquidity": r"liquidity|additional financing|borrowing base",
    "Restructuring": r"chapter 11|bankruptcy|restructuring|debtor.in.possession",
    "Equity": r"dilut|convertible notes|at.the.market offering",
    "Listing": r"delist|continued listing",
    "Reporting": r"restatement|non.reliance|change in registrant.s certifying",
    "Default": r"event of default|acceleration of",
    "Alternatives": r"strategic alternatives|strategic review",
}
CASES = {"CVNA": (1690820, [-2351, -80, 990]),
         "CCL": (815097, [-4379, 1956, 3574]),
         "RCL": (884887, [-766, 2878, 4106])}


def terms(raw):
    text = credit_study.text(raw).lower()
    require(len(text)>250 and "securities and exchange commission" in text, "Inspect document")
    return {k:len(re.findall(pattern,text)) for k,pattern in PATTERNS.items()
            if re.search(pattern,text)}


def recoveries(root):
    rows=[]
    for symbol,(cik,series) in CASES.items():
        index=(root/(symbol+"sub")).read_bytes()
        data=json.loads(index)
        require(int(data["cik"])==cik, "CIK")
        f=data["filings"]["recent"]
        def annual(year):
            i,=[i for i,t in enumerate(f["form"]) if t=="10-K" and f["reportDate"][i].startswith(year)]
            report=liquidity.document(f,i,cik)
            raw=(root/(symbol+year)).read_bytes()
            report["sha256"]=digest(raw)
            return report,credit_study.text(raw).lower()
        report,text=annual("2024")
        amounts=" ".join(f"( {-v:,} )" if v<0 else f"{v:,}" for v in reversed(series))
        require("operating income (loss) "+amounts in text,"Review operating income")
        row=dict(symbol=symbol,report=report,operatingMillions=series,indexHash=digest(index))
        if symbol=="RCL":
            original,first=annual("2022")
            require("operating loss ( 763,976 )" in first,"Check earlier vintage")
            row.update(original=original,originalThousands=-763976)
        rows.append(row)
    return rows


def scan(root):
    records=[]
    sources={}
    for symbol in quarterly.SYMBOLS:
        raw=(root/(symbol+"sub")).read_bytes()
        sources[symbol]=digest(raw)
        pending=quarterly.watch(quarterly.release(),symbol,DAY,raw)["pending"]
        prior={}
        for r in pending:
            a=r["accession"]
            path=root/a
            item=dict(symbol=symbol,accession=a,day=r["filingDate"],accepted=r["acceptedRaw"],
                      form=r["form"],url=r["primaryUrl"],index=r["indexUrl"],state="ABSTAIN")
            records.append(item)
            form=r["form"]
            if not path.exists():
                item["missing"]=True
                prior.pop(form,None)
                continue
            doc=path.read_bytes()
            counts=terms(doc)
            item.update(sha256=digest(doc),counts=counts,state="INVESTIGATE" if counts else "ABSTAIN")
            if form in prior:
                prev=prior[form]
                item.update(previous=prev["accession"],
                            added=sorted(counts.keys()-prev["counts"].keys()),
                            removed=sorted(prev["counts"].keys()-counts.keys()))
            prior[form]=item
            if a=="0000950142-24-000680":
                require("all of the existing shares" in credit_study.text(doc) and
                        "were canceled and such equity interests" in credit_study.text(doc),"Cancellation")
                item["finding"]="Existing common shares cancelled. Recovery value not inferred."
            if a=="0001193125-24-176765":
                require("automatically shortened to June 21, 2025 or February 13, 2026" in credit_study.text(doc),"Check triggers")
                item["finding"]="Spirit extended the revolver to September 30, 2026 subject to earlier expirations on June 21, 2025 or February 13, 2026 if specified note refinancing conditions failed."
            if a in ("0001498710-24-000212","0001498710-24-000214"):
                require("approximately $519 million" in credit_study.text(doc),"Check expected sale")
                stage="Term sheet" if a.endswith("212") else "Purchase agreement"
                item["finding"]=stage+" for the same 23 aircraft. Expected $519m gross. Do not add the two announcements or count cash received."
    exhibits=[]
    for key,acc,name,anchor in [
            ("plan","0000950142-24-000649","eh240455703_ex0201.htm","Class 8 (Interests in TopCo) and Class 9 (Section 510(b) Claims) are receiving no distribution"),
            ("notice","0000950142-24-000680","eh240457480_ex9901.htm","March 13, 2024 , the Effective Date of the Plan occurred")]:
        doc=(root/key).read_bytes()
        require(anchor in credit_study.text(doc),"Check Proterra exhibit")
        source=next(x for x in records if x["accession"]==acc)
        exhibits.append(dict(accession=acc,url=source["url"].rsplit("/",1)[0]+"/"+name,sha256=digest(doc)))
    return dict(exhibits=exhibits,records=records,sources=sources,asOf=DAY,recoveries=recoveries(root),
                quarterly=quarterly.PIN,annual=liquidity.PIN,tradeEligible=False)


def study():
    # Fixed year across issuers, no outcome-dependent choice of last annual report.
    rows=[r for r in liquidity.release()["rows"] if r["report"]["period"]=="2022-12-31"
          and r["report"]["filed"].startswith("2023")]
    require(len(rows)==len({r["cik"] for r in rows}),"Repeated issuer")
    results={}
    for horizon in (30,60,90,180,365,730):
        samples=[]
        for r in rows:
            old=r["prior"]["cfo"]
            down=None if None in (old,r["cfo"]) else r["cfo"]<old
            rules=liquidity.signals(r)
            rules["flowDown"]=down
            rules["dual"]=None if None in (down,rules["cashDown"]) else down and rules["cashDown"]
            samples.append(dict(symbol=r["symbol"],report=r["report"],rules=rules,
                                target=liquidity.target(r,horizon),lag=liquidity.lag(r)))
        summary={}
        for key in samples[0]["rules"]:
            stats=liquidity.matrix((s["rules"][key],s["target"]) for s in samples)
            leads=[s["lag"] for s in samples if s["target"] and s["rules"][key]]
            stats["medianDays"]=statistics.median(leads) if leads else None
            n=stats["tp"]+stats["fn"]
            if n:
                p=stats["recall"]
                z=1.96
                radius=z*(p*(1-p)/n+z*z/(4*n*n))**.5
                stats["interval"]=[max(0,min(1,(p+z*z/(2*n)+sign*radius)/(1+z*z/n))) for sign in (-1,1)]
            summary[key]=stats
        results[str(horizon)]=dict(samples=samples,summary=summary)
    return results


def release():
    raw=FILE.read_bytes()
    require(digest(raw)==PIN,"Surveillance receipt")
    data=json.loads(raw)
    require(data["annual"]==liquidity.PIN and data["quarterly"]==quarterly.PIN,"Check dependencies")
    return dict(data,sha256=PIN,study=study())


if __name__=="__main__":
    import sys
    if len(sys.argv)==2:
        require(digest(canonical(scan(Path(sys.argv[1]))).encode())==PIN,"Replay mismatch")
    print(canonical(release()["study"]["365"]["summary"]))
