"""Independent SQL cohort reconstruction from normalized v6 facts. No network."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys

from physical import require

QUERY="""
WITH one AS (
 SELECT cik,period,MIN(accession) AS acc,MIN(accepted) AS accepted
 FROM submission WHERE form='10-K' AND (?<>'B' OR substr(period,6)='12-31')
 GROUP BY cik,period HAVING COUNT(*)=1
), panel AS (
 SELECT one.*,CASE WHEN ?='D' AND COUNT(*) FILTER(WHERE concept='cfo')=0
 THEN MAX(amount) FILTER(WHERE concept='continuing') ELSE MAX(amount) FILTER(WHERE concept='cfo') END operating,
 MAX(amount) FILTER(WHERE concept='issued') issued,MAX(amount) FILTER(WHERE concept='paid') paid,
 MAX(amount) FILTER(WHERE concept='due') due
 FROM one LEFT JOIN reported_usd ON accession=acc GROUP BY acc
), eligible AS (
 SELECT *, ROW_NUMBER() OVER (PARTITION BY cik ORDER BY period) position
 FROM panel WHERE operating<0 AND due>0 AND issued>=0 AND paid>0 AND period<'2014'
 AND cik NOT IN (SELECT cik FROM principal)
), pairs AS (
 SELECT x.cik,x.acc,x.issued>=x.paid funded,COUNT(y.acc) n,
 CASE WHEN COUNT(y.acc)=1 AND MAX(y.accepted)>x.accepted THEN MAX(y.acc) END follow,
 MAX(y.operating) outcome
 FROM eligible x LEFT JOIN panel y ON x.cik=y.cik
 AND julianday(y.period)-julianday(x.period) BETWEEN 350 AND 380
 WHERE x.position=1 GROUP BY x.cik
)
SELECT cik,acc,funded,follow,CASE WHEN n=0 THEN 'No following period'
 WHEN follow IS NULL THEN 'Ambiguous or earlier filing' WHEN outcome IS NULL THEN 'Cash flow absent'
 WHEN outcome>0 THEN 'Positive' ELSE 'Nonpositive' END FROM pairs ORDER BY cik
"""


def verify(path):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        require(db.execute("PRAGMA integrity_check").fetchone()==("ok",),"Integrity")
        require(not db.execute("PRAGMA foreign_key_check").fetchall(),"References")
        for code in "BCD":
            actual=db.execute(QUERY,(code,code)).fetchall()
            stored=db.execute("SELECT cik,accession,funded,follow,status FROM coverage_signal WHERE design=? ORDER BY cik",
                              (code,)).fetchall()
            require(actual and actual==stored,"SQL disagreement "+code)
            print(code,len(actual),"matched")


if __name__=="__main__":
    verify(sys.argv[1])
