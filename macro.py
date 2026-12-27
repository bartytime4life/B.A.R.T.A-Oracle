"""Rebuild CPI releases separately from date-only US interest rates. No network or orders."""
import argparse
import base64
import csv
import json
import re
import sqlite3
import zlib
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import economic
from payroll import MONTHS
from physical import canonical, digest, require

ROOT = Path(__file__).parent
FILE = ROOT / "evidence/macro.json"
PIN = "c9563df55759fd764d92578297640e688e71633adffe2a040aa63d62f191391d"
PROTOCOL = "1374e1eda1daad7c2ce04b4c9ee2eefc9d3d6055d058e5a3a1ea772adfc5346b"
TENORS = "1M 3M 6M 1Y 2Y 3Y 5Y 7Y 10Y 20Y 30Y".split()
REAL = ["DFII"+str(i) for i in (5,7,10,20,30)]
SIDS = ["CPI-ALL-M","CPI-CORE-M","CPI-ALL-Y","CPI-CORE-Y"]
LIMIT = "2016-01-01"


def scaled(text,scale):
    require(re.fullmatch(r"[+-]?\d*\.?\d+",text) and len(text)<18,"Invalid decimal")
    value=Decimal(text)*scale
    require(value==int(value),"Precision loss")
    return int(value)


def shift(period,n):
    year,month=map(int,period.split("-"))
    y,m=divmod(year*12+month-1+n,12)
    return f"{y:04}-{m+1:02}"


def extract(key,raw):
    day=datetime.strptime({"02251998":"02241998"}.get(key,key),"%m%d%Y").date()
    require(day.year<2016,"Reserved")
    month=economic.prior(day)
    if key=="02011996":
        month=economic.prior(month)
    text=raw.decode("latin1").lower().replace("|"," ")
    i=text.index("8:30")
    lead=" ".join(text[max(0,i-280):i+1800].split()).replace(",",", ").replace(",  ",", ")
    clock=re.search(r"8:30 a\.? *m\.? *\(?(est|edt)",lead)
    require(clock and f"{MONTHS[day.month-1].lower()} {day.day}, {day.year}" in lead,"Clock")
    require(re.search("consumer price index[^a-z]{1,14}"+MONTHS[month.month-1].lower()+" "+str(month.year),lead),"Title")
    if re.search("correct|reissu|replac.*usdl",lead):
        require(("table 7" in lead or "table 1 and table 4" in lead) and "no changes made to the text" in lead,"Correction")
    stamp=f"{day}T{13 if clock[1]=='est' else 12}:30:00Z"
    table=text[text.index("table a.",i):][:5300]
    header=" ".join(table.split("all items")[0].split())
    require("cpi-u" in header and "seasonally adjusted" in header and "preceding month" in header,"Layout")
    width=9 if "compound" in header or "ann rte" in header else 8
    table=table.replace("ai - food", "all items less food")
    result=[]
    for label in ("all items","all items less food and energy"):
        match=re.search(label.replace(" ",r"\s+").replace("and","(?:and|\x26)")+r"\.*[ \t]+([^\r\n]+)",table)
        require(match,"Label")
        cells=match[1].split()
        require(len(cells)==width,"Columns")
        numbers=[scaled(s.removesuffix("r"),10) for s in cells]
        result.append(numbers[:7]+[numbers[-1]])
    return [str(month)[:7],stamp,key,*result]


def rates(inputs):
    def records(k,header):
        rows=csv.reader(inputs[k].decode("utf-8-sig").splitlines())
        require(next(rows)==header,"Header "+k)
        seen=set()
        for row in rows:
            require(len(row)==len(header),"Column count")
            day=(datetime.strptime(row[0],"%m/%d/%y").date() if k=="us"
                 else date.fromisoformat(row[0]))
            if day.year>=2016:
                continue
            require(day not in seen,"Duplicate date")
            seen.add(day)
            yield str(day),row[1:]
    labels="1M 2M 3M 4M 6M 1Y 2Y 3Y 5Y 7Y 10Y 20Y 30Y".split()
    header=["Date"]+[t[:-1]+(" Mo" if t.endswith("M") else " Yr") for t in labels]
    curves={}
    for day,row in records("us",header):
        require(not row[1] and not row[3],"Unexpected maturity")
        curves[day]=[scaled(v,100) if v else None for k,v in zip(labels,row) if k in TENORS]+[None]*5
    for j,k in enumerate(REAL):
        for day,(v,) in records(k,["observation_date",k]):
            if v:
                curves.setdefault(day,[None]*16)[11+j]=scaled(v,100)
    monthly={}
    for k,scale in [("FEDFUNDS",100),("CPIAUCNS",1000)]:
        monthly[k]={}
        for day,(v,) in records(k,["observation_date",k]):
            require(day.endswith("-01"),"Month")
            if v:
                monthly[k][day[:7]]=scaled(v,scale)
    return dict(curves=[[k,*v] for k,v in sorted(curves.items())],**monthly)


def rebuild(folder,sources):
    raw={}
    observations=[]
    for k,s in sources.items():
        b=(folder/k).read_bytes()
        require(digest(b)==s["sha256"],"Archive changed "+k)
        if k.isdigit():
            if "excluded" not in s:
                observations.append(extract(k,b))
        else:
            raw[k]=b
    observations.sort()
    require(len({r[0] for r in observations})==len(observations),"Duplicate observation")
    require(len({r[1] for r in observations})==len(observations),"Duplicate clock")
    return dict(sources=sources,cpi=observations,tenors=TENORS,real=REAL,protocol=PROTOCOL,
                tradeEligible=False,state="ABSTAIN",**rates(raw))


def release():
    blob=FILE.read_bytes()
    require(digest(blob)==PIN,"Macro receipt")
    data=json.loads(zlib.decompress(base64.b64decode(json.loads(blob)["payload"])))
    design=(ROOT/"docs/INFLATION-RATES-PROTOCOL.md").read_bytes().replace(b"\r\n",b"\n")
    require(data["protocol"]==digest(design)==PROTOCOL and data["tradeEligible"] is False,"Design")
    return data


def cpi_rows(data):
    for m,t,key,*pair in data["cpi"]:
        for j,numbers in enumerate(pair):
            yield SIDS[2+j],m,1,t,numbers[7],key
            for age in range(7):
                period=shift(m,-age)
                if period>=data["cpi"][0][0]:
                    yield SIDS[j],period,age+1,t,numbers[6-age],key


def summary(data):
    result={}
    for s in SIDS[:2]:
        months={}
        for series,m,j,t,v,k in cpi_rows(data):
            if series==s:
                months.setdefault(m,{})[j]=v
        pairs=[(d[1],d[max(d)]) for d in months.values() if 1 in d and len(d)>1]
        result[s]=[len(pairs),sum(a!=b for a,b in pairs)]
    for k in ["2Y","3M"]:
        spreads=[]
        for day,*curve in data["curves"]:
            x,y=curve[TENORS.index("10Y")],curve[TENORS.index(k)]
            if None not in (x,y):
                spreads.append(x-y)
        result[k]=[len(spreads),sum(v<0 for v in spreads)]
    return result


SCHEMA="""
PRAGMA foreign_keys=ON;
CREATE TABLE measurement(
 series TEXT PRIMARY KEY REFERENCES series(id),
 frequency TEXT NOT NULL CHECK(frequency IN ('D','W','M','Q','Y','event')),
 scale INTEGER NOT NULL CHECK(scale IN (1,10,100,1000,10000,1000000)),
 timing TEXT NOT NULL CHECK(timing IN ('published','date-only'))
) STRICT;
CREATE TABLE dated(
 series TEXT REFERENCES measurement(series) NOT NULL,
 period TEXT NOT NULL CHECK(period<'2016-01-01'), value INTEGER NOT NULL,
 source TEXT REFERENCES source(id) NOT NULL,
 PRIMARY KEY(series,period)
) STRICT, WITHOUT ROWID;
CREATE TRIGGER date_only BEFORE INSERT ON dated
 WHEN (SELECT timing FROM measurement WHERE series=NEW.series) IS NOT 'date-only'
 BEGIN SELECT RAISE(ABORT,'Series requires release clock'); END;
CREATE TRIGGER clock_only BEFORE INSERT ON vintage
 WHEN (SELECT timing FROM measurement WHERE series=NEW.series) IS NOT 'published'
 OR NEW.published>='2016-01-01'
 BEGIN SELECT RAISE(ABORT,'Ineligible release'); END;
PRAGMA user_version=2;
"""


def specs():
    yield economic.SERIES,"M",1,"published"
    for s in SIDS:
        yield s,"M",10,"published"
    for s in TENORS:
        yield "UST-"+s,"D",100,"date-only"
    for s in REAL:
        yield s,"D",100,"date-only"
    yield "CPIAUCNS","M",1000,"date-only"
    yield "FEDFUNDS","M",100,"date-only"


def dated_rows(data):
    for day,*curve in data["curves"]:
        for name,value in zip(["UST-"+t for t in TENORS]+REAL,curve,strict=True):
            if value is not None:
                yield name,day,value,"us" if name.startswith("UST-") else name
    for s in ("CPIAUCNS","FEDFUNDS"):
        for period,v in data[s].items():
            yield s,period,v,s


def extend(db):
    data=release()
    require(db.execute("PRAGMA user_version").fetchone()==(0,),"Expected v1")
    db.executescript(SCHEMA)
    with db:
        acquired={}
        for k,r in data["sources"].items():
            source="CPI-"+k if k.isdigit() else k
            acquired[k]=economic.utc(datetime.fromisoformat(r["fetched"]))
            db.execute("INSERT INTO source VALUES (?,?,?,?,?)",
                       (source,r["url"],r["sha256"],acquired[k],r.get("note",r.get("excluded"))))
        for sid,freq,scale,mode in specs():
            if sid!=economic.SERIES:
                unit="1982-84=100" if sid=="CPIAUCNS" else "percent"
                if sid in SIDS or sid=="CPIAUCNS":
                    provider,license_url="BLS","https://www.bls.gov/opub/copyright-information.htm"
                elif sid.startswith("UST-"):
                    provider,license_url="US Treasury","https://www.law.cornell.edu/uscode/text/17/105"
                else:
                    provider,license_url="Federal Reserve Board via FRED","https://fred.stlouisfed.org/series/"+sid
                adjustment="SA" if sid in SIDS[:2] else "NSA"
                db.execute("INSERT INTO series VALUES (?,?,?,?,?,?)",
                           (sid,provider,unit,adjustment,license_url,PROTOCOL))
            db.execute("INSERT INTO measurement VALUES (?,?,?,?)",(sid,freq,scale,mode))
        for s,m,j,t,v,k in cpi_rows(data):
            key="CPI-"+k
            db.execute("INSERT INTO vintage VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (s,m,j,economic.utc(datetime.fromisoformat(t)),acquired[k],v,key,
                        "BLS Table A displayed changes; single source",key,None))
        db.executemany("INSERT INTO dated VALUES (?,?,?,?)",dated_rows(data))
    require(db.execute("PRAGMA integrity_check").fetchone()==("ok",),"Integrity")
    require(not db.execute("PRAGMA foreign_key_check").fetchall(),"References")


def create(target,previous=None):
    path=Path(target)
    path.touch(mode=0o600,exist_ok=False)
    try:
        with closing(sqlite3.connect(path)) as db:
            economic.populate(db)
            if previous:
                # Accept only a logical match for the pinned v1. Preserve the old file.
                uri=Path(previous).resolve().as_uri()+"?mode=ro"
                with closing(sqlite3.connect(uri,uri=True)) as old:
                    old.execute("PRAGMA trusted_schema=OFF")
                    require(old.execute("PRAGMA user_version").fetchone()==(0,),"Expected v1")
                    require(list(old.iterdump())==list(db.iterdump()),"Unrecognized v1 snapshot")
            extend(db)
    except Exception:
        path.unlink()
        raise


def query(db,series,at,mode="known",recorded=None):
    spec=db.execute("SELECT scale,timing FROM measurement WHERE series=?",(series,)).fetchone()
    require(spec and spec[1]=="published","No verified release clock")
    rows=economic.as_of(db,at,mode,recorded=recorded,series=series)
    return [dict(r,value=str(Decimal(r["value"])/spec[0])) for r in rows]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",type=Path)
    parser.add_argument("--create",type=Path)
    parser.add_argument("--previous",type=Path)
    args=parser.parse_args()
    data=release()
    if args.previous and not args.create:
        parser.error("--previous requires --create")
    if args.verify:
        require(rebuild(args.verify,data["sources"])==data,"Different reconstruction")
    if args.create:
        create(args.create,args.previous)
    print(canonical(summary(data)))
