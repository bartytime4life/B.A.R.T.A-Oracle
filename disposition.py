"""Scope-limited review of a frozen primary filing inventory and linked HTML exhibits."""
import json
from pathlib import Path
import re

import credit_study
from physical import digest, require
import surveillance

# One-based positions cannot be reused across a changed accession list.
INVENTORY="cfac9e3923a6a048d6be4b1b872a7e5a3d30603849053a07137242ffbf881640"
GROUPS=[
 ("Operating results","Results announcement. Use the corresponding periodic accounts once, without adding the release as a second observation.",[1,5,8,13,17,23,35,36,39,41,43,46,47,49,51,53,54,56,58,59,60,66,68,121]),
 ("Governance","Officer, director or compensation disclosure. No new borrowing threshold inferred.",[11,12,16,19,25,38,40,44,48,52,61,62,63,65,88,89,91,98,119,122,123,130,136]),
 ("Governance","Voting, meeting or charter disclosure. No realized financing assumed.",[3,20,22,33,34,37,42,50,57]),
 ("Operating update","Investor presentation or conference notice. No independent financial observation.",[2,6,9,18,67]),
 ("Operating update","Interim freight statistics. Distinguish volume and yield from cash collections.",[4,7,10,14,21]),
 ("Amendment","Annual report amendment. Preserve the later timestamp and do not overwrite the original vintage.",[15,92,117,120]),
 ("Emergency funding","Debtor-in-possession financing or subsequent modification. Postpetition only.",[24,26,28,29,104,105,111]),
 ("Asset disposal","Sale agreement, sale process or closing during bankruptcy. Gross proceeds cannot be attributed to common equity.",[27,30,31,132,133,134,138,143,144]),
 ("Restructuring","Asset disposition and termination of junior DIP obligations.",[32]),
 ("Capital allocation","Repurchase authorization. No completed repurchase assumed.",[45]),
 ("Listing","Dual listing approval, not a delisting.",[55]),
 ("Credit facility","Conditional maturity change.",[64]),
 ("Asset disposal","Contingent aircraft sale.",[69,70]),
 ("Reporting delay","Form 12b-25 and preliminary results. Do not backdate the final quarter.",[71]),
 ("Restructuring","Consent solicitation or update. Not independent financing proceeds.",[72,75]),
 ("Listing","Listing notice following petition. Stop exchange execution assumptions.",[73,103,125]),
 ("Periodic accounts","Postpetition financial statements. Exclude from prediction of the already disclosed petition.",[74,85,107,115,126,131]),
 ("Default","Acceleration trigger disclosure. Retain separately from the petition.",[76]),
 ("Court reporting","Monthly operating report. Reporting perimeter can differ from consolidated accounts.",[77,86,96,109,110,112,116,129,135,140,146]),
 ("Refinancing","Exit revolver commitment. Commitment does not establish unrestricted cash.",[78]),
 ("Restructuring","Rights offering update for reorganized issuer. No recovery inferred for prior shares.",[79,82]),
 ("Restructuring","Confirmation hearing rescheduled.",[80]),
 ("Restructuring","Alternative proposal or standalone reorganization update.",[81,83]),
 ("Restructuring","Plan confirmation. Distinguish confirmation from effectiveness.",[84,147]),
 ("Refinancing","Equipment notes and trust financing after emergence.",[87]),
 ("Listing","Expected listing of reorganized shares. Do not splice security histories.",[90]),
 ("Equity","Successor share count. Keep separate from old common.",[93]),
 ("Reporting delay","Late quarterly filing triggered exchange noncompliance notice.",[94]),
 ("Periodic accounts","Post-emergence accounts. Separate predecessor and successor.",[95,99]),
 ("Operating update","Engine agreement provides monthly credits. No unrestricted cash assumption.",[97]),
 ("Liquidity","Processor holdback agreement and amendment. Count once and review reserve conditions.",[100,101]),
 ("Bankruptcy","New 2025 case and acceleration. Do not relabel the 2024 petition.",[102]),
 ("Restructuring","Agreements in principle or tender results during restructuring.",[106,108]),
 ("Equity","Registration rights consent and waiver, not a debt covenant waiver.",[113]),
 ("Restructuring","Restructuring support agreement. Do not assume consummation.",[114,137,145]),
 ("Wind-down","Orderly wind-down disclosed. No common recovery inferred.",[118]),
 ("Equity","Authorized share increase. Authorization alone does not establish dilution.",[124]),
 ("Court reporting","NOL protection procedures or order affecting equity transfers.",[127,128]),
 ("Restructuring","Plan or disclosure statement update. No final distribution established by this filing.",[139,141,142]),
 ("Cancellation","Old common cancelled.",[148])
]


def review(primary,archive):
    require(surveillance.PIN==INVENTORY,"Re-review accession list")
    notes={}
    for kind,note,positions in GROUPS:
        for n in positions:
            require(n not in notes,"Duplicate disposition")
            notes[n]=(kind,note)
    rows=surveillance.release()["records"]
    require(sorted(notes)==list(range(1,len(rows)+1)),"Disposition gap")
    output=[]
    for n,x in enumerate(rows,1):
        a=x["accession"]
        raw=(primary/a).read_bytes()
        require(digest(raw)==x["sha256"],"Changed primary")
        recent=json.loads((primary/(x["symbol"]+"sub")).read_bytes())["filings"]["recent"]
        items=recent["items"][recent["accessionNumber"].index(a)]
        exhibits=[]
        links=set(re.findall(r'href="([^"#]+)"',raw.decode(errors="replace"),re.I))
        for h in sorted(links):
            if not re.fullmatch(r'[A-Za-z0-9_.-]+\.htm',h) or ".." in h:
                continue
            body=(archive/(a+"_"+h)).read_bytes()
            text=credit_study.text(body).lower()
            require(len(text)>40 and "undeclared automated tool" not in text,"Inspect attachment "+h)
            topics=[k for k,v in surveillance.PATTERNS.items() if re.search(v,text)]
            exhibits.append(dict(file=h,sha256=digest(body),topics=topics))
        kind,note=notes[n]
        output.append(dict(accession=a,items=items,category=kind,note=x.get("finding",note),exhibits=exhibits))
    return output
