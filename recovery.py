"""Offline SEC cohort and financing evidence. No prediction or trade endpoint."""
import argparse
import base64
import csv
import hashlib
import io
import json
import math
import sqlite3
import zipfile
import zlib
from collections import Counter, defaultdict
from contextlib import closing
from decimal import Decimal
from pathlib import Path

import rollover
from physical import canonical, digest, require

ROOT=Path(__file__).resolve().parent
PIN="935f0d5455d369686f4a4fafef3b90d6c4363aa366932e1278f07503781ea2e6"
DESIGN="4296ad81e8a7e165d8255f912ce370c4739d50843c49e727f1390fef85776e25"
FILE=ROOT/"evidence/recovery.json"
PRIOR={27904,100517,716006,878927,1498710,6201,723612,1158463}
TAGS=["NetCashProvidedByUsedInOperatingActivities","LongTermDebtCurrent",
      "ProceedsFromIssuanceOfLongTermDebt","RepaymentsOfLongTermDebt","CashAndCashEquivalentsAtCarryingValue"]
FIELDS=["cik","year","name","sic","accession","filed","accepted",*TAGS]


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def extract(path,year):
    period=str(year)+"1231"
    with zipfile.ZipFile(path) as z:
        with z.open("sub.txt") as f:
            items=[r for r in csv.DictReader(io.TextIOWrapper(f,encoding="latin1"),delimiter="\t")
                   if r["form"]=="10-K" and r["period"]==period and r["countryba"]=="US"
                   and r["sic"].isdigit() and 1000<=int(r["sic"])<6000]
        count=Counter(int(r["cik"]) for r in items)
        sub={r["adsh"]:r for r in items if count[int(r["cik"])]==1}
        vals=defaultdict(set)
        tags={t.encode():i for i,t in enumerate(TAGS)}
        with z.open("num.txt") as f:
            require(f.readline().split()[:9]==b"adsh tag version ddate qtrs uom segments coreg value".split(),"Layout")
            for line in f:
                a=line.rstrip(b"\r\n").split(b"\t",9)
                if len(a)<9 or a[1] not in tags or not a[2].startswith(b"us-gaap/"):
                    continue
                acc=a[0].decode("ascii")
                i=tags[a[1]]
                if acc not in sub or a[3]!=period.encode() or a[4]!=(b"0" if i in (1,4) else b"4"):
                    continue
                if a[5:8]!=[b"USD",b"",b""] or not a[8]:
                    continue
                x=Decimal(a[8].decode())
                vals[acc,i].add(int(x) if x.is_finite() and x==int(x) and abs(x)<2**53 else None)
    rows=[]
    for acc,r in sorted(sub.items()):
        require(period<r["filed"]<"2016" and str(year+1)==r["accepted"][:4],"Release")
        rows.append([int(r["cik"]),year,r["name"],int(r["sic"]),acc,r["filed"],r["accepted"]]+
                    [next(iter(vals[acc,i])) if len(vals[acc,i])==1 else None for i in range(5)])
    return rows,dict(sha256=sha(path),included=len(rows),duplicateFilings=len(items)-len(rows),
                     url="https://www.sec.gov/files/dera/data/financial-statement-data-sets/"+path.name)


def panel(folder):
    rows,receipts=[],{}
    for y in range(2010,2015):
        part,receipt=extract(folder/f"{y+1}q1.zip",y)
        rows.extend(part)
        receipts[str(y)]=receipt
    return dict(rows=rows,receipts=receipts,fields=FIELDS)


def select(rows):
    by={(r[0],r[1]):r for r in rows}
    require(len(by)==len(rows),"Duplicate issuer-year")
    seen=set()
    out=[]
    for r in sorted(rows,key=lambda v:(v[1],v[0])):
        cik,y=r[:2]
        cfo,due,raised,paid,cash=r[7:]
        if y>=2014 or cik in PRIOR or cik in seen or None in (cfo,due,raised,paid):
            continue
        if cfo>=0 or due<=0 or raised<0 or paid<=0:
            continue
        seen.add(cik)
        follow=by.get((cik,y+1))
        if follow:
            require(follow[6]>r[6],"Outcome timing")
        result=follow[7] if follow else None
        out.append(dict(cik=cik,year=y,name=r[2],accepted=r[6],accession=r[4],funded=raised>=paid,
                        liquid=None if cash is None or cash<0 else cash>=due,usd=r[7:],
                        follow=follow[4] if follow else None,known=follow[6] if follow else None,
                        nextCfo=result,positive=None if result is None else result>0))
    return out


def rate(rows):
    n=len(rows)
    obs=sum(r["positive"] is not None for r in rows)
    k=sum(r["positive"] is True for r in rows)
    ci=None
    if obs:
        p=k/obs
        z=1.95996398454
        m=p+z*z/(2*obs)
        h=z*math.sqrt((p*(1-p)+z*z/(4*obs))/obs)
        ci=[round(max(0,min(1,x/(1+z*z/obs))),6) for x in (m-h,m+h)]
    return dict(n=n,observed=obs,positive=k,nonpositive=obs-k,missing=n-obs,interval=ci,
                bounds=[round(k/n,6),round((k+n-obs)/n,6)] if n else None)


def study(rows):
    signals=select(rows)
    groups=[]
    for period in ("Development","Replication"):
        sample=[r for r in signals if (r["year"]==2013)==(period=="Replication")]
        for flag in ("funded","liquid"):
            groups.append(dict(period=period,flag=flag,base=rate(sample),
                               yes=rate([r for r in sample if r[flag] is True]),
                               no=rate([r for r in sample if r[flag] is False]),
                               unknown=rate([r for r in sample if r[flag] is None])))
    return dict(signals=signals,groups=groups,entities=len({r[0] for r in rows}),reports=len(rows),
                protocol=DESIGN,tradeEligible=False,decision="ABSTAIN")


# Hand-reviewed event facts and literal checks on the first document only.
# Event date may be an annual period end, never a disclosure timestamp.
CASES=[
 ("0001104659-13-058403",1065860,"Lime Energy","2012-12-31","Supplement",
  "FY12 operating cash flow −$13.577m. Report arrived in July outside the Q1 sample.",
  ["(in thousands): Year ended December 31 2012 2011 Net cash used in operating activities $ (13,577 )"]),
 ("0001140361-14-016704",891532,"Perma-Fix","2013-12-31","Supplement",
  "FY13 operating cash flow −$2.716m. April filing outside the Q1 sample.",
  ["years ended December 31, 2013 and 2012","net cash used in operating activities was $2,716,000"]),
 ("0001193125-13-101330",723612,"Avis Budget","2013-03-07","Escrow",
  "EUR 250m of 6% notes due 2021. Gross proceeds restricted pending conditions.",
  ["250 million aggregate principal amount of 6.0% senior notes due 2021","deposited into a segregated escrow account"]),
 ("0000950155-13-000010",100517,"United","2013-03-27","Funded",
  "$900m drawn plus cash retired $1.192bn due February 2014. Separate $1bn revolver limit is not cash.",
  ["borrowed $900 million","prepay $1,192,000,000","$1 billion revolving credit facility","due in February 2014"]),
 ("0001158463-14-000008",1158463,"JetBlue","2013-12-31","Annual review",
  "FY13 debt fell $266m, including about $94m prepaid. Four A320 aircraft became unencumbered.",
  ["debt balance by $266 million","Prepaid approximately $94 million","four Airbus A320 aircraft becoming unencumbered"]),
 ("0000878927-14-000010",878927,"Old Dominion","2013-12-31","Annual review",
  "FY13 revolver limit $200m less $57.686m letters of credit left $142.314m reported capacity. Availability is conditional.",
  ["Facility limit $ 200,000","(57,686 )","Total borrowing capacity $ 142,314"]),
 ("0001193125-14-023343",716006,"YRC","2014-01-28","Proposed",
  "$450m asset-based and $700m term facilities sought. No cash inferred.",
  ["launched a process to refinance","$450 million ABL facility","$700 million term"]),
 ("0001193125-14-031213",716006,"YRC","2014-01-31","Equity exchange",
  "About $50.6m of Series B principal exchanged or converted into 3,394,501 shares. Ownership dilution needs the full share bridge.",
  ["$50.6 million","3,394,501 shares of Common Stock","consummated the transactions"]),
 ("0001193125-14-051503",716006,"YRC","2014-02-13","Closed",
  "Closing disclosed for both facilities. Limits alone do not establish draws.",
  ["closed on the financing of a new $700 million","$450 million asset-based loan facility"]),
 ("0001193125-14-058995",716006,"YRC","2014-02-13","Funded",
  "Later filing confirms $700m single draw. LIBOR option had 100 bp floor plus 700 bp at close.",
  ["$700 million term loan was borrowed in a single drawing","floor of 1.00%","margin of 7.00%"]),
 ("0001193125-14-353102",716006,"YRC","2014-09-25","Amended",
  "Rates increased 25 bp with conditional reversal. LIBOR margin becomes 725 bp. A separate consent fee is not interest.",
  ["increases the rates by .25%","original rates will be reinstated","fee equal to .25%"]),
 ("0001193125-12-316038",1410240,"Hughes Telematics","2012-07-26","Acquired",
  "Verizon merger completed. $12 cash right per qualifying common share, subject to exceptions.",
  ["completed its merger","Verizon","$12.00"]),
 ("0001193125-14-260899",1578845,"Furiex","2014-07-02","Acquired",
  "Acquirer report. $95 cash plus contingent rights for eligible shares. No assumed value for those rights.",
  ["merged with and into Furiex","$95.00","CVR Agreement"]),
 ("0001193125-15-122995",1532543,"EveryWare","2015-04-07","Chapter 11",
  "Petition reported in a delisting disclosure. Ultimate common recovery unknown.",
  ["April 7, 2015 filing for relief under Chapter 11"]),
 ("0001193125-15-064412",1333170,"NxStage","2014-12-31","Supplement",
  "FY14 operating cash flow −$20.273m. Continuing-operations tag only.",
  ["2014 2013 2012 (In thousands)","operating activities (20,273 ) (10,141 )"]),
 ("0001193125-15-091371",1401708,"NanoString","2014-12-31","Supplement",
  "FY14 operating cash flow −$38.061m. Continuing-operations tag only.",
  ["2014 2013 2012 (In thousands)","operating activities (38,061 ) (31,346 )"]),
 ("0001564590-15-001019",1461993,"Cempra","2014-12-31","Supplement",
  "FY14 operating cash flow −$49,091,884. Continuing-operations tag only. Columns run oldest first.",
  ["2012 2013 2014 Operating activities","(23,106,627 ) (32,440,868 ) (49,091,884 )"])
]


def events(folder):
    import html
    import re
    from datetime import datetime
    result=[]
    for acc,cik,name,day,state,detail,markers in CASES:
        raw=(folder/(acc+".txt")).read_bytes()
        first=raw.decode("latin1").split("</DOCUMENT>")[0]
        header=first.split("<DOCUMENT>")[0]
        require(acc in header and int(re.search(r"CENTRAL INDEX KEY:\s*(\d+)",header)[1])==cik,"Issuer")
        clock=datetime.strptime(re.search(r"<ACCEPTANCE-DATETIME>(\d{14})",header)[1],"%Y%m%d%H%M%S").isoformat()
        filed=datetime.strptime(re.search(r"FILED AS OF DATE:\s*(\d{8})",header)[1],"%Y%m%d").date().isoformat()
        require(day<=filed<"2016","Filing date")
        require(day<=clock[:10]<"2016","Event date")
        text=" ".join(html.unescape(re.sub("<[^>]*>"," ",first)).split())
        require(all(s in text for s in markers),"Review "+acc)
        file=re.search(r"<FILENAME>([A-Za-z0-9._-]+)",first)[1]
        url=f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-','')}/{file}"
        result.append(dict(accession=acc,cik=cik,subject=1484478 if name=="Furiex" else cik,
                           name=name,day=day,accepted=clock,filed=filed,available=max(filed,clock[:10]),state=state,detail=detail,
                           url=url,sha256=digest(raw)))
    return sorted(result,key=lambda r:r["accepted"])


def release():
    raw=FILE.read_bytes().replace(b"\r\n",b"\n")
    design=(ROOT/"docs/RECOVERY-PROTOCOL.md").read_bytes().replace(b"\r\n",b"\n")
    require(digest(raw)==PIN and digest(design)==DESIGN,"Recovery receipts")
    return json.loads(zlib.decompress(base64.b64decode(json.loads(raw)["payload"])))


def sensitivity(signals,ledger):
    # Only numeric follow-ups independently located in original filings.
    values={1065860:-13577000,891532:-2716000,1333170:-20273000,1401708:-38061000,1461993:-49091884}
    supplements={e["subject"]:e for e in ledger if e["state"]=="Supplement"}
    require(set(supplements)==set(values),"Supplement sources")
    extra=[]
    for x in signals:
        if x["cik"] in values:
            src=supplements[x["cik"]]
            require(x["positive"] is None and src["day"]==f'{x["year"]+1}-12-31',"Follow-up")
            extra.append(dict(x,positive=values[x["cik"]]>0))
        else:
            extra.append(x)
    return [dict(yes=rate([x for x in extra if (x["year"]==2013)==later and x["funded"]]),
                 no=rate([x for x in extra if (x["year"]==2013)==later and not x["funded"]]))
            for later in (False,True)]


def dashboard(data=None):
    data=data or release()
    summary=study(data["rows"])
    return dict(summary,supplement=sensitivity(summary["signals"],data["events"]),events=data["events"],receipts=data["receipts"])


def create(path):
    data=release()
    summary=dashboard(data)
    rollover.create(path)
    try:
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
            BEGIN;
            CREATE TABLE annual_fact(cik INTEGER, fy INTEGER, issuer TEXT, sic INTEGER,
              accession TEXT UNIQUE, filed TEXT, accepted TEXT, cfo INTEGER, due INTEGER,
              raised INTEGER, paid INTEGER, cash INTEGER, PRIMARY KEY(cik,fy)) STRICT;
            CREATE TABLE recovery_sample(cik INTEGER PRIMARY KEY, fy INTEGER, funded INTEGER,
              liquid INTEGER, positive INTEGER, follow TEXT, next_cfo INTEGER) STRICT;
            CREATE TABLE financing_event(accession TEXT PRIMARY KEY, subject INTEGER, filer INTEGER,
              event_day TEXT, accepted TEXT, filed TEXT, status TEXT, detail TEXT, source TEXT, sha256 TEXT) STRICT;
            CREATE TABLE recovery_source(fy INTEGER PRIMARY KEY,url TEXT,sha256 TEXT) STRICT;
            PRAGMA user_version=5;
            """)
            with db:
                db.executemany("INSERT INTO annual_fact VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",data["rows"])
                for r in summary["signals"]:
                    db.execute("INSERT INTO recovery_sample VALUES(?,?,?,?,?,?,?)",
                               tuple(r[k] for k in ("cik","year","funded","liquid","positive","follow","nextCfo")))
                for e in data["events"]:
                    db.execute("INSERT INTO financing_event VALUES(?,?,?,?,?,?,?,?,?,?)",
                               tuple(e[k] for k in ("accession","subject","cik","day","accepted","filed","state","detail","url","sha256")))
                for y,r in data["receipts"].items():
                    db.execute("INSERT INTO recovery_source VALUES(?,?,?)",(int(y),r["url"],r["sha256"]))
                db.executemany("INSERT INTO policy_receipt VALUES(?,?)",[("recovery",PIN),("recovery_design",DESIGN)])
            require(db.execute("PRAGMA integrity_check").fetchone()==("ok",),"Integrity")
    except Exception:
        Path(path).unlink()
        raise


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",type=Path)
    parser.add_argument("--create",type=Path)
    args=parser.parse_args()
    if args.verify:
        require(dict(panel(args.verify),events=events(args.verify))==release(),"Source drift")
    if args.create:
        create(args.create)
    print(dashboard()["groups"][0])
