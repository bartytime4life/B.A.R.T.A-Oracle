"""Direct same-quarter recovery study. Development archive only."""
from collections import Counter,defaultdict
from contextlib import closing
from datetime import date
from pathlib import Path
import argparse,base64,json,math,random,sqlite3,zlib
import accounting as ac
from physical import canonical,require,digest

DESIGN="ff0ba7b66c7e4f7db5e870e07a2edb353caca8a8c3b995f094eb920aa89e90f3"
FILE=ac.rc.ROOT/"evidence/trajectory.json"
PIN="0a9dd40b93d3d9bc8c58e09ae858b8281d4edb435dfdbbbbe5b48d98947b2915"


def open_base(path):
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
    db.row_factory=sqlite3.Row
    return db


def pairs(db):
    return [dict(r) for r in db.execute("""
    WITH c AS (
    SELECT s.cik,s.period,s.accession,s.accepted,x.fy,x.fp,q.cfo,q.cfo_ytd,
    count(*) over(partition by s.cik,s.period) copies
    FROM submission s JOIN xray_report x USING(accession) JOIN xray_quarter q USING(accession)
    WHERE s.form='10-Q' AND s.period>='2011' AND s.accepted<'2016'
    AND s.cik NOT IN (SELECT cik FROM principal UNION SELECT cik FROM coverage_signal UNION SELECT cik FROM xray_signal)
    ), eligible as (
    SELECT a.cik,a.accession a,b.accession b,b.fp,a.cfo_ytd prior,b.cfo_ytd ytd,b.cfo direct,
      count(*) over(partition by b.accession) n FROM c a JOIN c b ON a.cik=b.cik
    WHERE a.copies=1 AND b.copies=1 AND (a.fp,b.fp) IN (('Q1','Q2'),('Q2','Q3'))
    AND a.fy=b.fy AND a.accepted<b.accepted AND julianday(b.period)-julianday(a.period) BETWEEN 77 AND 105)
    SELECT * FROM eligible WHERE n=1 AND prior IS NOT NULL AND ytd IS NOT NULL AND direct IS NOT NULL ORDER BY a,b""")]


def direct_controls(db,folder):
    cases=pairs(db)
    docs={}
    for acc in sorted({s[k] for s in cases for k in ("a","b")}):
        d=ac.rc.load_doc(db,folder,acc)
        receipt=folder/acc
        if receipt.exists():
            url=receipt.read_text()
            require(url in [d["url"],d["url"].replace(acc+".txt",acc.replace("-","")+"/"+acc+".txt")],"source URL")
            d["url"]=url
        docs[acc]=d
    for r in cases:
        a,b=docs[r["a"]],docs[r["b"]]
        r["datasetDelta"]=r["ytd"]-r["prior"]-r["direct"]
        try:
            r.update(compare(a,b,r))
        except ValueError as e:
            r["status"]=str(e)
    annotate(cases)
    return cases,docs


def annotate(cases):
    for r in cases:
        if r["b"]=="0000092380-11-000070":
            require((r["prior"],r["direct"],r["ytd"])==(965000000,237,1202),"scale review")
            r["finding"]="Southwest Airlines · Q1 table 13 and Q2 table 14 use millions. 1,202 less 965 equals 237 million. The later tags omit that scale. Raw amounts quarantined."
        if r["b"]=="0001144204-15-063856":
            require(r["value"]==-11797000 and r["direct"]==11800000,"sign review")
            r["finding"]="Northwest Biotherapeutics · Q3 narrative reports approximately 11.8 million used. YTD subtraction agrees in direction. The direct tag is positive. Unresolved."


def compare(a,b,r):
    for doc in a,b:
        require(not doc.get("error"),doc.get("error"))
    require(a["accepted"]<b["accepted"]<"2016" and a["cik"]==b["cik"]==r["cik"],"identity or timing")
    require((a["fp"],b["fp"]) in [("Q1","Q2"),("Q2","Q3")] and b["fp"]==r["fp"],"period labels")
    require(a["fy"] and a["fy"]==b["fy"] and a["yearEnd"] and a["yearEnd"]==b["yearEnd"],"fiscal calendar")
    e=date.fromisoformat(a["end"])
    n=1 if r["fp"]=="Q2" else 2
    require(77<=(date.fromisoformat(b["end"])-e).days<=105,"quarter length")
    starts=[{v[0] for v in doc["facts"].get("cfo",[]) if 77*n<=(e-date.fromisoformat(v[0])).days+1<=105*n} for doc in (a,b)]
    require(starts[0]==starts[1] and len(starts[0])==1,"fiscal start")
    start=next(iter(starts[0]))
    t=ac.rc.derive(a,b,"cfo",start)
    require(t and "direct" in t,"no standalone context")
    direct=ac.rc.pick(b,"cfo",t["start"])
    require(direct[4]==ac.rc.pick(b,"cfo",start)[4],"standalone namespace")
    require(all(r[k]==t[k] for k in ("prior","ytd","direct")),"dataset disagreement")
    return dict(status="exact" if t["delta"]==0 else "within" if t["agrees"] else "outside",
                fiscalStart=start,end=b["end"],directRef=direct[3],**t)


def report(row):
    r=dict(row)
    fields=json.loads(r.pop("facts"))
    q="4" if r["form"]=="10-K" else "1"
    def value(key):
        vals={int(v) for v,t in fields.get(key,[]) if v.lstrip("-").isdigit() and len(v)<17}
        return next(iter(vals)) if len(vals)==1 and len({v for v,t in fields[key]})==1 else None
    for key in ("assets","cash","due","currentAssets","currentLiabilities","receivables","inventory","payables","noncurrent","equity"):
        r[key]=value(key+":0")
    for key in ("cfo","operating","income","revenue","sales","gross","capex","interest"):
        r[key]=value(key+":"+q)
    r["working"]=None if None in (r["currentAssets"],r["currentLiabilities"]) else r["currentAssets"]-r["currentLiabilities"]
    return r


def ratio(a,b):
    return None if a is None or b is None or b<=0 else round(a/b,10)


def features(window,previous):
    def level(r,k):
        return ratio(r[k],r["assets"]) if r else None
    x,y,z=window
    v=[level(z,k) for k in ("working","cash","cfo")]
    for order in [1,2]:
        for k in ("working","cash"):
            a,b,c=(level(t,k) for t in window)
            v.append(None if b is None or c is None or (order==2 and a is None)
                     else round(c-b if order==1 else c-2*b+a,10))
    p=level(previous,"cfo")
    return v+[None if p is None or v[2] is None else round(v[2]-p,10),level(z,"operating")]


def window_match(history,base,fp,fy,offset,before):
    if not base:
        return None
    def gap(r):
        return (date.fromisoformat(r["period"])-date.fromisoformat(base["period"])).days*(-1 if before else 1)
    a=[r for r in history if r["fp"]==fp and offset[0]<=gap(r)<=offset[1] and
       (r["accepted"]<base["accepted"] if before else r["accepted"]>base["accepted"])]
    return a[0] if len(a)==1 and a[0]["fy"]==str(fy) else None


def select(db):
    groups=defaultdict(list)
    for row in db.execute("""select s.cik,s.registrant name,s.sic,s.accession acc,s.period,s.form,s.accepted,x.fp,x.fy,x.facts
        from submission s join xray_report x using(accession)
        where ((s.form='10-Q' and x.fp in ('Q1','Q3')) or (s.form='10-K' and x.fp='FY'))
        and s.accepted<'2016' and s.cik not in
        (select cik from principal union select cik from coverage_signal union select cik from xray_signal)
        order by s.cik,s.accepted,s.accession"""):
        groups[row["cik"]].append(report(row))
    signals=[]
    for cik,h in groups.items():
        train=int(digest(str(cik).encode())[0],16)<8
        lo,hi=("2012","2014") if train else ("2014","2015")
        for r in h:
            if not (lo<=r["accepted"]<hi and r["fp"]=="Q1" and (r["assets"] or 0)>0 and (r["cfo"] or 0)<0
                    and sum(t["period"]==r["period"] and t["accepted"]==r["accepted"] for t in h)==1):
                continue
            yr=int(r["fy"]) if r["fy"].isdigit() else -1
            fy=window_match(h,r,"FY",yr-1,(77,105),True)
            q3=window_match(h,fy,"Q3",yr-1,(77,105),True)
            prev=window_match(h,r,"Q1",yr-1,(350,380),True)
            follow=window_match(h,r,"Q1",yr+1,(350,380),False)
            if follow and train and follow["accepted"]>="2014":
                follow=None
            values=features([q3,fy,r],prev)
            cov=None if r["cash"] is None or r["cash"]<0 or (r["due"] or 0)<=0 else int(r["cash"]>=r["due"])
            signals.append(dict(cik=cik,name=r["name"],sector=str(r["sic"])[:2],large=r["assets"]>=100000000,
                covered=cov,train=train,acc=r["acc"],accepted=r["accepted"],window=[q3,fy,r],previous=prev,
                follow=follow,values=values,y=int(follow["cfo"]>0) if follow and follow["cfo"] is not None else None))
            break
    return signals


def solve(matrix,rhs):
    a=[line+[b] for line,b in zip(matrix,rhs)]
    for i in range(len(a)):
        pivot=max(range(i,len(a)),key=lambda j:abs(a[j][i]))
        a[i],a[pivot]=a[pivot],a[i]
        require(abs(a[i][i])>1e-12,"singular")
        a[i]=[x/a[i][i] for x in a[i]]
        for j in range(len(a)):
            if i!=j:
                a[j]=[x-a[j][i]*y for x,y in zip(a[j],a[i])]
    return [r[-1] for r in a]


def predict(m,x):
    z=[1]+[max(-5,min(5,(v-u)/s)) for v,u,s in zip(x,m["mean"],m["sd"])]
    return 1/(1+math.exp(-sum(w*t for w,t in zip(m["w"],z))))


def fit(rows,width):
    require({r["y"] for r in rows}=={0,1} and all(r["train"] for r in rows),"training partition")
    n=len(rows)
    means=[sum(r["values"][i] for r in rows)/n for i in range(width)]
    scales=[math.sqrt(sum((r["values"][i]-u)**2 for r in rows)/n) or 1 for i,u in enumerate(means)]
    x=[[1]+[max(-5,min(5,(v-u)/s)) for v,u,s in zip(r["values"],means,scales)] for r in rows]
    w=[0.]*(width+1)
    for _ in range(50):
        g=[0]+w[1:]
        h=[[int(i==j and i>0) for j in range(width+1)] for i in range(width+1)]
        for z,r in zip(x,rows):
            p=1/(1+math.exp(-sum(a*b for a,b in zip(w,z))))
            for i,u in enumerate(z):
                g[i]+=u*(p-r["y"])
                for j,v in enumerate(z):
                    h[i][j]+=p*(1-p)*u*v
        delta=solve(h,g)
        w=[u-v for u,v in zip(w,delta)]
        if max(map(abs,delta))<1e-9:
            return dict(mean=means,sd=scales,w=w)
    raise ValueError("fit failed")


def score(rows,key):
    pairs=[(min(1-1e-9,max(1e-9,r["p"][key])),r["y"]) for r in rows]
    n=len(pairs)
    if not n:
        return None
    tp,fp,fn,tn=[sum((p>=.5)==a and y==b for p,y in pairs) for a,b in [(1,1),(1,0),(0,1),(0,0)]]
    den=math.sqrt((tp+fp)*(tn+fn)*(tp+fn)*(tn+fp))
    wins=sum((p>q)+.5*(p==q) for p,y in pairs if y for q,t in pairs if not t)
    pcount=tp+fn
    ap=0
    for t in sorted(set(p for p,y in pairs if y)):
        ap+=sum(y for p,y in pairs if p==t)*sum(y for p,y in pairs if p>=t)/sum(p>=t for p,y in pairs)
    return dict(n=n,matrix=[tp,fp,fn,tn],precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),specificity=ratio(tn,tn+fp),
                mcc=ratio(tp*tn-fp*fn,den),auc=ratio(wins,pcount*(n-pcount)),averagePrecision=ratio(ap,pcount),
                balanced=(tp/pcount+tn/(tn+fp))/2 if 0<pcount<n else None,
                brier=sum((p-y)**2 for p,y in pairs)/n,logLoss=-sum(math.log(p if y else 1-p) for p,y in pairs)/n,
                average=sum(p for p,y in pairs)/n,actual=pcount/n)


def contrast(test):
    grouped=defaultdict(list)
    for s in test:
        grouped[s["sector"]].append((s["p"]["velocity"]-s["y"])**2-(s["p"]["levels"]-s["y"])**2)
    means=[(sum(v),len(v)) for v in grouped.values()]
    def avg(v):
        return sum(x for x,n in v)/sum(n for x,n in v)
    rng=random.Random(41012)
    values=sorted(avg(rng.choices(means,k=len(means))) for i in range(5000))
    loo=[avg(means[:i]+means[i+1:]) for i in range(len(means))]
    return dict(delta=avg(means),clusters=len(means),interval=[values[124],values[4874]],influence=[min(loo),max(loo)])


def experiment(rows):
    complete=[s for s in rows if None not in s["values"] and s["y"] is not None]
    train=[s for s in complete if s["train"]]
    test=[s for s in complete if not s["train"]]
    require(len(set(s["cik"] for s in rows))==len(rows),"repeated issuer")
    require(max(r["follow"]["accepted"] for r in train)<min(r["accepted"] for r in test),"overlap")
    models={k:fit(train,n) for k,n in [("levels",3),("velocity",5),("acceleration",7),("combined",9)]}
    def rate(group):
        return sum(s["y"] for s in group)/len(group)
    for r in test:
        p={k:predict(m,r["values"]) for k,m in models.items()}
        p["base"]=rate(train)
        for k in ("sector","large"):
            p[k]=rate([s for s in train if s[k]==r[k]] or train)
        r["p"]=p
    sub=[s for s in test if s["covered"] is not None]
    subset=[s for s in train if s["covered"] is not None]
    for r in sub:
        r["p"]["coverage"]=rate([s for s in subset if s["covered"]==r["covered"]] or subset)
    groups={}
    for t in (True,False):
        pop=[s for s in rows if s["train"]==t]
        groups["train" if t else "test"]=dict(total=len(pop),features=sum(None not in s["values"] for s in pop),
            seen=sum(s["y"] is not None for s in pop),complete=sum(None not in s["values"] and s["y"] is not None for s in pop),
            bounds=ac.rc.xray.lab.recovery.rate([dict(positive=None if s["y"] is None else bool(s["y"])) for s in pop if None not in s["values"]]))
    keys=["base","sector","large",*models]
    return dict(groups=groups,models=models,metrics={k:score(test,k) for k in keys},primary=contrast(test),
                coverage={k:score(sub,k) for k in keys+["coverage"]},coverageTrain=len(subset))


def review():
    d=ac.release()
    items=[]
    for row in d["disagreements"]:
        if row["state"]=="SCOPE_TIE":
            continue
        x=dict(row)
        if row["follow"]=="0000067517-13-000023" and row["key"]=="tax":
            require(row["delta"]==-710000-(-1300000),"Tulsa tax reconciliation")
            x.update(state="SCOPE_TIE",note="Table 5 · Tulsa Dynaspan tax benefit. Q2 minus first half equals −710,000 − (−1,300,000) USD.")
        elif row["state"]=="SIGN_REVIEW":
            x["note"]="Sign reversal. Do not substitute the later implied Q1."
        else:
            x["note"]="Source mismatch remains open."
        items.append(x)
    return items


def summary(signals,stats,controls,docs):
    examples=[]
    for r in signals:
        if "p" not in r:
            continue
        examples.append({k:v for k,v in r.items() if k not in ("previous","follow","window")}|
                        dict(points=[{k:a[k] for k in ("acc","period","accepted","assets","cash","working","cfo","form")} for a in
                                     [r["previous"],*r["window"],r["follow"]]]))
    return dict(base=ac.PIN,protocol=DESIGN,stats=stats,examples=examples,controls=controls,issues=review(),
                panelHash=digest(canonical(signals).encode()),documents=digest(canonical(docs).encode()),
                state="ABSTAIN",tradeEligible=False)


def release():
    content=FILE.read_bytes()
    require(digest(content)==PIN and digest((ac.rc.ROOT/"docs/TRAJECTORY-DESIGN.md").read_bytes())==DESIGN,"receipts")
    d=json.loads(zlib.decompress(base64.b64decode(json.loads(content)["payload"])))
    require(d["base"]==ac.PIN and d["protocol"]==DESIGN and not d["tradeEligible"],"lineage")
    return d


def verify(db):
    require(db.execute("pragma user_version").fetchone()[0]==10 and
            db.execute("pragma integrity_check").fetchone()[0]=="ok" and not db.execute("pragma foreign_key_check").fetchall(),"v10 integrity")
    d=release()
    panel=[json.loads(row[0]) for row in db.execute("select detail from trajectory_sample order by cik")]
    docs={a:json.loads(v) for a,v in db.execute("select * from trajectory_instance")}
    controls=[json.loads(v) for v, in db.execute("select detail from trajectory_control order by prior,follow")]
    require(dict(db.execute("select * from trajectory_audit"))=={r["acc"]+"/"+r["key"]:canonical(r) for r in d["issues"]},"audit drift")
    require(json.loads(db.execute("select detail from trajectory_study").fetchone()[0])==d["stats"],"metrics")
    require(digest(canonical(panel).encode())==d["panelHash"] and digest(canonical(docs).encode())==d["documents"],"data drift")
    require(controls==d["controls"] and experiment(panel)==d["stats"],"study mismatch")
    require(dict(db.execute("select * from policy_receipt"))["trajectory"]==PIN,"missing protocol")
    for r in panel:
        require(all(t is None or t["accepted"]<=r["accepted"] for t in [r["previous"],*r["window"]]),"future fact")
        require(r["values"]==features(r["window"],r["previous"]),"features")
    require(not db.execute("""select 1 from trajectory_control where json_extract(detail,'$.delta') !=
        json_extract(detail,'$.ytd')-json_extract(detail,'$.prior')-json_extract(detail,'$.direct')""").fetchone(),"SQL mismatch")
    print("v10 verified",len(panel),len(controls))


def create(base,target,signals,stats,cases,docs):
    require(summary(signals,stats,cases,docs)==release(),"reconstruction drift")
    with closing(sqlite3.connect(base.resolve().as_uri()+"?mode=ro",uri=True)) as src:
        ac.verify(src)
        target.touch(exist_ok=False)
        try:
            with closing(sqlite3.connect(target)) as db:
                src.backup(db)
                db.executescript("""
                PRAGMA foreign_keys=ON;
                BEGIN;
                CREATE TABLE trajectory_sample(cik INTEGER PRIMARY KEY,detail TEXT) STRICT;
                CREATE TABLE trajectory_instance(accession TEXT PRIMARY KEY REFERENCES submission,detail TEXT) STRICT;
                CREATE TABLE trajectory_control(prior TEXT REFERENCES trajectory_instance,follow TEXT REFERENCES trajectory_instance,
                    detail TEXT, PRIMARY KEY(prior,follow)) STRICT;
                CREATE TABLE trajectory_study(detail TEXT) STRICT;
                CREATE TABLE trajectory_audit(id TEXT PRIMARY KEY,detail TEXT) STRICT;
                CREATE VIEW trajectory_forecast AS
                    SELECT cik,json_extract(detail,'$.accepted') accepted,json_extract(detail,'$.acc') accession,
                    json_extract(detail,'$.p') predictions,json_extract(detail,'$.y') actual,
                    json_extract(detail,'$.follow.accepted') observed FROM trajectory_sample;
                CREATE VIEW trajectory_features AS
                    SELECT cik,json_extract(detail,'$.train') train,json_extract(detail,'$.sector') industry,
                    json_extract(detail,'$.values') inputs FROM trajectory_sample;
                CREATE VIEW trajectory_wealth AS SELECT cik,'ABSTAIN' state,'No verified total return chain' reason
                    FROM trajectory_sample;
                PRAGMA user_version=10;
                """)
                with db:
                    db.executemany("insert into trajectory_sample values(?,?)",[(r["cik"],canonical(r)) for r in signals])
                    db.executemany("insert into trajectory_instance values(?,?)",[(a,canonical(t)) for a,t in docs.items()])
                    db.executemany("insert into trajectory_control values(?,?,?)",[(r["a"],r["b"],canonical(r)) for r in cases])
                    db.executemany("insert into trajectory_audit values(?,?)",[(r["acc"]+"/"+r["key"],canonical(r)) for r in review()])
                    db.execute("insert into trajectory_study values(?)",(canonical(stats),))
                    db.executemany("insert into policy_receipt values(?,?)",[("trajectory",PIN),("trajectory_design",DESIGN)])
                verify(db)
        except BaseException:
            target.unlink()
            raise


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("database",type=Path)
    ap.add_argument("--filings",type=Path)
    ap.add_argument("--create",type=Path)
    args=ap.parse_args()
    with closing(open_base(args.database)) as conn:
        if args.create:
            require(args.filings,"filing directory required")
            signals=select(conn)
            stats=experiment(signals)
            create(args.database,args.create,signals,stats,*direct_controls(conn,args.filings))
        else:
            verify(conn)
