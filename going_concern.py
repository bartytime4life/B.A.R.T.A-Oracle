"""Going-concern warnings in annual reports, tested against cash and assets alone. docs/GOING-CONCERN-PROTOCOL.md came first."""
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
from statistics import fmean, stdev

import cpi_lab
import event_lab
from physical import canonical, digest, require
import population

PROTOCOL = "fd0371cf24e426f0e41099adb926d5e324edd70fea77589e5d4d525bb627baa9"
PIN = ""
# Words just before "substantial doubt" that make the sentence a rule, a maybe or something past.
HEDGE = re.compile(r"\b(?:could|may|might|would|if|whether|never|longer|alleviat\w*|remov\w*|eliminat\w*|resolv\w*|"
                   r"mitigat\w*|previous\w*|prior|requires?|evaluat\w*|standards?|guidance|when|unless|should|determin\w*)\b"
                   r"|\b(?:no|not)\b.{0,20}$", re.I)
DOUBT, CONCERN = re.compile(r"substantial\s+doubt", re.I), re.compile(r"going[\s-]+concern", re.I)


def text(report):
    return " ".join(" ".join(v.split()) for k, v in report.items() if k.startswith("section") and type(v) is str)


def warnings(words):
    """Sentences that say, in plain terms, that there is substantial doubt about a going concern."""
    found = []
    for sentence in re.split(r'(?<=[.;!?])\s+(?=[A-Z“"(])', words):
        doubt = DOUBT.search(sentence)
        if doubt and CONCERN.search(sentence) and not HEDGE.search(sentence[max(0, doubt.start()-90):doubt.start()]):
            found.append(sentence)
    return found


def signals():
    """The dated quarterly signals of Population lab. Outcomes stay out of this list."""
    keys = ("cik", "name", "acc", "accepted", "source", "train", "status", "cash", "assets")
    return [dict(zip(keys, row)) for row in population.release()["records"] if row[3] >= "2011"]


def annual(filings, year, before):
    """The one original annual report for a period that ended in that year, if it was accepted before the signal."""
    found = [f for f in filings if f[0] in ("10-K", "10-KT", "10-K405") and f[2][:4] == str(year)]
    if len(found) != 1 or found[0][3][:19].replace("T", " ") >= before[:19]:
        return None
    return found[0]


def link(corpus, lists):
    """Give each signal its earlier report and whether that report warns. See docs/GOING-CONCERN.md for the folders."""
    rows, dropped = [], Counter()
    for signal in signals():
        year = int(signal["accepted"][:4])-1
        path = Path(corpus)/f"{signal['cik']}_{year}.json"
        if not path.exists():
            dropped["no report in the collection"] += 1
            continue
        filing = annual(json.loads((Path(lists)/f"{signal['cik']}.json").read_text("utf-8")), year, signal["accepted"])
        if not filing:
            dropped["no single report filed before the signal"] += 1
            continue
        raw = path.read_bytes()
        words, end = text(json.loads(raw)), date.fromisoformat(filing[2])
        if f"{end:%B} {end.day}, {end.year}".lower() not in words.lower():
            dropped["the text does not show that year end"] += 1
            continue
        rows.append([signal["acc"], signal["cik"], year, filing[4], filing[1], int(bool(warnings(words))), digest(raw)])
    return rows, dict(dropped)


def draw(rows):
    """60 reports with a warning and 40 without, in an order fixed by a hash. No outcome is read."""
    reports = {(r[1], r[2]): r for r in rows}
    order = sorted(reports.values(), key=lambda r: digest(f"GC108|{r[1]}|{r[2]}".encode()))
    return [r for r in order if r[5]][:60] + [r for r in order if not r[5]][:40]
