"""Retrospective bankruptcy evidence. Never a label, feature, score or cash flow outcome."""
from datetime import date
import json
import re
import ghost
import statement16
from physical import digest,require

FILE=ghost.ROOT/"evidence/bankruptcy.json"
PIN="1dfd698940a410e6f7be053ed25ea95b35f6a553ce0d3a5fed55d36966307bb0"
SEALED="2016"
AMBIENT=1047919
AFTER="Petition after signal"
BEFORE="Already in bankruptcy at signal"


def timing(petition,signal):
    """A same-day petition cannot be ordered from dates alone."""
    petition,signal=date.fromisoformat(petition),date.fromisoformat(signal)
    require(petition!=signal,"same-day order unknown")
    return AFTER if petition>signal else BEFORE


def unknowns():
    """Issuers still without an outcome after the ghost and statement reviews."""
    facts=statement16.release()["facts"]
    return {q["cik"]:q for q in ghost.release()["cases"] if not q["outcome"] and q["signal"] not in facts}


def check(case,pool):
    require(case["cik"] in pool,"outside the unknown cases")
    require(re.fullmatch(r"\d{10}-\d{2}-\d{6}",case["acc"]),"accession")
    require(case["url"].startswith(ghost.SEC+str(case["cik"])+"/"+case["acc"].replace("-","")+"/"),"source link")
    require(case["petition"]<=case["filed"]<SEALED,"date order or sealed period")
    require(case["chapter"] in (7,11) and case["registrant"] is True,"scope")


def amend(rows,corrections):
    """Apply dated corrections on display. The earlier pinned record keeps its original value."""
    for fix in corrections:
        found=[r for r in rows if (r["cik"],r["register"])==(fix["cik"],fix["register"])]
        require(len(found)==1 and found[0]["petition"]==fix["recorded"]!=fix["corrected"],"correction does not match the record")
        found[0].update(petition=fix["corrected"],recorded=fix["recorded"])


def linked(pool,corrections):
    """Point to bankruptcies recorded by earlier phases without copying them into the new file."""
    rows=[]
    for q in pool.values():
        e=q["event"]
        if e and "Chapter 11" in e["kind"]:
            rows.append(dict(cik=q["cik"],issuer=q["issuer"],signal=q["accepted"][:10],petition=e["eventDate"],
                acc=e["acc"],url=e["url"],register="ghost-events.json"))
    for acc,(day,note) in statement16.EVENTS.items():
        if "Chapter 11" in note:
            q=pool[AMBIENT]
            rows.append(dict(cik=q["cik"],issuer=q["issuer"],signal=q["accepted"][:10],petition=day,
                acc=acc,url=ghost.SEC+str(q["cik"])+"/"+acc+".txt",register="statement16.py"))
    amend(rows,corrections)
    for row in rows:
        require(row["petition"]<SEALED,"sealed period")
        row["timing"]=timing(row["petition"],row["signal"])
    return sorted(rows,key=lambda r:(r["signal"],r["cik"]))


def release():
    payload=FILE.read_bytes()
    require(digest(payload)==PIN,"receipt changed")
    d=json.loads(payload)
    require(d["tradeEligible"] is False and d["state"]=="ABSTAIN","research drift")
    pool=unknowns()
    require(len({c["cik"] for c in d["cases"]})==len(d["cases"]),"duplicate issuer")
    for case in d["cases"]:
        check(case,pool)
        q=pool[case["cik"]]
        case.update(issuer=q["issuer"],signal=q["accepted"][:10],timing=timing(case["petition"],q["accepted"][:10]))
    d["cases"].sort(key=lambda c:(c["signal"],c["cik"]))
    d["linked"]=linked(pool,d["corrections"])
    require(not {c["cik"] for c in d["cases"]}&{r["cik"] for r in d["linked"]},"already recorded")
    d["unknown"]=len(pool)
    return d
