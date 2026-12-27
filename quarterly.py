"""Reviewed credit disclosures and a read-only SEC submissions change detector."""
import argparse
from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path
import re
import time

import credit_study
import filings
import liquidity
from physical import canonical, digest, require

FILE = Path(__file__).parent / "evidence" / "quarterly.json"
PIN = "f8ae22eb18d38ad0df4cd8dd5290d221738245f9d727efb56e7825110aeae958"
SYMBOLS = ("YELL", "JBHT", "SAVE", "PTRA")
# USD millions as printed, in the same agreement's trailing twelve-month definition.
YELLOW = {
    "2022-03-31": ("341.4", "150.0", "52.0 13.2 341.4 171.0"),
    "2022-06-30": ("406.7", "200.0", "145.9 82.9 197.9 96.1 406.7 216.0"),
    "2022-09-30": ("401.7", "200.0", "90.6 94.4 288.5 190.5 401.7 248.4"),
    "2022-12-31": ("343.1", "200.0", "343.1 306.0 191.9"),
    "2023-03-31": ("325.4", "200.0", "34.3 52.0 325.4 341.4"),
    "2023-06-30": ("184.0", "200.0", "4.5 145.9 38.8 197.9 184.0 406.7")
}
# Changes keyed by filing day, never by an amendment's earlier effective date.
# Obligation IDs let a newer disclosure replace only the same obligation.
TERMS = {
    "YELL2023-03-31": (
        ["567.4 million in debt due june 30, 2024", "729.4 million in debt due september 30, 2024"],
        {"Term debt · $567.4m":"2024-06-30","Treasury debt · $729.4m":"2024-09-30"},
        "Two separate refinancing needs. No assumed rollover."),
    "YELL2023-07-10": (
        ["effective as of june 30, 2023","waiver of the minimum consolidated ebitda",
         "june 30, 2023 and september 30, 2023","liquidity to fall below 35.00 million",
         "ust credit agreements for the covenant testing period ending on june 30, 2023"],
        {"Weekly reporting starts":"2023-07-12","Last term loan waiver test":"2023-09-30"},
        "Term loan EBITDA tests waived for June and September. Treasury waiver covers June only. New $35m liquidity minimum. Contract-defined liquidity is unavailable. Weekly reporting starts July 12."),
    "SAVE2024-06-30": (
        ["refinanced by september 20, 2024","revert to december 31, 2024","300.0 million revolving credit facility"],
        {"Notes extension test":"2024-09-20","Conditional processor expiry":"2024-12-31"},
        "Processor agreement can expire early if the specified portion of notes is not extended or refinanced."),
    "SAVE2024-09-10": (
        ["from september 20, 2024 to october 21, 2024","december 31, 2024"],
        {"Notes extension test":"2024-10-21"},
        "Processor amendment moved the extension test. No evidence of completed refinancing."),
    "SAVE2024-10-18": (
        ["from october 21, 2024 to december 23, 2024","from december 31, 2024 to march 3, 2025",
         "borrowed the entire available amount of 300.0 million"],
        {"Notes extension test":"2024-12-23","Conditional processor expiry":"2025-03-03"},
        "Both dates moved. Spirit also reported drawing all $300m available on October 15."),
    "PTRA2023-04-03": (
        ["maturity date of the cowen amended notes to august 4, 2028"],
        {"Cowen amended notes":"2028-08-04"},
        "Only the amended notes are covered by this extension."),
    "PTRA2023-03-31": (
        ["minimum liquidity of 125.0 million", "through and including may 31, 2024","except with respect to 3.5 million"],
        {"Temporary liquidity terms end":"2024-05-31"},
        "Amended $125m quarter-end liquidity minimum. Cash alone cannot establish compliance. The $3.5m exception still requires review."),
    "PTRA2023-05-24": (
        ["original aggregate principal amount of 3.5 million","august 4, 2028"],
        {"GenIM note · $3.5m":"2028-08-04"},
        "Separate amendment extended the remaining GenIM note."),
    "JBHT2025-03-13": (
        ["750 million in aggregate principal","will mature on march 15, 2030"],
        {"Senior notes · $750m":"2030-03-15"},"Senior notes issued. Redemption options are not scheduled repayments."),
    "JBHT2025-12-02": (
        ["expiring november 25, 2030","would mature on november 25, 2028"],
        {"Revolver expiry":"2030-11-25","Term loans if funded":"2028-11-25"},
        "Amended facility. Optional extensions are excluded.")
}


def usd(s):
    return int(Decimal(s)*1000000)


def normalize(raw):
    return " ".join(credit_study.text(raw).lower().replace("$","").split())


def parse(key, raw):
    s=normalize(raw)
    fields={}
    if key in TERMS:
        checks,dates,note=TERMS[key]
        require(all(v in s for v in checks),"Review terms "+key)
        fields.update(dates=dates,note=note)
    if key.startswith("YELL") and key[4:] in YELLOW:
        value,floor,series=YELLOW[key[4:]]
        require("adjusted ebitda "+series in s and "consolidated ebitda" in s and
                ("adjusted ebitda of "+floor+" million" in s or
                 "maintain at least "+floor+" million in adjusted ebitda" in s),key+" EBITDA basis")
        matches=re.findall(r"our availability under our abl facility was ([\d.]+) million, and our managed accessibility (?:\(as defined below\) )?was ([\d.]+) million\..{0,240}?our ([\d.]+) million of outstanding letters of credit",s)
        require(matches,key+" ABL")
        avail,managed,lc=map(usd,matches[0])
        require(0<=managed<=avail and lc>=0,"Invalid credit balances")
        fields.update(metric=usd(value),floor=usd(floor),availability=avail,managed=managed,letters=lc,
                      netBaseProxy=avail+lc)
    elif key.startswith("JBHT") and key not in TERMS:
        require("line of credit authorizes us to borrow up to 1.0 billion" in s and
                "with all covenants and financial ratios" in s,key+" facility")
        m=re.search(r"we had (no|[\d.]+ million) outstanding (?:balance )?on the revolving line of credit",s)
        require(m,key+" usage")
        drawn=0 if m[1]=="no" else usd(m[1].split()[0])
        require(0<=drawn<=10**9,"Invalid usage")
        fields.update(drawn=drawn,unused=10**9-drawn,note="Compliance reported. Nominal unused commitment is the limit less drawings, before any other restrictions. Actual drawability and numeric covenant margin remain unverified.")
    elif key in ("SAVE2024-03-31","SAVE2024-06-30"):
        require("300.0 million revolving credit facility" in s and "undrawn and available" in s,key)
        fields.update(unused=usd("300"))
    elif key=="SAVE2024-10-18":
        fields.update(unused=0,drawn=usd("300"))
    if key=="PTRA2023-03-31":
        fields.update(liquidityFloor=usd("125"))
    if key=="YELL2023-07-10":
        fields.update(liquidityFloor=usd("35"))
    require(fields,key)
    return fields


def rebuild(root):
    sources={}
    items=[]
    for k in SYMBOLS:
        cik=liquidity.ISSUERS[k]
        raw=(root/(k+"sub")).read_bytes()
        sub=json.loads(raw)
        require(int(sub["cik"])==cik,k)
        sources[k]=dict(url=filings.endpoint(filings.cik10(cik)),sha256=digest(raw))
        f=sub["filings"]["recent"]
        for i,form in enumerate(f["form"]):
            filed,period=f["filingDate"][i],f["reportDate"][i]
            key=k+(filed if form=="8-K" else period)
            if form=="8-K":
                if key not in TERMS or not f["items"][i]:
                    continue
            elif form in ("10-K","10-Q"):
                if not ((k=="YELL" and period in YELLOW) or (k=="JBHT" and "2023"<=period<="2026-09-30")
                        or key in TERMS or key=="SAVE2024-03-31"):
                    continue
            else:
                continue
            report=liquidity.document(f,i,cik)
            name=("YELL2022" if k=="YELL" else k+filed) if form=="10-K" else key
            doc=(root/name).read_bytes()
            require(period<=filed and report["accepted"][:10]>=period,key)
            items.append(dict(key=key,file=name,symbol=k,form=form,report=report,
                              sha256=digest(doc),**parse(key,doc)))
    # Only genuine petition dates from the original 8-K review, never period dates.
    for k in ("YELL","SAVE","PTRA"):
        event=next(x["event"] for x in liquidity.release()["rows"] if x["symbol"]==k)
        items.append(dict(key=k+"petition",symbol=k,form="8-K",petition=event["day"],
                          report={x:event[x] for x in ("url","accession","filed","accepted","period")},
                          sha256=liquidity.release()["sources"][k+event["filed"]]["sha256"],
                          note="Chapter 11 petition disclosed. Earlier contractual deadlines are suspended from this monitor."))
    require(set(TERMS)<={x["key"] for x in items} and len({x["key"] for x in items})==len(items),"Review inventory")
    return dict(items=sorted(items,key=lambda x:x["report"]["accepted"]),source=sources,
                annualPin=liquidity.PIN,tradeEligible=False)


def release():
    raw=FILE.read_bytes()
    require(digest(raw)==PIN,"Review quarterly release")
    d=json.loads(raw)
    require(d["annualPin"]==liquidity.PIN,"Stale outcomes")
    return dict(d,sha256=PIN)


def visible(item,day):
    r=item["report"]
    return max(r["filed"],r["accepted"][:10])<=day


def review(data,symbol,day):
    """End-of-day UTC replay. No backdating later amendments or reported outcomes."""
    cutoff=date.fromisoformat(day)
    require(symbol in SYMBOLS and cutoff.isoformat()==day,"Invalid review")
    history=[]
    deadlines={}
    last=None
    closed=False
    waived=False
    for x in data["items"]:
        if x["symbol"]!=symbol or not visible(x,day):
            continue
        r=x["report"]
        closed=closed or "petition" in x
        waived=waived or x["key"]=="YELL2023-07-10"
        row=dict(x)
        if "metric" in x:
            row["margin"]=x["metric"]-x["floor"]
            row["test"]="Measured"
            if waived and r["period"]=="2023-06-30":
                row["test"]="Waived"
            elif waived and r["period"]=="2023-09-30":
                row["test"]="Term loan only · review Treasury test"
            if last:
                for k in ("netBaseProxy","availability","managed","margin"):
                    row[k+"Change"]=row[k]-last[k]
            last=row
        row["outcomeKnown"]=closed
        history.append(row)
        for label,due in x.get("dates",{}).items():
            days=(date.fromisoformat(due)-cutoff).days
            deadlines[label]=dict(label=label,due=due,days=days,report=r,
                                  band=next((b for b in (30,90,180,365) if 0<=days<=b),None))
    age=(cutoff-date.fromisoformat(history[-1]["report"]["filed"])).days if history else None
    dates=[] if closed else sorted(deadlines.values(),key=lambda x:x["due"])
    alerts=[]
    if last and not closed:
        if waived:
            alerts.append("Waiver changes test basis")
        elif last["margin"]<0:
            alerts.append("Negative calculated margin")
        if last.get("marginChange",0)<0:
            alerts.append("Headroom narrowed")
        if last.get("netBaseProxyChange",0)<0:
            alerts.append("Net capacity proxy declined")
        if last.get("managedChange",0)<0:
            alerts.append("Managed access declined")
    if any(x["days"]<=90 for x in dates):
        alerts.append("Check near or elapsed deadlines")
    if history and history[-1].get("unused")==0:
        alerts.append("No unused commitment reported")
    if history and "liquidityFloor" in history[-1]:
        alerts.append("Defined liquidity needs review")
    state="ABSTAIN" if closed or age is None or age>120 else "INVESTIGATE" if alerts else "ANSWER"
    return dict(symbol=symbol,asOf=day,age=age,state=state,alerts=alerts,closed=closed,
                history=history,deadlines=dates,tradeEligible=False)


def timeline():
    data=release()
    frames=[]
    for item in data["items"]:
        day=max(item["report"]["filed"],item["report"]["accepted"][:10])
        frame=review(data,item["symbol"],day)
        frame["item"]=frame.pop("history")[-1]
        frames.append(frame)
    return dict(frames=frames,sha256=data["sha256"],tradeEligible=False)


def watch(data,symbol,day,raw):
    result=review(data,symbol,day)
    index,_=filings.index(raw,str(liquidity.ISSUERS[symbol]),day+"T23:59:59Z")
    seen={x["report"]["accession"] for x in result["history"]}
    # Flag gaps as well as new filings. A reviewed later quarter cannot silently
    # clear an unreviewed 8-K, amendment or contractual change.
    start=result["history"][0]["report"]["filed"] if seen else day
    pending=[r for r in index["rows"] if r["filingDate"]>=start and r["accession"] not in seen]
    result.update(pending=pending,submissionsSha256=digest(raw),release=data["sha256"])
    if pending:
        result["state"]="ABSTAIN"
        result["alerts"].append("Unreviewed SEC filings")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of",required=True,help="UTC day YYYY-MM-DD")
    parser.add_argument("--symbol",choices=SYMBOLS)
    source=parser.add_mutually_exclusive_group()
    source.add_argument("--archive",type=Path,help="Replay original files and check pinned submission indexes")
    source.add_argument("--submissions",type=Path,help="Scan local SYMBOLsub files without changing reviewed figures")
    source.add_argument("--refresh",type=Path,help="Opt in to SEC submissions download and archive receipts")
    args=parser.parse_args()
    data=release()
    if args.archive:
        require(canonical(rebuild(args.archive)).encode()==FILE.read_bytes(),"Archive mismatch")
    results=[]
    for symbol in ([args.symbol] if args.symbol else SYMBOLS):
        if args.refresh:
            receipt=filings.ingest(str(liquidity.ISSUERS[symbol]),"capture",args.refresh,online=True)
            raw=filings.read_limited(args.refresh/receipt["folder"]/"submissions.json")
            result=watch(data,symbol,args.as_of,raw)
            result["receipt"]=receipt
            time.sleep(.5)
        elif args.archive or args.submissions:
            result=watch(data,symbol,args.as_of,((args.archive or args.submissions)/(symbol+"sub")).read_bytes())
        else:
            result=review(data,symbol,args.as_of)
        if result.get("pending"):
            from preservation import reconcile
            result=reconcile(result)
        results.append(result)
    print(canonical(results))
