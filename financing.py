"""Review-only Colorado UCC sample and SEC finance balances. No debtor lookup."""
from collections import Counter
from datetime import date, datetime, timezone
import argparse
import html
import json
from pathlib import Path
import re
from urllib.request import Request, build_opener

from filings import RefuseRedirect
from physical import require, canonical, digest

FILE = Path(__file__).parent / "evidence" / "financing.json"
PIN = "813de2262e0349662785943a3416a38bf490431f316fbe83d4b7b4aa2071bca3"
IDS = {"f":"wffy-3uut", "c":"4am6-w6u4"}
BASE = "https://data.colorado.gov/"
SOURCES = {"sec":"https://www.sec.gov/Archives/edgar/data/764764/000076476426000007/R10.htm",
           "sub":"https://data.sec.gov/submissions/CIK0000764764.json"}
for key, dataset in IDS.items():
    SOURCES[key+"meta"] = BASE+"api/views/"+dataset
    SOURCES[key+"50"] = BASE+"resource/"+dataset+".json?$limit=50000"
WORDS = ("truck", "trailer", "tractor", "forklift", "excavator", "loader")
PATTERN = re.compile(r"\b("+"|".join(WORDS)+r")s?\b", re.I)


def rights(meta, key):
    require(meta["id"] == IDS[key] and meta["licenseId"] == "PUBLIC_DOMAIN"
            and meta["attribution"] == "CDOS", "Review Colorado source rights")


def summarize(filings, collateral, asof):
    # A transaction key is meaningful only within its filing series.
    for row in filings + collateral:
        require(re.fullmatch(r"[0-9]+", row["fileid"]), "Invalid link")
    counts = Counter(r["fileid"] for r in filings)
    initial = {}
    for r in filings:
        if (r["filingtype"] == "ucc" and r["transactiontype"] == "Initial Filing"
                and r["documenttype"] == "UCC financing statement"
                and r["transactionid"] == r["masterdocumentid"]
                and r["terminationflag"] is False and r["continuation"] is False
                and counts[r["fileid"]] == 1):
            day = datetime.fromisoformat(r["filingdate"]).date()
            require(day <= asof, "Future filing")
            initial[r["fileid"]] = day
    ids = Counter(r["collateralid"] for r in collateral)
    linked, flags = set(), {}
    for r in collateral:
        key = r["fileid"]
        if (key not in initial or ids[r["collateralid"]] != 1 or
                r["actiontypecode"] != "A" or r["recordstatuscode"] != "A"):
            continue
        linked.add(key)
        text = " ".join(r.get(k, "") for k in ("collateraldescription", "additionalcollateraldescription"))
        words = {m.lower() for m in PATTERN.findall(text)}
        if words:
            flags.setdefault(key,set()).update(words)
    require(linked, "No unambiguous filing links")
    return dict(filings=len(filings), collateral=len(collateral), initial=len(initial),
                linked=len(linked), mentioned=len(flags), first=min(initial[i] for i in linked).isoformat(),
                last=max(initial[i] for i in linked).isoformat(),
                counts={w:sum(w in s for s in flags.values()) for w in WORDS})


def balances(sub, raw):
    filings = sub["filings"]["recent"]
    acc = "0000764764-26-000007"
    i = filings["accessionNumber"].index(acc)
    accepted = filings["acceptanceDateTime"][i]
    require(int(sub["cik"]) == 764764 and filings["form"][i] == "10-K" and
            filings["reportDate"][i] == "2025-12-31" and accepted == "2026-02-13T15:29:38.000Z",
            "Check Cat Financial accession")
    text = " ".join(html.unescape(re.sub("<[^>]+>", " ", raw.decode())).split())
    matches = re.findall(r"\(Millions of dollars\) 2025 2024 Retail loans \(1\) \$ ([\d,]+) \$ ([\d,]+) Retail finance leases ([\d,]+) ([\d,]+) Caterpillar purchased receivables", text)
    require(len(matches) == 1, "Check SEC finance table")
    a,b,c,d = [int(x.replace(",", "")) for x in matches[0]]
    return dict(accession=acc, accepted=accepted, usdMillions={"2024":[b,d],"2025":[a,c]})


def compile_panel(folder, asof, contact=None):
    sources = {}
    def read(k):
        path, url = folder/k, SOURCES[k]
        if contact:
            agent = "Oracle research" + (" "+contact if k in ("sub","sec") else "")
            with build_opener(RefuseRedirect()).open(Request(url,headers={"User-Agent":agent}),timeout=90) as f:
                raw = f.read(50000001)
            require(0 < len(raw) <= 50000000, "Check source size")
            with path.open("xb") as f:
                f.write(raw)
        raw = path.read_bytes()
        sources[k] = dict(url=url, sha256=digest(raw))
        return raw if k == "sec" else json.loads(raw)
    for k in IDS:
        rights(read(k+"meta"), k)
    a,b = read("f50"), read("c50")
    require(len(a) == len(b) == 50000, "Incomplete source samples")
    return dict(asOf=asof.isoformat(), tradeEligible=False, sources=sources,
                colorado=summarize(a,b,asof), cat=balances(read("sub"),read("sec")))


def release():
    raw = FILE.read_bytes()
    require(digest(raw) == PIN, "Financing release changed")
    return dict(json.loads(raw), sha256=PIN)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--contact", help="SEC email for explicit download to a fresh private directory")
    args = parser.parse_args()
    if args.contact:
        require(re.fullmatch(r"[^\s@]+@[^\s@]+",args.contact) and args.contact.isascii(), "Invalid SEC email")
        args.folder.mkdir(parents=True,exist_ok=False)
    old = release()
    del old["sha256"]
    day = datetime.now(timezone.utc).date() if args.contact else date.fromisoformat(old["asOf"])
    panel = compile_panel(args.folder, day, args.contact)
    if args.contact:
        (args.folder/"candidate.json").write_text(canonical(panel),encoding="ascii")
    print(canonical(panel))
    require(old == panel, "Changed sample remains on hold")
