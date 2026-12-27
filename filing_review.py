"""Check original SEC headers independently of the financial model."""
import argparse
import re
from datetime import datetime
from chronology import Path,release,pop,canonical,digest,require,json

FILE=pop.tr.ac.rc.ROOT/"evidence/filing-review.json"
PIN="c44595ad6642da06a69cc07d3ddcf306977b7b8d3c898c5e1ea8fd46ae10a799"


def review(folder):
    items=[]
    for r in release()["records"]:
        if r[16]!="Form 15 or 25":
            continue
        acc=Path(r[17]).stem
        p=folder/(acc+".txt")
        raw=p.read_bytes()
        header=raw.split(b"</SEC-HEADER>",1)[0].decode("latin1")
        def field(pattern):
            m=re.search(pattern,header)
            require(m is not None,"header "+acc)
            return m.group(1)
        kind=field(r"CONFORMED SUBMISSION TYPE:\s*([\w/-]+)")
        accepted=datetime.strptime(field(r"<ACCEPTANCE-DATETIME>(\d{14})"),"%Y%m%d%H%M%S").isoformat(sep=" ")
        require(kind.startswith(("15-","15F-","25")) and field(r"ACCESSION NUMBER:\s*([0-9-]+)")==acc and
                r[0] in {int(v) for v in re.findall(r"CENTRAL INDEX KEY:\s*(\d+)",header)}
                and r[3]<accepted<("2014" if r[8] else "2016"),"identity "+acc)
        items.append(dict(cik=r[0],signal=r[2],accession=acc,form=kind,accepted=accepted,
                          url=pop.SEC+r[17],sha256=digest(raw),state="INVESTIGATE"))
    return items


def receipts():
    raw=FILE.read_bytes()
    require(digest(raw)==PIN,"filing receipt")
    return json.loads(raw)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("folder",type=Path)
    args=ap.parse_args()
    require(review(args.folder)==receipts(),"review drift")
    print("Verified original filing headers",len(receipts()))
