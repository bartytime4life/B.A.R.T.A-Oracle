"""Historical Board dates and transportation principal stress. Offline only."""
import argparse
import html
import json
import re
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

import macro
from physical import canonical, digest, require

ROOT = Path(__file__).resolve().parent
FILE = ROOT / "evidence/policy.json"
PIN = "96274a1964589742f15e2911c29fc4a8929d90f396c91275f2de14b6f7b83ece"
PROTOCOL = "b59950ba3a714cc8a2aaf307c153254e42a5c0be6c3b43429c73cd098de352d3"
BOARD = "https://www.federalreserve.gov/"
BASE = BOARD + "monetarypolicy/"
TAGS = ["LongTermDebtMaturitiesRepaymentsOfPrincipal" + suffix for suffix in
        ("InNextTwelveMonths", "InYearTwo", "InYearThree", "InYearFour", "InYearFive", "AfterYearFive")]
ISSUERS = {
    "AA": ("American Airlines Group", "Debt and capital lease table"),
    "CAR": ("Avis Budget", "Corporate debt only, excludes vehicle programs"),
    "DAL": ("Delta Air Lines", "Debt principal before discount amortization"),
    "JBLU": ("JetBlue", "Includes first put date convention"),
    "UAL": ("United Continental", "Parent consolidated schedule"),
    "SAVE": ("Spirit Airlines", "Scheduled debt payments"),
    "ODFL": ("Old Dominion Freight Line", "Long-term debt, table in thousands"),
    "YELL": ("YRC Worldwide", "Total obligations in maturity table"),
}


def stress(principal, benchmark, spread, percent):
    """USD to annualized USD cents. Only the refinanced face amount reprices."""
    require(all(type(x) is int for x in (principal, benchmark, spread, percent)), "Integer inputs")
    require(0 <= principal <= 900_000_000_000 and 0 <= percent <= 100, "Funding")
    require(max(abs(benchmark), abs(spread)) <= 1000, "Shock")
    funded = principal * percent
    numerator = funded * (benchmark + spread)
    return dict(fundedCents=funded, gapCents=principal*100-funded,
                annualDeltaCents=(1 if numerator >= 0 else -1)*((abs(numerator)+5000)//10000))


def match_table(raw, code, amounts):
    body = " ".join(html.unescape(re.sub("<[^>]*>", " ", raw.decode("utf8", "replace"))).split())
    scale = 1000 if code == "ODFL" else 1000000
    tokens = []
    for value in amounts:
        require(type(value) is int and 0 <= value and value % (scale//10) == 0, "Scale")
        label = f"{value//scale:,}" + (f".{value%scale*10//scale}" if value%scale else "")
        tokens.append(r"(?<![\d.,(])" + re.escape(label) + r"(?:\.0)?(?![\d.,])" if value else "—")
    require(re.search(".{0,105}?".join(tokens), body), "Principal sequence")


def schedules(archive, folder):
    results, exclusions, hashes = [], [], {}

    def read(root, key):
        raw = (root/key).read_bytes()
        hashes[key] = digest(raw)
        return json.loads(raw)

    for code, (name, scope) in ISSUERS.items():
        sub = read(archive, code+"sub")
        facts = read(archive, code+"facts")
        cik = int(facts["cik"])
        require(cik == int(sub["cik"]), "Entity")
        files = [sub["filings"]["recent"], read(folder, code+"older")]
        for year in range(2011, 2015):
            end = f"{year}-12-31"
            candidates = [(f, i) for f in files for i,t in enumerate(f["form"])
                          if t=="10-K" and f["reportDate"][i]==end and end < f["filingDate"][i] < "2016"]
            if len(candidates) != 1:
                exclusions.append([code,year,"No unique original report in archive"])
                continue
            f,i = candidates[0]
            accession = f["accessionNumber"][i]
            amounts, missing = [], []
            for j, tag in enumerate(TAGS):
                rows = facts["facts"]["us-gaap"].get(tag,{}).get("units",{}).get("USD",[])
                vals = {x["val"] for x in rows if x["accn"]==accession and x["end"]==end
                        and x["form"]=="10-K" and not x.get("start") and x["filed"]==f["filingDate"][i]}
                if len(vals)==1:
                    amounts.append(vals.pop())
                else:
                    missing.append(j+1)
            if missing:
                exclusions.append([code,year,"Missing or ambiguous buckets "+str(missing)])
                continue
            raw = (folder/(code+str(year))).read_bytes()
            match_table(raw,code,amounts)
            url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/"+f["primaryDocument"][i]
            accepted = f["acceptanceDateTime"][i]
            require(end < accepted < "2016" and sum(amounts)>0, "Filing window")
            results.append(dict(code=code,name=name,scope=scope,end=end,cik=cik,accession=accession,
                                filed=f["filingDate"][i],accepted=accepted,usd=amounts,url=url,sha256=digest(raw)))
    return sorted(results,key=lambda r:r["accepted"]), exclusions, hashes


def rebuild(archive, folder):
    board = json.loads((folder/"board.json").read_bytes())
    events, targets = board["events"], board["targets"]
    require(len(events)==len(set(r[0] for r in events))==214 and events==sorted(events), "Events")
    for day, _, statement, url, minutes in events:
        for value in (day,statement,minutes):
            if value:
                require("1994" <= day <= date.fromisoformat(value).isoformat() < "2016", "Calendar")
        require((not statement and not url) or (statement and url.startswith(BOARD)), "Board source")
    require(len(targets)==len(set(r[0] for r in targets))==61 and targets==sorted(targets), "Actions")
    for day, low, high in targets:
        require(0 <= low <= high and high-low in (0,25), "Bounds")
        announcement = "2015-12-16" if day=="2015-12-17" else day
        require(sum(r[2]==announcement for r in events)==1, "Statement date")
    rows, gaps, hashes = schedules(archive,folder)
    return dict(events=events,targets=targets,schedules=rows,excluded=gaps,archive=hashes,tags=TAGS,
                calendar=BASE+"fomchistorical",tables=[BASE+"openmarket_archive.htm",BASE+"openmarket.htm"],
                note=BOARD+"newsevents/pressreleases/20151216a1.htm",reviewed="2026-12-27",
                protocol=PROTOCOL,tradeEligible=False)


def release():
    raw = FILE.read_bytes().replace(b"\r\n",b"\n")
    require(digest(raw)==PIN, "Policy receipt")
    design = (ROOT/"docs/POLICY-PROTOCOL.md").read_bytes().replace(b"\r\n",b"\n")
    data = json.loads(raw)
    require(digest(design)==data["protocol"]==PROTOCOL and data["tradeEligible"] is False, "Design")
    return data


def create(target):
    path = Path(target)
    data = release()
    macro.create(path)
    try:
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
            BEGIN;
            CREATE TABLE fomc(end_day TEXT PRIMARY KEY, event TEXT, statement_day TEXT,
                statement_url TEXT, minutes_day TEXT, calendar TEXT, normalized_sha256 TEXT) STRICT;
            CREATE TABLE policy_target(board_day TEXT PRIMARY KEY, low_bp INTEGER, high_bp INTEGER,
                statement_day TEXT, board_url TEXT, implementation_note TEXT) STRICT;
            CREATE TABLE principal(accession TEXT PRIMARY KEY, cik INTEGER, issuer TEXT, scope TEXT,
                period_end TEXT, accepted TEXT, filed TEXT, y1 INTEGER,y2 INTEGER,y3 INTEGER,
                y4 INTEGER,y5 INTEGER,later INTEGER,url TEXT,sha256 TEXT) STRICT;
            CREATE TABLE principal_gap(code TEXT, year INTEGER, reason TEXT, PRIMARY KEY(code,year)) STRICT;
            CREATE TABLE policy_receipt(name TEXT PRIMARY KEY, sha256 TEXT) STRICT;
            PRAGMA user_version=3;
            """)
            with db:
                for r in data["events"]:
                    db.execute("INSERT INTO fomc VALUES(?,?,?,?,?,?,?)",
                               (*r,data["calendar"]+r[0][:4]+".htm",digest(canonical(r).encode())))
                for day,low,high in data["targets"]:
                    last = day=="2015-12-17"
                    db.execute("INSERT INTO policy_target VALUES(?,?,?,?,?,?)",
                               (day,low,high,"2015-12-16" if last else day,
                                data["tables"][int(day>="2003")],data["note"] if last else None))
                for r in data["schedules"]:
                    db.execute("INSERT INTO principal VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                               (r["accession"],r["cik"],r["name"],r["scope"],r["end"],r["accepted"],
                                r["filed"],*r["usd"],r["url"],r["sha256"]))
                db.executemany("INSERT INTO principal_gap VALUES(?,?,?)",data["excluded"])
                db.executemany("INSERT INTO policy_receipt VALUES(?,?)",
                               dict(data["archive"],policy=PIN,protocol=PROTOCOL).items())
            require(db.execute("PRAGMA integrity_check").fetchone()==("ok",), "Database integrity")
    except Exception:
        path.unlink()
        raise


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",nargs=2,type=Path,metavar=("SEC","INPUTS"))
    parser.add_argument("--create",type=Path)
    args = parser.parse_args()
    data = release()
    if args.verify:
        require(rebuild(*args.verify)==data,"Reconstruction")
    if args.create:
        create(args.create)
    print({k:len(data[k]) for k in ("events","targets","schedules","excluded")})
