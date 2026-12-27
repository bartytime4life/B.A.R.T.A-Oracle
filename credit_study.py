"""Public-domain UCC aggregate samples and a separate historical SEC experiment."""
import argparse
from collections import Counter
from datetime import date, datetime, timezone
import html
import json
from pathlib import Path
import re
from statistics import mean
import time
from urllib.request import Request, build_opener

from physical import RefuseRedirect, amount, canonical, digest, require

FILE = Path(__file__).parent / "evidence" / "credit.json"
PIN = "0def33191e3a9c69d5cccae2b4461cc8383ad81555652de08c7003f9f350f740"
PORTALS = {"ct":("ct","xfev-8smz"),"or":("oregon","snfi-f79b"),
           "co":("colorado","ap62-sav4"),"f":("colorado","wffy-3uut")}
CIKS = {"cat":18230, "cf":764764, "pc":75362, "pfc":731288,"de":315189}
ROOT = "https://www.sec.gov/Archives/edgar/data/"
DEERE = ROOT+"315189/000110465925122321/de-20251102xex21.htm"
COMPANIES = {"CAT":("cat","cf","Caterpillar","ProfitLoss"),
             "PCAR":("pc","pfc","PACCAR","NetIncomeLoss")}
FLOW = "PaymentsToAcquireFinanceReceivables"
YEARS = range(2011,2026)
NAMES = [
    ("CAT","Caterpillar Financial Services Corporation","Caterpillar Financial Services Corp"),
    ("PCAR","PACCAR Financial Corp","PACCAR Financial Corporation"),
    ("DE","Deere Credit, Inc."),
    ("DE","John Deere Construction & Forestry Company")]


def normalize(name):
    return " ".join(name.upper().replace(".","").replace(",","").split())


def identify(name):
    if not name or not name.isascii():
        return None
    return next((legal for _,legal,*aliases in NAMES if normalize(name) in
                 {normalize(s) for s in [legal,*aliases]}),None)


def verify_rights(key, meta):
    require(meta["id"]==PORTALS[key][1] and meta["licenseId"]=="PUBLIC_DOMAIN",
            "Stop and review state license")


def state_sample(key, rows, asof, filings=None):
    candidates = []
    if key=="co":
        seen = Counter(r["fileid"] for r in filings)
        ids = {r["fileid"]:r["filingdate"] for r in filings if seen[r["fileid"]]==1
               and r["filingtype"]=="ucc" and r["transactiontype"]=="Initial Filing"
               and r["documenttype"]=="UCC financing statement" and r["terminationflag"] is False
               and r["continuation"] is False and r["transactionid"]==r["masterdocumentid"]}
        for r in rows:
            if (r["fileid"] in ids and r["actiontypecode"]=="A" and r["recordstatus"]=="active"
                    and r["assignor"]=="0" and r.get("organizationname")):
                candidates.append((r["fileid"],ids[r["fileid"]],r["organizationname"]))
    elif key=="or":
        for r in rows:
            if (r["lien_type"]=="UCC" and r["file_type"]=="INITIAL" and r["party_type"]=="SP"
                    and r["entity_type"]=="ORG" and r["original_file_number"]==r["file_number"]):
                candidates.append((r["file_number"],r["filing_date"],r["entity"]))
    elif key=="ct":
        for r in rows:
            if (r.get("cd_flng_type")=="ORIG FIN STMT" and r.get("tx_lien_descript")=="OFS"
                    and r["id_lien_flng_nbr"]==r["id_ucc_flng_nbr"] and r.get("sec_party_nm_bus")):
                candidates.append((r["id_lien_flng_nbr"],r["dt_accept"],r["sec_party_nm_bus"]))
    dates, matches = {}, {}
    for identifier, stamp, name in candidates:
        day = datetime.fromisoformat(stamp).date()
        require(identifier and day<=asof and dates.setdefault(identifier,day)==day,"Check filing dates")
        legal = identify(name)
        if legal:
            matches.setdefault(legal,set()).add(identifier)
    require(dates, "No eligible original records")
    return dict(rows=len(rows),initial=len(dates),first=min(dates.values()).isoformat(),
                last=max(dates.values()).isoformat(),linked=len(set().union(*matches.values())),
                counts={n:len(matches.get(n,())) for _,n,*_ in NAMES})


def text(raw):
    return " ".join(html.unescape(re.sub("<[^>]+>"," ",raw.decode("utf8","replace")))
                    .replace("\u200b","").replace("\u2011","-").split())


def filing_index(k, read):
    cik = str(CIKS[k]).zfill(10)
    sub = json.loads(read(k+"sub","https://data.sec.gov/submissions/CIK"+cik+".json"))
    require(int(sub["cik"])==CIKS[k],"Wrong issuer")
    pages = [sub["filings"]["recent"]]
    if k!="de":
        for item in sub["filings"]["files"]:
            if item["filingTo"]>="2012" and item["filingFrom"]<"2022":
                name = item["name"]
                require(re.fullmatch("CIK"+cik+r"-submissions-\d+[.]json",name),"Bad SEC index")
                pages.append(json.loads(read(name,"https://data.sec.gov/submissions/"+name)))
    index = {}
    for f in pages:
        for i, form in enumerate(f["form"]):
            if form!="10-K" or f["reportDate"][i][:4] not in {str(y) for y in YEARS}:
                continue
            period = f["reportDate"][i]
            acc, filename = f["accessionNumber"][i],f["primaryDocument"][i]
            accepted = f["acceptanceDateTime"][i]
            require(period not in index and re.fullmatch(r"\d{10}-\d\d-\d{6}",acc) and
                    re.fullmatch(r"[\w.-]+[.]html?",filename) and accepted.endswith("Z")
                    and datetime.fromisoformat(accepted).date()>date.fromisoformat(period),"Review accession")
            index[period] = dict(accepted=accepted,accession=acc,
                url=ROOT+str(CIKS[k])+"/"+acc.replace("-","")+"/"+filename)
    return sub["tickers"],index


def verified_owner(raw, parent):
    return bool(re.search(r"wholly[ -]owned (?:finance )?subsidiary of "+parent+r" Inc\b",text(raw),re.I))


def series(symbol, read):
    p,c,parent,earnings = COMPANIES[symbol]
    tickers, pi = filing_index(p,read)
    require(symbol in tickers,"Review listing")
    _,ci = filing_index(c,read)
    def facts(k):
        url = "https://data.sec.gov/api/xbrl/companyfacts/CIK"+str(CIKS[k]).zfill(10)+".json"
        doc = json.loads(read(k+"facts",url))
        require(int(doc["cik"])==CIKS[k],"Check facts")
        return doc["facts"]["us-gaap"]
    pf,cf = facts(p),facts(c)
    rows=[]
    for year in YEARS:
        stamp = str(year)+"-12-31"
        a,b = pi[stamp],ci[stamp]
        require(verified_owner(read(c+str(year),b["url"]),parent),"Check ownership "+c+str(year))
        prior = None if year==YEARS.start else dict(
            revenue=amount(pf,"Revenues",year-1,a["accession"]),
            earnings=amount(pf,earnings,year-1,a["accession"]),
            financing=amount(cf,FLOW,year-1,b["accession"]))
        rows.append(dict(prior=prior,year=year,parent=a,subsidiary=b,known=max(a["accepted"],b["accepted"]),
            revenue=amount(pf,"Revenues",year,a["accession"]),
            earnings=amount(pf,earnings,year,a["accession"]),
            financing=amount(cf,FLOW,year,b["accession"])))
    return rows


def evaluate(rows, metric, *, comparable=True):
    """At filing of year t, predict change in the first full following calendar year t+2."""
    require(metric in ("revenue","earnings"),"Unknown outcome")
    for i,r in enumerate(rows):
        require(r["financing"]>0 and r["revenue"]>0 and (i==0 or r["year"]==rows[i-1]["year"]+1)
                and r["known"]==max(r["parent"]["accepted"],r["subsidiary"]["accepted"])
                and datetime.fromisoformat(r["known"]).year==r["year"]+1,"Check annual inputs")
    def baseline(i):
        return rows[i]["prior"] if comparable else rows[i-1]
    def change(i):
        return 100*(rows[i][metric]-baseline(i)[metric])/baseline(i)["revenue"]
    def signal(i):
        return 100*(rows[i]["financing"]/baseline(i)["financing"]-1)
    tests=[]
    for i in range(1,len(rows)-2):
        now=rows[i]["known"]
        train=[j for j in range(1,i-1) if rows[j+2]["parent"]["accepted"]<=now]
        if len(train)<4:
            continue
        xs,ys=[signal(j) for j in train],[change(j+2) for j in train]
        mx,my=mean(xs),mean(ys)
        variance=sum((x-mx)**2 for x in xs)
        require(variance>0,"Uninformative financing series")
        slope=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/variance
        tests.append(dict(origin=now,target=rows[i+2]["year"],training=len(train),
                          knownThrough=rows[train[-1]+2]["year"],signal=signal(i),
                          actual=change(i+2),flat=0,persistence=change(i),average=my,
                          financing=my+slope*(signal(i)-mx)))
    require(len(tests)>=4,"Too few evaluations")
    errors={k:[abs(t[k]-t["actual"]) for t in tests] for k in ("average","flat","persistence","financing")}
    diffs=[a-b for a,b in zip(errors["average"],errors["financing"])]
    sensitivity=[mean(diffs[:i]+diffs[i+1:]) for i in range(len(diffs))]
    return dict(mae={k:mean(v) for k,v in errors.items()},wins=sum(d>0 for d in diffs),
                gain=mean(diffs),omitRange=[min(sensitivity),max(sensitivity)],tests=tests)


def compile_study(folder,day,contact=None):
    sources={}
    def read(k,url):
        path=folder/k
        if contact:
            agent="Oracle research"
            if url.startswith(("https://www.sec.gov/","https://data.sec.gov/")):
                agent+=" "+contact
            time.sleep(.6)
            req=Request(url,headers={"User-Agent":agent})
            with build_opener(RefuseRedirect()).open(req,timeout=90) as response:
                require(response.status==200,"Incomplete source")
                raw=response.read(50000001)
            require(0<len(raw)<=50000000,"Check source size")
            with path.open("xb") as f:
                f.write(raw)
        raw=path.read_bytes()
        sources[k]=dict(url=url,sha256=digest(raw))
        return raw
    for key,(domain,identifier) in PORTALS.items():
        verify_rights(key,json.loads(read(key+"meta",f"https://data.{domain}.gov/api/views/{identifier}")))
    def state(k):
        domain,identifier=PORTALS[k]
        rows=json.loads(read(k+"50",f"https://data.{domain}.gov/resource/{identifier}.json?$limit=50000"))
        require(isinstance(rows,list) and (len(rows)==50000 or (k=="or" and 0<len(rows)<50000)),
                "Check sample size")
        return rows
    co=state("f")
    states={k:state_sample(k,state(k),day,co) for k in ("co","ct","or")}
    issuers={}
    for symbol in COMPANIES:
        history=series(symbol,read)
        issuers[symbol]=dict(history=history,
            crossVintageSensitivity={m:evaluate(history,m,comparable=False)["gain"] for m in ("revenue","earnings")},**{m:evaluate(history,m) for m in ("revenue","earnings")})
    listing,index=filing_index("de",read)
    evidence=index["2025-11-02"]
    exhibit=text(read("de21",DEERE))
    require("DE" in listing and evidence["accession"]=="0001104659-25-122321" and
            "Subsidiary companies of Deere & Company" in exhibit and
            all(n in exhibit for sym,n,*_ in NAMES if sym=="DE"),"Review Deere group")
    links=[]
    for sym,name,*_ in NAMES:
        source = evidence if sym=="DE" else issuers[sym]["history"][-1]["subsidiary"]
        links.append(dict(symbol=sym,name=name,url=DEERE if sym=="DE" else source["url"],
                          accepted=source["accepted"],accession=source["accession"],
                          parentCIK=CIKS["de" if sym=="DE" else COMPANIES[sym][0]]))
    return dict(asOf=day.isoformat(),states=states,links=links,issuers=issuers,
                sources=sources,tradeEligible=False,verdict="ABSTAIN",rule="finance-flow-1")


def release():
    raw=FILE.read_bytes()
    require(digest(raw)==PIN,"Review credit study release")
    return dict(json.loads(raw),sha256=PIN)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--contact",help="SEC contact for an explicit fresh pull into a private folder")
    args=parser.parse_args()
    prior=release()
    del prior["sha256"]
    if args.contact:
        require(args.contact.isascii() and re.fullmatch(r"[^\s@]+@[^\s@]+",args.contact),"Check email")
        args.folder.mkdir(parents=True,exist_ok=False)
    day=datetime.now(timezone.utc).date() if args.contact else date.fromisoformat(prior["asOf"])
    data=compile_study(args.folder,day,args.contact)
    if args.contact:
        (args.folder/"candidate.json").write_text(canonical(data),encoding="ascii")
    print(canonical(dict(changed=[k for k,v in data["sources"].items() if prior["sources"].get(k)!=v],
                         tradeEligible=False)))
    require(data==prior,"Candidate requires review")
