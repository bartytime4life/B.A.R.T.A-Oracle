"""Private monthly archives in, aggregate research statistics out. No network or orders."""
import csv
import io
import json
import math
from pathlib import Path
from statistics import fmean, stdev
import sys
import zipfile

from physical import canonical, digest, require

ROOT=Path(__file__).parent
FILE=ROOT/"evidence"/"allocation.json"
PIN="e17066e71d85b616118a17f5e0ff1c594b8525145a107f93dff5d4fa125435e7"
PROTOCOL="6b92c664c1899016048657cfe762d7e7f95a3fa66a1f655ca018605e71c8056a"
FRENCH="https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/"
URLS={"factors":FRENCH+"ftp/F-F_Research_Data_Factors_CSV.zip",
      "old":FRENCH+"Data_Library/Historical_Archives/08%202015%20Update/ftp/F-F_Research_Data_Factors_CSV.zip"}
GOV={"cpi":("CPIAUCNS",191301),"bill":("TB3MS",193401),"dgs":("GS10",195304),"unemp":("UNRATENSA",194801)}
URLS.update({k:"https://fred.stlouisfed.org/graph/fredgraph.csv?id="+v[0] for k,v in GOV.items()})
HASHES={
    "bill":"276cea746442ecdea400333337901c0c566676a3b8e1626db2f6700ab2932f91",
    "cpi":"f6db628852b6dc4cb4a7b5c881ccaba61f2ea12edbf7fb16df564b3017be4876",
    "dgs":"8c689104d326b3d239b5cfd4af2c6e6843aee6f8cb50d9476447a0adeaf8157a",
    "factors":"f1a8f8fbe751f733e5d4382744cbf0732160a288f10af8aba400867d8fa029ba",
    "old":"d40f89a404b677d1bb071b1554acaa71ec50c7d50b46b1c2037e55230b0d1b4c",
    "unemp":"83267876d52b9b69633edb7dba1fe812bdfcec7b21de6af23ae03d4915e4e287"}
PERIODS=[(1928,2015),(1928,1969),(1970,1999),(2000,2015)]
RULES=("Equity","80% equity","60% equity","50% equity","Bills","Trend","Momentum","Volatility","Blend")


def months(start,end):
    while start<=end:
        yield start
        start+=89 if start%100==12 else 1


def parse(key,raw):
    if key in GOV:
        series,first=GOV[key]
        it=csv.reader(io.StringIO(raw.decode("utf-8-sig")))
        require(next(it)==["observation_date",series],"Header")
        data={}
        for day,v in it:
            m=int(day[:7].replace("-",""))
            require(day==f"{m//100:04}-{m%100:02}-01" and m not in data,"Date")
            if not v:
                require(key in ("cpi","unemp") and m==202510,"Unexpected gap")
                data[m]=None
            else:
                n=float(v)
                require(math.isfinite(n) and (n>0 if key=="cpi" else -10<n<100),"Invalid value")
                data[m]=n
        end=202611
    else:
        require(key in ("old","factors"),"Source")
        first,end=192607,201507 if key=="old" else 202610
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            info,=z.infolist()
            require(info.file_size<200000 and info.filename.lower().endswith(".csv"),"Archive")
            lines=z.read(info).decode("latin1").splitlines()
        i=next(i for i,x in enumerate(lines) if x.strip()==",Mkt-RF,SMB,HML,RF")
        data={}
        for line in lines[i+1:]:
            if not line.strip():
                break
            m,mkt,_,_,bill=line.split(",")
            m=int(m)
            eq,rf=(float(mkt)+float(bill))/100,float(bill)/100
            require(m not in data and -1<eq<2 and -.1<rf<.1 and float(mkt)!=-99.99,"Return")
            data[m]=(eq,rf)
    require(list(data)==list(months(first,end)),"Coverage mismatch")
    return data


def signals(series):
    # wealth[j] is the level after j observations. Month i uses levels through i-2.
    wealth=[1.]
    schedule={}
    pairs=list(series.values())
    for i,(m,(eq,rf)) in enumerate(series.items()):
        if i>=13:
            trailing=pairs[i-13:i-1]
            vol=stdev(x for x,_ in trailing)*math.sqrt(12)
            target=min(1.,.10/vol) if vol else 1.
            trend=float(wealth[i-1]>fmean(wealth[i-10:i]))
            momentum=float(math.prod(1+x for x,_ in trailing)>math.prod(1+y for _,y in trailing))
            schedule[m]=[1.,.8,.6,.5,0.,trend,momentum,target,(trend+target)/2]
        wealth.append(wealth[-1]*(1+eq))
    return schedule


def simulate(pairs,weights,bp):
    require(type(bp) is int and bp in (0,10,25,50) and len(pairs)==len(weights)>0,"Scenario")
    cost=bp/10000
    before=trades=0.
    net=[]
    for (eq,rf),w in zip(pairs,weights):
        require(0<=w<=1 and -1<eq<2 and -.1<rf<.1,"Invalid month")
        traded=abs(w-before)
        growth=w*(1+eq)+(1-w)*(1+rf)
        net.append((1-cost*traded)*growth-1)
        before=w*(1+eq)/growth
        trades+=traded
    net[-1]=(1+net[-1])*(1-cost*before)-1
    return net,(trades+before)*12/len(net)


def cagr(net):
    return math.expm1(fmean(map(math.log1p,net))*12)


def metrics(net,turnover,weights,inflation):
    value=peak=1.
    depth=0.
    underwater=maximum=0
    for r in net:
        value*=1+r
        peak=max(peak,value)
        depth=min(depth,value/peak-1)
        underwater=0 if value>=peak else underwater+1
        maximum=max(maximum,underwater)
    return dict(cagr=cagr(net),real=(value/inflation)**(12/len(net))-1,
                drawdown=depth,underwater=maximum,volatility=stdev(net)*math.sqrt(12),
                exposure=fmean(weights),turnover=turnover,multiple=value,
                tail=fmean(sorted(net)[:math.ceil(.05*len(net))]))


def fixed(pairs,bp,w,inflation):
    weights=[w]*len(pairs)
    r,t=simulate(pairs,weights,bp)
    return metrics(r,t,weights,inflation),r


def risk_match(pairs,bp,vol):
    lo,hi=0.,1.
    def test(w):
        r,_=simulate(pairs,[w]*len(pairs),bp)
        return stdev(r)*math.sqrt(12),cagr(r)
    if not test(lo)[0]<=vol<=test(hi)[0]:
        return None
    for _ in range(22):
        mid=(lo+hi)/2
        if test(mid)[0]<vol:
            lo=mid
        else:
            hi=mid
    v,g=test(hi)
    return dict(exposure=hi,volatility=v,cagr=g)


def bootstrap(a,b):
    require(len(a)==len(b) and len(a)%12==0,"Year blocks")
    # Fixed integer generator and paired overlapping blocks, no fitted parameters.
    def blocks(x):
        logs=list(map(math.log1p,x))
        return [sum(logs[i:i+12]) for i in range(len(x)-11)]
    x,y=blocks(a),blocks(b)
    seed=302026
    diff=[]
    n=len(a)//12
    for _ in range(2000):
        u=v=0.
        for _ in range(n):
            seed=48271*seed%2147483647
            i=seed%len(x)
            u+=x[i]
            v+=y[i]
        diff.append(math.exp(u/n)-math.exp(v/n))
    diff.sort()
    return [diff[49],diff[1949]]


def evaluate(data,schedule,cpi,start,end,bp,checks=False):
    require(1928<=start<=end<=2015,"Reserved evaluation")
    dates=list(months(start*100+1,end*100+12))
    pairs=[data[m] for m in dates]
    inflation=cpi[end*100+12]/cpi[(start-1)*100+12]
    rows={}
    for j,name in enumerate(RULES):
        weights=[schedule[m][j] for m in dates]
        net,t=simulate(pairs,weights,bp)
        row=metrics(net,t,weights,inflation)
        rows[name]=row
        if j<5:
            continue
        control,passive=fixed(pairs,bp,row["exposure"],inflation)
        row.update(matched=control,edge=row["cagr"]-control["cagr"])
        if checks:
            row["risk"]=risk_match(pairs,bp,row["volatility"])
            if name=="Trend":
                row["interval"]=bootstrap(net,passive)
                shifts=[cagr(simulate(pairs,weights[i:]+weights[:i],bp)[0]) for i in range(1,len(pairs))]
                row["shifts"]=len(shifts)
                row["asGood"]=sum(g>=row["cagr"]-1e-12 for g in shifts)
    return rows


def clean(x):
    if isinstance(x,dict):
        return {k:clean(v) for k,v in x.items()}
    if isinstance(x,list):
        return [clean(v) for v in x]
    return round(x,9) if type(x) is float else x


def rebuild(folder):
    require(digest((ROOT/"docs/ALLOCATION-PROTOCOL.md").read_bytes().replace(b"\r\n",b"\n"))==PROTOCOL,"Protocol")
    data={}
    receipts={}
    for k,url in URLS.items():
        raw=(folder/k).read_bytes()
        require(digest(raw)==HASHES[k],"Snapshot differs: "+k)
        values=parse(k,raw)
        receipts[k]=dict(url=url,sha256=HASHES[k],start=min(values),end=max(values),
                         count=len(values),missing=[m for m,v in values.items() if v is None])
        data[k]={m:v for m,v in values.items() if m<201601}
    eq=data["factors"]
    signals_now=signals(eq)
    runs={f"{s}-{e}-{bp}":evaluate(eq,signals_now,data["cpi"],s,e,bp,bp==10 and (s,e)==PERIODS[0])
          for s,e in PERIODS for bp in (0,10,25,50)}
    vintage={}
    for k in ("old","factors"):
        vintage[k]=evaluate(data[k],signals(data[k]),data["cpi"],1928,2014,10)["Trend"]
    eras={}
    for s,e in PERIODS[1:]:
        dates=list(months(s*100+1,e*100+12))
        eras[str(s)]={}
        for k,values in data.items():
            if k in GOV:
                observations=[values[m] for m in dates if m in values]
                eras[str(s)][k]=dict(n=len(observations),mean=fmean(observations) if observations else None)
    result=runs["1928-2015-10"]["Trend"]
    gates=dict(economic=result["edge"]>.005,interval=result["interval"][0]>0,
               drawdown=result["drawdown"]>=result["matched"]["drawdown"],
               eras=all(runs[f"{s}-{e}-10"]["Trend"]["edge"]>0 for s,e in PERIODS[1:]))
    return clean(dict(runs=runs,vintage=vintage,eras=eras,gates=gates,sources=receipts,protocol=PROTOCOL,
                      tradeEligible=False,state="ABSTAIN"))


def release():
    raw=FILE.read_bytes()
    require(digest(raw)==PIN,"Allocation receipt")
    data=json.loads(raw)
    require(data["protocol"]==PROTOCOL and data["tradeEligible"] is False,"Review policy")
    return dict(data,sha256=PIN)


if __name__=="__main__":
    if len(sys.argv)>1:
        require(canonical(rebuild(Path(sys.argv[1]))).encode()==FILE.read_bytes(),"Aggregate replay differs")
    print(canonical(release()["runs"]["1928-2015-10"]["Trend"]))
