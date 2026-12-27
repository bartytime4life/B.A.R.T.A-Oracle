"""Recount BLS sign disagreements with SQLite and an independent HTML reader."""
from html.parser import HTMLParser
from pathlib import Path
import sqlite3
import sys
from contextlib import closing
from hashlib import sha256
import json


class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.year = None
        self.month = 0
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            name = dict(attrs).get("id","")
            self.year = int(name) if name.isdigit() and 1979<=int(name)<=2015 else None
            self.month = 0
        if tag == "tr" and self.year:
            self.cells = []

    def handle_data(self, data):
        if self.year and self.lasttag=="td" and data.strip():
            self.cells.append(data.strip())

    def handle_endtag(self, tag):
        if tag=="table":
            self.year=None
        if tag=="tr" and self.year and len(self.cells)==13 and self.cells[0]==str(self.year):
            self.month+=1
            if self.year==2015 and self.month>9:
                return
            if any("NA" in cell for cell in self.cells[4:7]):
                return
            self.rows.append((self.year*12+self.month,int(self.cells[1]),int(self.cells[3])))


def verify(raw, expected):
    parser=Rows()
    parser.feed(raw.decode("latin1"))
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE changes (t INTEGER PRIMARY KEY, a INTEGER, b INTEGER)")
        db.executemany("INSERT INTO changes VALUES (?,?,?)",parser.rows)
        actual=db.execute("""
          SELECT COUNT(*), SUM(a<0 AND b>=0), SUM(a>=0 AND b<0), SUM(abs(b-a))
          FROM changes""").fetchone()+db.execute("""
          SELECT COUNT(*), SUM((x.a+y.a+z.a<0) != (x.b+y.b+z.b<0))
          FROM changes x JOIN changes y ON x.t=y.t-1 JOIN changes z ON z.t=x.t+2
        """).fetchone()
    keys=("n","negativeToOther","otherToNegative","absoluteThousands","rollingN","rollingChanges")
    if actual!=tuple(expected[k] for k in keys):
        raise ValueError("Independent revision count failed")
    return actual


if __name__=="__main__":
    data=json.loads((Path(__file__).parent/"evidence/payroll.json").read_bytes())
    raw=(Path(sys.argv[1])/"rev").read_bytes()
    if sha256(raw).hexdigest()!=data["receipts"]["rev"]["sha256"]:
        raise ValueError("Source mismatch")
    print(verify(raw,data["stats"]))
