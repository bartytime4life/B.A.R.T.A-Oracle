"""Run once from an OS timer. Offline by default. No external notifications."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import time

import filings
from liquidity import ISSUERS
from quarterly import SYMBOLS

EXTRA={"3","4","5","S-3","S-1","F-3","25","25-NSE","NT 10-Q","NT 10-K","SC 13D"}
FORMS=filings.FORMS | EXTRA | {x+"/A" for x in EXTRA} | {"424B5","S-3ASR","15-12G"}


def capture(db, symbol, raw, now, origin):
    report,_=filings.index(raw, str(ISSUERS[symbol]), now, forms=FORMS)
    sha=filings.digest(raw)
    with db:
        db.execute("INSERT OR IGNORE INTO snapshots VALUES(?,?)",(sha,raw))
        new=[]
        for row in report["rows"]:
            payload=filings.encode(row)
            result=db.execute("INSERT OR IGNORE INTO queue VALUES(?,?,?,?,?)",
                              (symbol,row["accession"],filings.digest(payload),sha,payload))
            if result.rowcount:
                new.append(row["accession"])
        db.execute("INSERT INTO scans VALUES(?,?,?,?)",(symbol,origin,now,sha))
    return dict(symbol=symbol,new=new,sha256=sha,observed=now,origin=origin,
                state="INVESTIGATE" if new else "ABSTAIN",tradeEligible=False)


def setup(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS snapshots(sha TEXT PRIMARY KEY, raw BLOB NOT NULL);
    CREATE TABLE IF NOT EXISTS scans(symbol TEXT, origin TEXT, stamp TEXT, sha TEXT);
    CREATE TABLE IF NOT EXISTS queue(symbol TEXT, accession TEXT, revision TEXT,
      sha TEXT, payload BLOB, PRIMARY KEY(symbol,accession,revision));
    """)


def run(db, local=None, hours=24):
    setup(db)
    origin="local" if local else "sec"
    for symbol in SYMBOLS:
        last=db.execute("SELECT MAX(stamp) FROM scans WHERE symbol=? AND origin=?",
                        (symbol,origin)).fetchone()[0]
        now=datetime.now(timezone.utc)
        if not local and last and 0 <= (now-filings.instant(last)).total_seconds()<hours*3600:
            yield dict(symbol=symbol,last=last,state="ABSTAIN",reason="Not due")
            continue
        try:
            if local:
                raw=filings.read_limited(local/(symbol+"sub"))
            else:
                for delay in (1,5,30):
                    time.sleep(delay)
                    try:
                        raw=filings.fetch(str(ISSUERS[symbol]))
                        break
                    except ValueError:
                        if delay==30:
                            raise
            yield capture(db,symbol,raw,filings.stamp(datetime.now(timezone.utc)),origin)
        except (OSError,ValueError,KeyError,TypeError,sqlite3.Error):
            yield dict(symbol=symbol,last=last,state="ERROR",reason="Review source or archive")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive",type=Path)
    group=cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--online",action="store_true")
    group.add_argument("--local",type=Path)
    cli.add_argument("--hours",type=int,choices=range(1,169),metavar="1..168",default=24)
    args=cli.parse_args()
    with sqlite3.connect(args.archive) as db:
        results=list(run(db,args.local,args.hours))
        print(json.dumps(results))
        raise SystemExit(int(any(r["state"]=="ERROR" for r in results)))
