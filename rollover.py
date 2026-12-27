"""Frozen annual principal reconciliation and delayed capital comparison, offline."""
import argparse
import html
import json
import re
import sqlite3
from contextlib import closing
from fractions import Fraction as F
from pathlib import Path
import policy
from physical import canonical, digest, require

ROOT = Path(__file__).resolve().parent
FILE = ROOT/"evidence/rollover.json"
PIN = "1b59dfb5e7d85e8a826b6c939e036d2e411f1e6a0ff58800fdb22c265519c325"
DESIGN = "bb3dc81fc4a0cbe09885915a4464068d51a722eb7b6f96db4faa1c34f9b03aaf"
# Reviewed table fragments, numeric fields only. Each tuple specifies the total column.
TABLES = {
    "AA2011": ("Total Principal Amount 2012", "2012 1479 295 1774 2013 889 209 1098 2014 752 776 1528 2015 655 173 828 2016 1634 240 1874",
               [1774,1098,1528,828,1874], "AMR including claims subject to compromise, no tail"),
    "AA2012": ("Total Principal Amount 2013", "2013 1388 177 1565 2014 857 612 1469 2015 758 6 764 2016 1751 66 1817 2017 492 42 534",
               [1565,1469,764,1817,534], "AMR including claims subject to compromise, no tail"),
    "AA2013": ("Total Total Principal Amount", "1446 1325 2733 1223 1756 8412 16895",
               [1446,1325,2733,1223,1756,8412], "Group consolidated debt and leases, excludes duplicate subsidiary table"),
    "JBLU2011": ("first put date", "2012 198 2013 397 2014 576 2015 262 2016 460",
                 [198,397,576,262,460], "Debt and capital leases at first put, no tail"),
    "UAL2014": ("UAL and United 2015", "2015 1313 2016 1195 2017 755 2018 1269 2019 1721 2019 5280 11533",
                [1313,1195,755,1269,1721,5280], "UAL and United, one consolidated schedule"),
    "YELL2011": ("Pension Deferral Other Total 2012", "2012 - 2.3 - 1.9 - 5.0 - 0.3 9.5 2013 - 2.2 - - - 4.8 - - 7.0 2014 - 279.9 - - 69.4 6.2 - - 355.5 2015 303.1 - 244.3 - - 7.9 140.2 - 695.5 2016 - - - - - 10.5 - - 10.5 - - - - - 280.8 - - 280.8",
                 ["9.5","7","355.5","695.5","10.5","280.8"], "YRC total including pension deferral and lease financing"),
}
LEVELS = {"CAR":[15107,30808,50556],"ODFL":[25100,38900,56900],
          "JBLU":[8700,12900,24000],"UAL":[18110,29303,51813]}


def check(text, anchor, numbers):
    flat = " ".join(text.replace(",","").replace("$"," ").replace("—","-").split())
    require(anchor in flat, "Missing locator "+anchor)
    segment = flat[flat.index(anchor):][:650]
    values = " ".join(re.findall(r"\d+(?:\.\d+)?|-",segment))
    require(" "+numbers+" " in " "+values+" ", "Changed figures "+anchor)


def document(code, year, archive, prior, added):
    key = code+str(year)
    sub = json.loads((archive/(code+"sub")).read_bytes())
    candidates = [(f,i) for f in [sub["filings"]["recent"],json.loads((prior/(code+"older")).read_bytes())]
                  for i,t in enumerate(f["form"]) if t=="10-K" and f["reportDate"][i]==f"{year}-12-31"
                  and f["filingDate"][i]<"2016"]
    require(len(candidates)==1,"Original report")
    f,i = candidates[0]
    acc = f["accessionNumber"][i]
    url = f"https://www.sec.gov/Archives/edgar/data/{int(sub['cik'])}/{acc.replace('-','')}/"+f["primaryDocument"][i]
    path = prior/key if (prior/key).exists() else added/key
    raw = path.read_bytes()
    text = " ".join(html.unescape(re.sub("<[^>]*>"," ",raw.decode("utf8","replace"))).split())
    return dict(issuer=code,year=year,accession=acc,url=url,accepted=f["acceptanceDateTime"][i],
                filed=f["filingDate"][i],sha256=digest(raw)),text


def screen(usd):
    if len(usd)!=6 or any(type(x) is not int or x<0 for x in usd) or not sum(usd):
        return None
    return [10*sum(usd[:2])>=3*sum(usd), 5*usd[0]>=sum(usd)]


def compare(rows, rule=0, bp=25, omit=None):
    require(type(bp) is int and bp in (0,10,25,50) and rule in (0,1),"Settings")
    result = []
    cash = F(10000-bp,10000)**2-1
    for y in (2011,2012):
        pairs = [(r["flags"][rule],F(r["pair"][1],r["pair"][0])-1)
                 for r in rows if r["year"]==y and r["pair"] and r["issuer"]!=omit]
        if not pairs:
            continue
        n = len(pairs)
        hits = sum(w for w,_ in pairs)
        hold = sum(v for _,v in pairs)/n
        full = sum(cash if w else v for w,v in pairs)/n
        matched = hold+(cash-hold)*F(hits,n)
        result.append(dict(year=y+2,n=n,warnings=hits,missed=sum(w and v>cash for w,v in pairs),
                           protected=sum(w and v<cash for w,v in pairs),
                           pct=[round(float(x*100),6) for x in (hold,full,(hold+full)/2,matched,full-hold,full-matched)]))
    return result


def rebuild(archive,prior,added):
    old = policy.release()
    require(policy.rebuild(archive,prior)==old,"Prior archive")
    original = {(r["code"],int(r["end"][:4])):r for r in old["schedules"]}
    rows, receipts = [], {}
    for code in policy.ISSUERS:
        for y in range(2011,2015):
            r,t = document(code,y,archive,prior,added)
            k = code+str(y)
            require(str(y)+"-12-31"<r["accepted"]<"2016","Window")
            r.update(pair=None,leases=None,priorGap=(code,y) not in original)
            if not r["priorGap"]:
                a = original[code,y]
                require(a["sha256"]==r["sha256"] and a["accession"]==r["accession"],"Join")
                r.update(status="Original",usd=a["usd"],scope=a["scope"])
            elif k in TABLES:
                locator,numbers,vals,scope = TABLES[k]
                check(t,locator,numbers)
                usd = [int(F(x)*1000000) for x in vals]
                if len(usd)==6:
                    total = {"AA2013":16895000000,"YELL2011":1358800000,"UAL2014":11533000000}[k]
                    require(sum(usd)==total and f"{total/1000000:,g}" in t,"Face total")
                r.update(status="Recovered" if len(usd)==6 else "Partial",usd=usd+[None]*(6-len(usd)),scope=scope)
            else:
                require(code=="SAVE" and f"As of December 31, {y}" in t and "no outstanding long term debt" in t,"Debt note")
                r.update(status="No long-term debt",usd=[None]*6,scope="Issuer explicitly reports no long-term debt. Other commitments separate.")
                if y==2013:
                    check(t,"Aggregate annual principal maturities","31 2013 1.0 2014 1.1 2015 1.0 2016 0.0 2017 0.0 2018 0.0 2019")
                    r["leases"]=[1000000,1100000,1000000,0,0,0]
            r["flags"] = screen(r["usd"])
            if y>=2013:
                reason = "Outside signal years"
            elif r["flags"] is None:
                reason = "Incomplete principal denominator"
            elif code not in LEVELS:
                reason = "No numeric graph pair"
            else:
                require(max(r["filed"],r["accepted"][:10]) < f"{y+1}-12-31","Late signal")
                r["pair"]=LEVELS[code][y-2011:y-2009]
                reason = "Eligible"
            r["reason"]=reason
            if k=="YELL2013":
                check(t,"Prior Term Loan Prior ABL Facility","2014 - 324.9 - 69.4 8.4 - 0.2 402.9 2015 298.1")
                require(r["filed"]>"2014-02-13","Stale ladder")
                r["facilityReview"]=dict(event="2014-02-13",priorABL=324900000,notes=69400000,
                                         termDue2015=298100000,totalPaid2014=892700000,
                                         seriesAPaid=183500000,issued=700000000,
                                         issuanceCosts=29100000,liborFloorBp=100,liborMarginBp=725)
            if y==2014:
                if code=="ODFL":
                    check(t,"Old Dominion Freight Line Inc. 100","100 156 198 251 389 569")
                    check(t,"Principal payments under long-term debt","35715 38978 40284")
                if code=="CAR":
                    check(t,"Avis Budget Group 100.00","100.00 118.60 81.71 151.07 308.08 505.56")
                if code=="JBLU":
                    check(t,"JetBlue Airways Corporation 100","100 79 87 129 240")
                if code=="YELL":
                    check(t,"892.7 million of repayments","892.7 - 298.1 324.9 - 69.4 6 6 183.5 29.1")
                    check(t,"Cash Uses (in millions) Term Loan","700.0 326.0 215.0 299.7")
                    check(t,"The Term Loan bears interest","1.00 7.25")
                    require("February 13, 2014, we completed" in t and "refinanced the debt associated with our prior credit facilities" in t,"Refinancing")
                if code=="UAL":
                    require("cumulative total shareholder return" in t,"Return definition")
                    for name,image in [("UAL0","g820060g49n42.jpg"),("UALprior0","g624298g54e49.jpg")]:
                        doc=r if name=="UAL0" else rows[-1]
                        receipts[name]=dict(url=doc["url"].rsplit("/",1)[0]+"/"+image,sha256=digest((added/(name+".jpg")).read_bytes()))
                    require(abs(F(29303,18110)-F(34328,21216))<F(1,10000),"Overlapping graph")
            rows.append(r)
    for r in rows:
        if r["issuer"]=="ODFL" and r["year"]<=2013:
            r["paid"]=[40284000,38978000,35715000][r["year"]-2011]
    return dict(rows=rows,images=receipts,protocol=DESIGN,tradeEligible=False,
                cases=[dict(rule=i,bp=b,annual=compare(rows,i,b)) for i in (0,1) for b in (0,10,25,50)],
                sensitivity={k:compare(rows,omit=k) for k in LEVELS})


def release():
    raw=FILE.read_bytes().replace(b"\r\n",b"\n")
    design=(ROOT/"docs/ROLLOVER-PROTOCOL.md").read_bytes().replace(b"\r\n",b"\n")
    require(digest(raw)==PIN and digest(design)==DESIGN,"Frozen audit")
    return json.loads(raw)


def create(path):
    data=release()
    policy.create(path)
    try:
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
            BEGIN;
            CREATE TABLE rollover_review(accession TEXT PRIMARY KEY,issuer TEXT,fy INTEGER,status TEXT,
              reason TEXT,source TEXT,sha256 TEXT,detail TEXT) STRICT;
            CREATE TABLE capital_proxy(rule INTEGER,bp INTEGER,year INTEGER,detail TEXT,
              PRIMARY KEY(rule,bp,year)) STRICT;
            PRAGMA user_version=4;
            """)
            with db:
                for r in data["rows"]:
                    db.execute("INSERT INTO rollover_review VALUES(?,?,?,?,?,?,?,?)",
                               (r["accession"],r["issuer"],r["year"],r["status"],r["reason"],r["url"],r["sha256"],canonical(r)))
                for c in data["cases"]:
                    for a in c["annual"]:
                        db.execute("INSERT INTO capital_proxy VALUES(?,?,?,?)",(c["rule"],c["bp"],a["year"],canonical(a)))
                db.executemany("INSERT INTO policy_receipt VALUES(?,?)",[("rollover",PIN),("rollover_design",DESIGN)]+
                               [(k,v["sha256"]) for k,v in data["images"].items()])
            require(db.execute("PRAGMA integrity_check").fetchone()==("ok",),"Integrity")
    except Exception:
        Path(path).unlink()
        raise


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",nargs=3,type=Path)
    parser.add_argument("--create",type=Path)
    args=parser.parse_args()
    data=release()
    if args.verify:
        require(rebuild(*args.verify)==data,"Replay")
    if args.create:
        create(args.create)
    print(data["cases"][2])
