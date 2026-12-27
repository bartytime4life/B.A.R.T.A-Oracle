"""Offline benchmark for debt extraction with issuer-isolated partitions."""
import argparse
import json
import html
import re
import time
from pathlib import Path
import accounting
import xray_lab


def partition(cik,issuers):
    ordered=sorted(set(issuers),key=lambda i:accounting.digest(str(i).encode()))
    index=ordered.index(cik)
    return "reserved" if index==0 else "validation" if index==1 else "development"


def cases(split):
    if split not in ("development","validation"):
        raise ValueError("reserved")
    eligible=[r for r in accounting.release()["debt"] if r.get("usd") is not None]
    for row in eligible:
        if partition(row["cik"],[r["cik"] for r in eligible])==split:
            yield row


def run(folder,split,ask):
    for r in cases(split):
        raw=(folder/(r["acc"]+".txt")).read_bytes()
        accounting.require(accounting.digest(raw)==r["sha256"],"source mismatch")
        text=" ".join(html.unescape(re.sub("<[^>]*>"," ",raw.split(b"</DOCUMENT>",1)[0].decode("latin1"))).split())
        hits=list(re.finditer(r"current (?:portion|maturities|installments)|less current",text,re.I))
        excerpt="\n".join(text[max(0,h.start()-1100):h.end()+300] for h in hits[:5])
        baseline={int(accounting.Decimal(n.replace(",",""))*t["scale"]) for t in r["locations"]
                  if t["scale"] and not t["leases"] for n in t["numbers"][:1] if n.replace(",","").replace(".","",1).isdigit()}
        candidate={"usd":next(iter(baseline)) if len(baseline)==1 else None}
        row=dict(acc=r["acc"],split=split,baseline=xray_lab.score(r,candidate),state="ERROR",
                 excerpt=accounting.digest(excerpt.encode()),model="qwen3:8b")
        start=time.monotonic()
        try:
            row["state"]=xray_lab.score(r,ask(excerpt,row["model"]))
        except (ValueError,KeyError,TypeError,OSError,xray_lab.http.client.HTTPException):
            pass
        row["elapsed"]=round(time.monotonic()-start,4)
        yield row


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("folder",type=Path)
    ap.add_argument("--split",choices=["development","validation"],required=True)
    ap.add_argument("--local",required=True,action="store_true")
    args=ap.parse_args()
    for result in run(args.folder,args.split,xray_lab.ask):
        print(json.dumps(result))
