"""Second implementation of the primary comparison. Local Fama/French ZIP only."""
from decimal import Decimal as D, localcontext
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile


def verify(folder):
    ref=json.loads((Path(__file__).parent/"evidence"/"allocation.json").read_bytes())
    source=folder/"factors"
    if hashlib.sha256(source.read_bytes()).hexdigest()!=ref["sources"]["factors"]["sha256"]:
        raise ValueError("Input receipt changed")
    with zipfile.ZipFile(source) as z:
        raw=z.read(z.namelist()[0]).decode("latin1")
    with localcontext() as ctx:
        ctx.prec=45
        history=[]
        market=D(1)
        months=[]
        for line in raw.splitlines():
            if not re.match(r"^[0-9]{6},",line):
                continue
            stamp,premium,_,_,bill=line.split(",")
            if stamp>="201601":
                break
            stock=1+(D(premium)+D(bill))/100
            cash=1+D(bill)/100
            if stamp>="192801":
                previous=history[-11:-1]
                months.append((D(int(previous[-1]*10>sum(previous))),stock,cash))
            market*=stock
            history.append(market)
        if len(months)!=1056:
            raise ValueError("Expected 88 full years")
        constant=sum(a for a,_,_ in months)/len(months)
        def run(dynamic):
            equity,safe=D(0),D(1)
            for signal,growth,bills in months:
                weight=signal if dynamic else constant
                wealth=equity+safe
                fee=abs(weight*wealth-equity)/1000
                equity=(wealth-fee)*weight*growth
                safe=(wealth-fee)*(1-weight)*bills
            return float((equity*D(".999")+safe)**(D(1)/88)-1)
        target=ref["runs"]["1928-2015-10"]["Trend"]
        observed=(run(True),run(False))
        if max(abs(a-b) for a,b in zip(observed,[target["cagr"],target["matched"]["cagr"]]))>1e-9:
            raise ValueError("Independent calculation mismatch")
        return observed


if __name__=="__main__":
    print(verify(Path(sys.argv[1])))
