"""Within-filing credit quality comparisons. No market or execution dependencies."""
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
import json
import re
import sys

import credit_study
import distress
from physical import canonical, digest, require

FILE = Path(__file__).parent / "evidence" / "asset-quality.json"
PIN = "ac6d5b9c1e31db34dc799018063e4da0c13483f3190352e92a9063e8b876b597"
JD = "https://data.sec.gov/submissions/CIK0000027673.json"
# Reviewed indicators, current then prior. Require the printed context and
# values in the matching original filing before accepting a new release.
EXITS = {
    "2008-02-29": ("net credit losses as a percentage of average finance receivables 0.45 % 0.45 %",
                   "percentage of finance receivables 2.20 % 1.40 %"),
    "2009-03-02": ("net credit losses as a percentage of average finance receivables 0.90 % 0.35 %",
                   "percentage of finance receivables 2.71 % 0.90 %"),
    "2001-09-07": ("net charge-offs as a percentage of average net financed assets 0.76 % 0.64 %",
                   "total delinquencies 117.9 5.2 115.6 5.8"),
    "2002-10-15": ("net charge-offs as a percentage of average net financed assets 0.89 % 0.76 %",
                   "total delinquencies 139.1 9.8 41.3 3.1 180.4 6.8"),
    "1999-03-02": ("net write-offs as a percentage of average managed assets(2).......... 0.60% 0.54%",
                   "nonaccruing assets as a % of ending managed assets(5).... 2.0% 2.1%"),
    "2000-03-07": ("net write-offs as a percentage of average managed assets (excluding participations sold) 0.48% 0.60%",
                   "nonaccruing assets as a % of ending managed assets (4) 2.2% 2.0%"),
    "2008-09-26": ("loss ratio 0.16% 0.01%", "delinquent finance receivables 1.18 0.46"),
    "2009-09-28": ("loss ratio 0.43% 0.16%", "delinquent finance receivables 2.47 1.18"),
    "2020-03-13": ("ratio of net charge-offs to average total finance receivables (1) 2.18 % 1.93 %",
                   "greater than 60 days past due (3) 0.85 % 0.65 %"),
    "2021-03-05": ("ratio of net charge-offs to average total finance receivables (5) 3.43 % 2.18 %",
                   "greater than 60 days past due (7) 0.77 % 0.85 %")
}
N = r"(\d*\.\d+)"


def capture(s, pattern):
    m = re.search(pattern, s)
    require(m is not None, "Review source field "+pattern)
    return m.groups()


def indicators(s, name, report):
    day = report["filed"]
    if name == "Cat Financial":
        # Dollar losses are intentionally excluded from all rate tests.
        late = capture(s, r"past dues were "+N+r" percent.{0,130}?"+N+r" percent at the end of "+str(int(report["period"][:4])-1))
        loss = None
        if report["period"][:4] <= "2014":
            loss = capture(s, "full-year "+report["period"][:4]+" write-offs, net of recoveries, were "+N+
                           " percent of average annual retail portfolio, compared with "+N)
        return loss, late, "Past due"
    if name == "PACCAR Financial":
        loss, late = capture(s, r"ratios: charge.offs, net of recoveries .{0,85}?\) (.{1,22}?) allowance for .{0,180}?past due over 30 days,? .{0,110}?\) (.{1,22}?% .{1,9}?%)")
        def rates(x):
            values = re.findall(r"(\(?\d*\.\d+\)?)%",x.replace(" ",""))
            require(len(values)==2,"PACCAR rate pair")
            return [v.replace("(","-").replace(")","") for v in values]
        if "—" in loss or loss.count("%") != 2:
            require(report["period"][:4] in ("2013","2014","2021"),"Review missing rate")
            return None,rates(late),"Over 30 days"
        return rates(loss),rates(late),"Over 30 days"
    if name == "John Deere Capital":
        if day[:4] <= "2014":
            loss = capture(s,r"total net write-offs as a percentage of average receivables "+N+r" % "+N)
        else:
            cell = r"\$ \( ?[\d.]+ ?\) \( ?"+N+r" ?\) %"
            loss = capture(s,"total net write-offs "+cell+" "+cell)
        if day[:4] >= "2021":
            late = capture(s,r"30 days or more past due to total receivables "+N+r" % "+N) if day[:4] >= "2022" else capture(
                s,r"30 days or more past due \* \$ [\d.]+ "+N+r" % \$ [\d.]+ "+N)
        else:
            late = None
        return loss, late, "30+ days"
    loss,late = EXITS[day]
    require(loss in s and late in s,day)
    a,b = [re.findall(N,x) for x in (loss,late)]
    if day=="2001-09-07":
        b=b[1::2]
    if day=="2002-10-15":
        require("total delinquencies 109.0 8.7 18.4 1.7 127.4 5.6" in s,"DVI prior")
        b=[b[-1],"5.6"]
    kind={"FINOVA":"Nonaccrual","CIT Group":"Nonperforming","Marlin Business Services":"Over 60 days"}
    return a,b,kind.get(name,"Delinquent")


def extra(raw):
    f=json.loads(raw)["filings"]["recent"]
    for i,day in enumerate(f["filingDate"]):
        if f["form"][i]!="10-K" or not "2012"<=day[:4]<="2024":
            continue
        end=(date.fromisoformat(day)+timedelta(days=365)).isoformat()
        require(max(f["filingDate"])>=end and not any(day<d<=end and "1.03" in item
                for d,item in zip(f["filingDate"],f["items"])),"Review Deere follow-up")
        acc=f["accessionNumber"][i]
        report=dict(filed=day,accepted=f["acceptanceDateTime"][i],period=f["reportDate"][i],accession=acc,
                    url=credit_study.ROOT+"27673/"+acc.replace("-","")+"/"+f["primaryDocument"][i])
        yield dict(name="John Deere Capital",cik=27673,report=report,event=None)


def bp(values):
    if values is None:
        return None
    require(len(values)==2,"Missing comparison")
    nums=[Decimal(x)*100 for x in values]
    require(all(x==int(x) and -10000<=x<=10000 for x in nums),"Unexpected rate")
    return list(map(int,nums))


def score(rows, fields, minimum=1):
    counts=dict(tp=0,fp=0,tn=0,fn=0,missing=0,censored=0)
    for r in rows:
        if r["label"]=="Acquisition":
            counts["censored"]+=1
            continue
        if any(r[k] is None for k in fields):
            counts["missing"]+=1
            continue
        warn=all(r[k][0]-r[k][1]>=minimum for k in fields)
        require(r["label"] in ("Chapter 11","No observed filing"),"Unknown follow-up")
        case=r["label"]=="Chapter 11"
        counts[("tp" if case else "fp") if warn else ("fn" if case else "tn")]+=1
    return counts


def evaluate(rows):
    return {key:score(rows,fields,threshold) for key,fields,threshold in [
        ("loss",["loss"],1),("late",["late"],1),("both",["loss","late"],1),
        ("both10",["loss","late"],10)]}


def rebuild(root):
    study=distress.release()
    jd=(root/"jd").read_bytes()
    records=study["rows"]+list(extra(jd))
    rows=[]
    for i,r in enumerate(records):
        report=r["report"]
        key=str(i) if i<len(study["rows"]) else report["filed"][:4]
        raw=(root/"raw"/key).read_bytes()
        sha=digest(raw)
        if r["event"]:
            require(any(x["url"]==report["url"] and x["sha256"]==sha for x in study["sources"].values()),"Changed exit filing")
        loss,late,kind=indicators(credit_study.text(raw).lower(),r["name"],report)
        rows.append(dict(name=r["name"],cik=r["cik"],report=report,key=key,sha256=sha,
                         label=distress.outcome(r),loss=bp(loss),late=bp(late),kind=kind))
    require(len(set(r["report"]["accession"] for r in rows))==len(rows)==49,"Review coverage")
    complete=[r for r in rows if r["loss"] and r["late"]]
    return dict(rows=rows,scores=evaluate(rows),matched=evaluate(complete),parent=study["sha256"],tradeEligible=False,
                index=dict(url=JD,sha256=digest(jd)),verdict="ABSTAIN")


def release():
    raw=FILE.read_bytes()
    require(digest(raw)==PIN,"Review asset quality evidence")
    data=json.loads(raw)
    require(data["parent"]==distress.PIN and evaluate(data["rows"])==data["scores"],"Stale quality test")
    complete=[r for r in data["rows"] if r["loss"] and r["late"]]
    require(evaluate(complete)==data["matched"],"Stale matched test")
    return dict(data,sha256=PIN)


if __name__=="__main__":
    data=release()
    if len(sys.argv)==2:
        require(canonical(rebuild(Path(sys.argv[1]))).encode()==FILE.read_bytes(),"Replay changed")
    print(canonical(data["scores"]))
