"""Offline retrospective screen. Event labels are never inputs to the warning rule."""
from datetime import date, timedelta
from pathlib import Path
import json
import re
import sys

import credit_study as credit
from physical import amount, canonical, digest, require

FILE = Path(__file__).parent / "evidence" / "distress.json"
PIN = "e4d0b15d5a08e87197b1b62f7ddaed250f838a9b631d783d7f3b883b37e72c17"
# Reviewed pairs in printed order (current, comparative). USD thousands except
# CIT in millions, Marlin financing in millions and DVI reported percent growth.
CASES = {
    "cit": (1171825, "CIT Group", "New business volume", "2009-11-04", "chapter 11", [
        ("2008-02-29", "Total new business volume", (39591.2,41316.5),
         "Total debt", (71058.4,58305.2), "Net cash flows provided by operations", (2329.0,1248.3)),
        ("2009-03-02", "Total new business volume", (18585.0,35398.8),
         "Total debt", (63750.7,63723.1), "Net cash flows provided by operations", (220.9,2329.0))]),
    "dvi": (801550, "DVI", "Equipment contracts, reported growth", "2003-08-26", "chapter 11", [
        ("2001-09-07", "equipment financing contracts originated and acquired increased", 17.5,
         "Total long-term debt", (744255,664827), "operating activities", (-5054,-24914)),
        ("2002-10-15", "equipment financing contracts originated, placed, and acquired increased", 19.8,
         "Total long-term debt", (894938,744255), "Net cash used in operating activities", (-125938,-97420))]),
    "fin": (883701, "FINOVA", "Funded new business", "2001-03-13", "chapter 11", [
        ("1999-03-02", "Funded new business", (3979265,3311105),
         "Total debt", (8394578,6764581), "Net cash provided by operating activities", (242017,270539)),
        ("2000-03-07", "Funded new business", (4865746,3979265),
         "Total debt", (11407767,8394578), "cash provided by operating activities", (439426,379631))]),
    "ffc": (854711, "Financial Federal", "Originations, outflow magnitude", "2010-02-19", "completed its merger", [
        ("2008-09-26", "Finance receivables originated", (-923809,-1208161),
         "Debt", (1467000,1660600), "Net cash provided by operating activities", (72785,76504)),
        ("2009-09-28", "Finance receivables originated", (-487685,-923809),
         "Total debt", (1052000,1467000), "Net cash provided by operating activities", (53964,72785))]),
    "mrl": (1260968, "Marlin Business Services", "Lease and loan volume / equipment cost", "2022-01-20",
            "completed its previously announced merger", [
        ("2020-03-13", "new leases and loans", (801.9,704.9),
         "Long-term borrowings", (76091,150055), "Net cash provided by operating activities", (62420,84381)),
        ("2021-03-05", "equipment costs of", (367.1,801.9),
         "Long-term borrowings", (30665,76091), "Net cash provided by operating activities", (59991,62420))])
}


def normalize(s):
    return " ".join(re.sub(r"\.{2,}", " ", s.lower().replace("$", "").replace(",", "")
                           .replace(" )", ")")).split())


def pair(s, label, values, scale):
    printed = " ".join(str(x) if x >= 0 else f"({-x})" for x in values)
    require(normalize(label+" "+printed) in s, f"Check {label} {printed}")
    return [round(x*scale) for x in values]


def historical(read):
    for k, (cik, name, proxy, exit_day, phrase, reports) in CASES.items():
        prefix = f"https://data.sec.gov/submissions/CIK{cik:010}"
        f = json.loads(read(k+"sub", prefix+".json"))["filings"]
        if k == "cit":
            f = json.loads(read("citold", prefix+"-submissions-001.json"))
        else:
            f = f["recent"]

        def filing(day, forms):
            i, = [i for i,d in enumerate(f["filingDate"]) if day == d and f["form"][i] in forms]
            acc = f["accessionNumber"][i]
            path = acc.replace("-", "")+"/"+f["primaryDocument"][i]
            if k == "fin" and day != exit_day:
                path = acc+".txt"
            url = f"{credit.ROOT}{cik}/{path}"
            raw = read(k+day, url)
            return dict(filed=day, period=f["reportDate"][i], accepted=f["acceptanceDateTime"][i],
                        accession=acc, url=url), normalize(credit.text(raw))

        event, body = filing(exit_day, ["8-K"])
        require(phrase in body, name)
        event["kind"] = "Chapter 11" if phrase == "chapter 11" else "Acquisition"
        for day, label, volume, dl, debt, cl, cash in reports:
            report, s = filing(day, ["10-K", "10-K405"])
            scale = 1000000 if k == "cit" else 1000
            balances = pair(s, dl, debt, scale)
            extra = {}
            if k == "cit" and day == "2009-03-02":
                require("short-term borrowings – commercial paper – 2822.3" in s, "Commercial paper")
                extra["longOnly"] = balances.copy()
                balances[1] += 2822300000
            if k == "dvi":
                warehouse = (340195,306610) if day == "2001-09-07" else (315278,340195)
                balances = [a+b for a,b in zip(balances, pair(s,"Borrowings under warehouse facilities",warehouse,scale))]
                require(normalize(f"{label} {volume}%") in s, label)
                extra["reportedPct"] = volume
                flows = None
            elif k == "mrl":
                for x in volume:
                    require(re.search(label+r".{0,45}?"+re.escape(str(x))+" million", s), str(x))
                flows = [round(x*1000000) for x in volume]
            else:
                flows = list(map(abs, pair(s,label,volume,scale)))
            yield dict(name=name, cik=cik, proxy=proxy, report=report, event=event,
                       volume=flows, debt=balances, cash=pair(s,cl,cash,scale), **extra)


def controls(read, study):
    for key, sym, name in [("cf","CAT","Cat Financial"), ("pfc","PCAR","PACCAR Financial")]:
        cik = credit.CIKS[key]
        f = json.loads(read(key+"sub",f"https://data.sec.gov/submissions/CIK{cik:010}.json"))["filings"]["recent"]
        facts = json.loads(read(key+"facts",f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010}.json"))["facts"]["us-gaap"]
        history = study["issuers"][sym]["history"]
        for prev, row in zip(history,history[1:]):
            y = row["year"]
            if not 2012 <= y <= 2024:
                continue
            report = row["subsidiary"].copy()
            acc = report["accession"]
            i = f["accessionNumber"].index(acc)
            day = f["filingDate"][i]
            end = (date.fromisoformat(day)+timedelta(days=365)).isoformat()
            require(min(f["filingDate"]) <= day and max(f["filingDate"]) >= end, "Follow-up")
            require(not any(day < d <= end and "1.03" in item for d,item in zip(f["filingDate"],f["items"])),
                    "Review potential event")
            report.update(filed=day,period=f["reportDate"][i])
            tag = "NetCashProvidedByUsedInOperatingActivities"
            if key == "pfc" and 2014 <= y <= 2017:
                tag += "ContinuingOperations"
            balances = []
            tags = []
            for year in [y,y-1]:
                names = ["ShortTermBorrowings","LongTermDebtCurrent","LongTermDebtNoncurrent"]
                source = acc
                if key == "pfc":
                    names = ["BorrowedFunds" if year <= 2013 else "DebtLongtermAndShorttermCombinedAmount"]
                    if year < y and y >= 2014:
                        source = prev["subsidiary"]["accession"]
                        require(prev["subsidiary"]["accepted"] < report["accepted"], "Prior filing")
                        report["priorDebt"] = prev["subsidiary"]
                total = 0
                for t in names:
                    v, = [x["val"] for x in facts[t]["units"]["USD"] if x["accn"] == source
                          and x["form"] == "10-K" and x["end"] == f"{year}-12-31" and "start" not in x]
                    total += v
                balances.append(total)
                tags.append(names)
            yield dict(name=name, cik=cik, proxy=credit.FLOW, report=report, event=None,
                       debtTags=tags, cashTag=tag, debt=balances, volume=[row["financing"],row["prior"]["financing"]],
                       cash=[amount(facts,tag,z,acc) for z in (y,y-1)])


def flags(r, narrow=False, threshold=0):
    v = r["volume"]
    down = r["reportedPct"] < 0 if v is None else v[0] < v[1]
    a,b = r.get("longOnly",r["debt"]) if narrow else r["debt"]
    return [down, a*100 > b*(100+threshold), r["cash"][0] < r["cash"][1]]


def outcome(r, days=365, disclosure=False):
    event = r["event"]
    if event:
        start = date.fromisoformat(r["report"]["filed"])
        lag = (date.fromisoformat(event["filed" if disclosure else "period"])-start).days
        require(lag > 0,"Non-forward label")
        if lag <= days:
            return event["kind"]
    return "No observed filing"


def evaluate(rows):
    results = []
    def score(name, rule, days=365, disclosure=False):
        tp = fp = tn = fn = censored = 0
        for r in rows:
            alert = rule(r)
            label = outcome(r,days,disclosure)
            if label == "Acquisition":
                censored += 1
            elif label == "Chapter 11":
                tp += alert
                fn += not alert
            else:
                fp += alert
                tn += not alert
        results.append(dict(name=name,tp=tp,fp=fp,tn=tn,fn=fn,censored=censored))

    score("All three", lambda r: all(flags(r)))
    score("Any two or more", lambda r: sum(flags(r)) >= 2)
    for i,name in enumerate(["Financing down","Debt up","Operating cash down"]):
        score(name, lambda r: flags(r)[i])
    score("Never warn", lambda r: False)
    score("All three · CIT long-term only", lambda r: all(flags(r,True)))
    score("Same variant · debt up >1%", lambda r: all(flags(r,True,1)))
    score("All three · 180 days", lambda r: all(flags(r)),180)
    score("All three · 8-K filing clock", lambda r: all(flags(r)),365,True)
    return results


def rebuild(root):
    sources = {}
    def read(key,url):
        raw = (root/key).read_bytes()
        sources[key] = dict(url=url,sha256=digest(raw))
        return raw
    study = credit.release()
    rows = [*historical(read),*controls(read,study)]
    for r in rows:
        r.update(flags=flags(r),label=outcome(r))
    return dict(rows=rows,scores=evaluate(rows),sources=sources,creditPin=study["sha256"],
                tradeEligible=False,verdict="ABSTAIN")


def release():
    raw = FILE.read_bytes()
    require(digest(raw)==PIN,"Review distress evidence")
    data = json.loads(raw)
    require(data["creditPin"]==credit.PIN and evaluate(data["rows"])==data["scores"],"Stale study")
    return dict(data,sha256=PIN)


if __name__ == "__main__":
    data = release()
    if len(sys.argv)==2:
        require(canonical(rebuild(Path(sys.argv[1]))).encode()==FILE.read_bytes(),"Replay differs")
    print(canonical(data["scores"]))
