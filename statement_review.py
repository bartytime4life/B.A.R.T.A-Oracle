"""Optional offline HTML extraction. No XBRL facts or labels used to select rows."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

ROW=re.compile(r"^(?:total )?(?:net )?cash(?: flows?)?\b.{0,90}\boperating activit(?:y|ies)\b",re.I)
DEBT=re.compile(r"current (?:portion|maturit|installment)|debt due (?:in|within) one year",re.I)
RISK=re.compile(r"restat(?:ed|ement)|reclassifi(?:ed|cation)|discontinued operations|change in accounting|business combinations?",re.I)


def first_value(line):
    m=re.match(r"\s*\$?\s*(\()?\s*\$?\s*(-?[\d,]+(?:\.\d+)?)\s*(\))?",line)
    if not m or bool(m[1])!=bool(m[3]) or not re.fullmatch(r"-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?",m[2]):
        return None
    return str(Decimal(m[2])*(-1 if m[1] else 1)) if "," not in m[2] else str(Decimal(m[2].replace(",",""))*(-1 if m[1] else 1))


def scan(path):
    from lxml import html
    raw=path.read_bytes()
    doc=raw.split(b"</DOCUMENT>",1)[0]
    root=html.fromstring(doc,parser=html.HTMLParser(no_network=True,recover=True))
    text=" ".join(root.text_content().split())
    out=dict(sha256=hashlib.sha256(raw).hexdigest(),alerts=sorted({x[0].lower() for x in RISK.finditer(text)}),cash=[],debt=[])
    for i,t in enumerate(root.iter("table")):
        scale=None
        for j,tr in enumerate(t.iter("tr")):
            cells=[" ".join(td.text_content().split()) for td in tr if td.tag in ("td","th")]
            line=" ".join(" ".join(cells).split())
            if not line:
                continue
            if j<12:
                hit=re.search(r"\bin (thousands|millions)\b",line,re.I)
                if hit:
                    scale=1000 if hit[1].lower()=="thousands" else 1000000
            hit=ROW.match(line)
            debt=DEBT.search(line[:100])
            if hit and not re.search(r"discontinued|continuing|adjustment|reconcile|per share",line[:120],re.I):
                v=first_value(line[hit.end():].lstrip(": "))
                if v is not None:
                    out["cash"].append(dict(table=i+1,row=j+1,value=v,scale=scale))
            if debt:
                out["debt"].append(dict(table=i+1,row=j+1,leases="lease" in line.lower(),scale=scale,
                    numbers=re.findall(r"(?<!\w)\d[\d,]*(?:\.\d+)?",line[debt.end():])[:4]))
    return out


if __name__=="__main__":
    from concurrent.futures import ProcessPoolExecutor
    ap=argparse.ArgumentParser()
    ap.add_argument("database",type=Path)
    ap.add_argument("filings",type=Path)
    ap.add_argument("cache",type=Path)
    args=ap.parse_args()
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(args.database.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        refs=dict(db.execute("SELECT accession,json_extract(doc,'$.sha256') FROM original_instance"))
    args.cache.mkdir(exist_ok=True,parents=True)
    todo=[a for a in sorted(refs) if not (args.cache/a).exists()]
    with ProcessPoolExecutor(3) as pool:
        for a,r in zip(todo,pool.map(scan,[args.filings/(a+".txt") for a in todo])):
            if refs[a]!=r["sha256"]:
                raise ValueError("Source changed "+a)
            with (args.cache/a).open("x",encoding="utf8") as f:
                json.dump(r,f,sort_keys=True)
