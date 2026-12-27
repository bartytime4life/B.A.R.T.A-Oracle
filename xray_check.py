"""Read-only replication using v7 SQL, independent of the Python signal selection."""
import html
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
import coverage_check
import xray
from physical import require


QUERY="""
WITH panel AS MATERIALIZED (
 SELECT s.*,r.fp,r.fy,count(*) over(partition by s.cik,s.period) copies,
 cast(json_extract(facts,'$."cfo:1"[0][0]') as integer) cfo,
 cast(json_extract(facts,'$."cash:0"[0][0]') as integer) cash,
 cast(json_extract(facts,'$."due:0"[0][0]') as integer) due
 FROM submission s JOIN xray_report r USING(accession) WHERE form='10-Q'
), candidates AS (
 SELECT *,row_number() over(partition by cik order by period) seq
 FROM panel WHERE copies=1 AND fp IN ('Q1','Q2') AND fy GLOB '[0-9][0-9][0-9][0-9]'
 AND period>='2011' AND period<'2015' AND cfo<0 AND cash>=0 AND due>0
 AND cik NOT IN (SELECT cik FROM coverage_signal UNION SELECT cik FROM principal)
), pairs AS (
 SELECT a.cik,a.accession,a.cash>=a.due covered,b.accession follow,b.cfo,
 count(b.accession) over(partition by a.cik)=1 AND b.accepted>a.accepted AND b.fy=a.fy
 AND ((a.fp='Q1' AND b.fp='Q2') OR (a.fp='Q2' AND b.fp='Q3')) ok
 FROM candidates a LEFT JOIN panel b ON a.cik=b.cik AND julianday(b.period)-julianday(a.period) BETWEEN 77 AND 105
 WHERE a.seq=1
)
SELECT DISTINCT cik,accession,covered,CASE WHEN ok THEN follow END,CASE WHEN ok THEN cfo END FROM pairs ORDER BY cik
"""


def verify(path,folder=None):
    data=xray.release()
    coverage_check.verify(path)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        require(dict(db.execute("select * from policy_receipt"))["xray"]==xray.PIN,"Receipt")
        rows=db.execute(QUERY).fetchall()
        require(rows==db.execute("select cik,accession,covered,follow,next_cfo from xray_signal order by cik").fetchall()
                ==[(s["cik"],s["acc"],s["covered"],s["follow"],s["nextCfo"]) for s in data["signals"]],"Quarterly disagreement")
        print(len(rows),"quarter signals matched")
        gaps=db.execute(coverage_check.QUERY.split(", eligible AS")[0]+"""
        SELECT acc,coalesce(issued>=0 and paid>0,0) FROM panel WHERE operating<0 AND due IS NULL AND period<'2014'
        AND cik NOT IN (SELECT cik FROM principal)""",("C","C")).fetchall()
        require(len(gaps)==3030 and {a for a,ok in gaps if ok}=={s["acc"] for s in data["reviews"]},"Debt review universe")
        print(len(gaps),"debt gaps matched")
        leads=db.execute("""SELECT s.accession,s.follow FROM xray_signal s
            JOIN xray_report a ON a.accession=s.accession
            JOIN xray_quarter b ON b.accession=s.follow
            WHERE a.fp='Q1' AND s.next_cfo IS NULL AND b.cfo_ytd IS NOT NULL ORDER BY s.cik""").fetchall()
        require(len(leads)==375,"YTD candidates")
        print(len(leads),"Q1 pairs for duration and scope review")
        counts=dict(db.execute("select form,count(*) from xray_fact join submission using(accession) group by form"))
        require(counts=={k:v["raw"] for k,v in data["forms"].items()},"Fact reconciliation")
        print(counts)
    if folder:
        for r in data["reviews"]:
            if "sha256" not in r:
                continue
            p=folder/(r["acc"]+".txt")
            require(xray.lab.recovery.sha(p)==r["sha256"],"Source drift")
            s=p.read_bytes().split(b"</DOCUMENT>",1)[0].decode("latin1")
            text=" ".join(html.unescape(re.sub("<[^>]*>"," ",s)).split())
            if "anchor" in r:
                require(r["anchor"] in text,"Review anchor")
        print("Review receipts matched")


if __name__=="__main__":
    verify(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None)
