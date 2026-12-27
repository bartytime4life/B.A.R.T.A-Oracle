"""Offline, receipt-bound public release history. No network or portfolio access."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sqlite3

from physical import canonical, digest, require
import payroll

ROOT = Path(__file__).parent
FILE = ROOT / "evidence/economic.json"
PIN = "e0d7914ead615c621b18b4c2d034a811e8d7bfb3e40435ded15b30435dc93604"
PROTOCOL = "8a6965a379ae3dece8cabfc7ad1a8df7ec989d2621eb7e75e53e21bd09bb4d47"
SERIES = "CES-NFP-SA-CHANGE"
CUTOFF = "2016-01-01T00:00:00Z"
# Explicitly reviewed extracts, PDF page numbers count the cover as page one.
PDF = {
    "02031995": ("949e40256328926156574a7633f1831aabc7ac280462da105cdb79df43de4818",13,
                 [114348,114882,115092,115226],15),
    "06021995": ("0677518c9bea006566fb8d1f326925deea6f98d1292f02b28a6ca4653cf3df3c",12,
                 [116123,116302,116295,116194],17),
    "12072012": ("ff11ece6023af6d94738fc9fefb6765aa61b04d2f5cce69a3512029569e3c09d",13,None,1)
}
NOTES = {
    "07091997":"Archive filename differs. Header dates the release July 3.",
    "01192000":"Archive filename differs. Header dates the release January 7.",
    "11051998":"Special 1:30 pm EST release.",
    "12062002":"December 9 replacement corrected establishment data. No precise clock. Original unavailable here.",
    "05052006":"Reissued for April 2005 household tables A-1 to A-9. Establishment data unaffected.",
    "07032008":"July 10 reissue affected household estimates only. Establishment B tables unchanged.",
    "01082010":"Household table A-13 replaced for incorrect periods. PDF and analysis unaffected.",
    "12072012":"Correction concerns women employees, not all employees. HTML says EDT. PDF page 1 confirms EST, consistent with December in New York.",
    "02062015":"February 6 reissue corrected household population-control adjustment in table C only."
}


def prior(day):
    return day.replace(day=1)-timedelta(days=1)


def differences(levels):
    return [levels[i]-levels[i-1] for i in (-1,-2,-3)]


def changes(text):
    row = re.search(r"Total nonfarm\.{2,} +([^\r\n]+)",text,re.I)
    old = re.search(r"Total1?\.{4,}[ |]+(1[0-9][0-9],[^\r\n]+)",text)
    if row or old:
        a = [int(n.replace(",","")) for n in re.findall(r"-?[0-9,]+",(row or old)[1])]
        require(len(a)==(11 if row else 10),"B-1 layout")
        result = differences(a[6:10])
        require(not row or a[10]==result[0],"B-1 change")
        return result,"B-1 levels"
    match = re.search(r">Total nonfarm</p></th>(.*?)</tr>",text,re.S)
    require(match,"Summary B")
    a = re.findall('datavalue">([-+0-9]+)<',match[1])
    require(len(a)==4,"Summary layout")
    return list(map(int,a[:0:-1])),"Summary B changes"


def extract(key,raw):
    name = {"07091997":"07031997","01192000":"01072000"}.get(key,key)
    day = datetime.strptime(name,"%m%d%Y").date()
    period = prior(day)
    if key in PDF and PDF[key][2]:
        _,hour,levels,page = PDF[key]
        return period,f"{day}T{hour}:30:00Z",differences(levels),f"B-1 PDF p. {page}"
    text = raw.decode("latin1")
    section = " ".join(text.lower().split())
    position = section.find("embargo")
    lead = section[max(position-120,0):max(position,0)+3600]
    title = payroll.MONTHS[period.month-1].lower()+" "+str(period.year)
    require(re.search("employment situation[^a-z]{1,12}"+title,lead),"Period "+key)
    require(f"{payroll.MONTHS[day.month-1].lower()} {day.day}, {day.year}" in lead[:550],"Date "+key)
    if key=="12062002":
        require("replaces usdl 02-669" in lead,"Replacement")
        return period,None,None,"Replacement"
    if "correct" in lead[:1300] or "reissued" in lead[:1300]:
        require(key in NOTES,"Review "+key)
    clock = re.search(r"(8:30 a|1:30 p)\.m\.? *\((est|edt)\)",lead[:550])
    require(clock,"Time "+key)
    hour = (8 if clock[1][0]=="8" else 13)+(5 if clock[2]=="est" else 4)
    values,method = changes(text)
    if key=="12072012":
        require(values==[146,138,132] and hour==12,"PDF reconciliation")
        hour=PDF[key][1]
    return period,f"{day}T{hour}:30:00Z",values,method


def rebuild(folder,receipts):
    def read(key):
        receipt=receipts[key]
        raw=(folder/key).read_bytes()
        require(digest(raw)==receipt["sha256"],"Changed archive "+key)
        return raw
    for k,(pin,*_) in PDF.items():
        require(digest(read(k+".pdf"))==pin,"Reviewed PDF")
    revision=read("rev")
    ref=payroll.table(revision)
    # Preserve verified partial rows without turning the redesign placeholders into zeros.
    block=revision.decode("latin1").split('<table id="2003"')[1].split("<tbody>")[1].split("</tr>")
    for i,known in [(2,[-108,-124]),(3,[-48])]:
        cells=re.findall(r"<td>(.*?)</td>",block[i])
        require("NA***" in cells and list(map(int,cells[1:1+len(known)]))==known,"Partial release")
        ref[f"2003-0{i+1}"]=known
    rows=[]
    issues=[]
    for key in sorted(k for k in receipts if k.isdigit()):
        period,stamp,values,method=extract(key,read(key))
        require(stamp is None or stamp<CUTOFF,"Reserved")
        for stage in range(1,4):
            month=str(period)[:7]
            period=prior(period)
            if not "1994-01"<=month<="2015-09":
                continue
            if not stamp or stage>len(ref[month]):
                issues.append([month,stage,key,"replacement" if not stamp else "survey redesign"])
            elif values[stage-1]!=ref[month][stage-1]:
                issues.append([month,stage,key,"archive conflict",values[stage-1],ref[month][stage-1]])
            else:
                rows.append([month,stage,stamp,values[stage-1],key,method])
    pairs=[(r[0],r[1]) for r in rows+issues]
    require(len(set(pairs))==len(pairs)==261*3,"Incomplete release inventory")
    return dict(series=SERIES,unit="thousand jobs",adjustment="SA",rows=sorted(rows),
                issues=sorted(issues),sources=receipts,notes=NOTES,protocol=PROTOCOL,
                state="ABSTAIN",tradeEligible=False)


def release():
    raw=FILE.read_bytes()
    require(digest(raw)==PIN,"Economic receipt")
    data=json.loads(raw)
    design=(ROOT/"docs/ECONOMIC-VINTAGE-PROTOCOL.md").read_bytes().replace(b"\r\n",b"\n")
    require(data["protocol"]==digest(design)==PROTOCOL and data["tradeEligible"] is False,"Policy")
    return data


SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE series(id TEXT PRIMARY KEY, agency TEXT NOT NULL, unit TEXT NOT NULL,
 adjustment TEXT NOT NULL, license_url TEXT NOT NULL, protocol TEXT NOT NULL) STRICT;
CREATE TABLE source(id TEXT PRIMARY KEY, url TEXT NOT NULL, sha256 TEXT NOT NULL,
 acquired TEXT NOT NULL, note TEXT) STRICT;
CREATE TABLE vintage(series TEXT REFERENCES series(id) NOT NULL, period TEXT NOT NULL,
 stage INTEGER NOT NULL CHECK(stage>0), published TEXT NOT NULL, acquired TEXT NOT NULL,
 value INTEGER NOT NULL, source TEXT REFERENCES source(id) NOT NULL, method TEXT NOT NULL,
 corroboration TEXT REFERENCES source(id) NOT NULL, supplement TEXT REFERENCES source(id),
 PRIMARY KEY(series,period,stage), UNIQUE(series,period,published),
 CHECK(published<acquired)) STRICT;
CREATE INDEX release_order ON vintage(series,published);
CREATE TABLE quarantine(series TEXT REFERENCES series(id), period TEXT, stage INTEGER,
 source TEXT REFERENCES source(id), reason TEXT, archive_value INTEGER, ledger_value INTEGER,
 PRIMARY KEY(series,period,stage)) STRICT;
CREATE VIEW intervals AS SELECT *,
 lead(published) OVER (PARTITION BY series,period ORDER BY published) AS superseded_by_next_verified
 FROM vintage;
"""


def utc(instant):
    require(instant.utcoffset() is not None,"Offset required")
    return instant.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00","Z")


def populate(db):
    data=release()
    db.executescript(SCHEMA)
    with db:
        db.execute("INSERT INTO series VALUES (?,?,?,?,?,?)",
                   (SERIES,"BLS",data["unit"],data["adjustment"],payroll.BLS+"opub/copyright-information.htm",PROTOCOL))
        acquired={}
        for key,r in data["sources"].items():
            acquired[key]=utc(datetime.fromisoformat(r["fetched"]))
            db.execute("INSERT INTO source VALUES (?,?,?,?,?)",
                       (key,r["url"],r["sha256"],acquired[key],data["notes"].get(key)))
        for period,stage,stamp,value,key,method in data["rows"]:
            extra=key+".pdf" if key in PDF else None
            available=max(acquired[key],acquired["rev"],acquired.get(extra,""))
            db.execute("INSERT INTO vintage VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (SERIES,period,stage,utc(datetime.fromisoformat(stamp)),available,value,key,method,"rev",extra))
        for row in data["issues"]:
            db.execute("INSERT INTO quarantine VALUES (?,?,?,?,?,?,?)",(SERIES,*row,*([None]*(6-len(row)))))
    require(db.execute("PRAGMA integrity_check").fetchone()==("ok",),"Integrity")
    require(not db.execute("PRAGMA foreign_key_check").fetchall(),"Reference")


def as_of(db,instant,mode="known",*,recorded=None,series=SERIES):
    stamp=utc(instant)
    require(stamp[:10]<CUTOFF[:10],"Reserved")
    require(mode in ("original","known"),"Unsupported replay mode")
    end=utc(recorded) if recorded is not None else "9999"
    # Rank after both filters. Never project the future supersession clock into replay.
    return [dict(zip(("period","stage","published","value","source","acquired","method"),r))
            for r in db.execute("""
            WITH eligible AS (
             SELECT *, row_number() OVER (PARTITION BY period ORDER BY published DESC) AS position
             FROM vintage WHERE series=? AND published<=? AND acquired<=?
             AND (?='known' OR stage=1))
            SELECT period,stage,published,value,source,acquired,method FROM eligible
            WHERE position=1 ORDER BY period""",(series,stamp,end,mode))]


def study(db):
    periods={}
    for p,j,v,t in db.execute("SELECT period,stage,value,published FROM vintage WHERE series=?",(SERIES,)):
        periods.setdefault(p,{})[j]=(v,t)
    compared=[]
    for p,items in sorted(periods.items()):
        if 1 not in items:
            continue
        m=datetime.fromisoformat(p+"-01")
        keys=[p,str(prior(m).date())[:7],str(prior(prior(m)).date())[:7]]
        if not all(1 in periods.get(k,{}) and j in periods[k] for j,k in enumerate(keys,1)):
            continue
        if any(periods[k][j][1]!=items[1][1] for j,k in enumerate(keys,1)):
            continue
        first=sum(periods[k][1][0] for k in keys)
        known=sum(periods[k][j][0] for j,k in enumerate(keys,1))
        compared.append((p,first,known))
    return dict(complete=sum(len(v)==3 for v in periods.values()),windows=len(compared),
                differences=[r for r in compared if (r[1]<0)!=(r[2]<0)])


def create(path):
    # Reserve a new file exclusively so a rebuild cannot overwrite an existing archive.
    path=Path(path)
    path.touch(exist_ok=False,mode=0o600)
    try:
        with closing(sqlite3.connect(path)) as db:
            populate(db)
    except Exception:
        path.unlink()
        raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",type=Path)
    parser.add_argument("--create",type=Path)
    parser.add_argument("--at",type=datetime.fromisoformat)
    parser.add_argument("--recorded",type=datetime.fromisoformat)
    parser.add_argument("--mode",choices=("known","original"),default="known")
    args=parser.parse_args()
    if args.recorded and not args.at:
        parser.error("--recorded requires --at")
    data=release()
    if args.verify:
        require(rebuild(args.verify,data["sources"])==data,"Replay differs")
    if args.create:
        create(args.create)
    with closing(sqlite3.connect(":memory:")) as db:
        populate(db)
        print(canonical(as_of(db,args.at,args.mode,recorded=args.recorded) if args.at else study(db)))


if __name__=="__main__":
    main()
