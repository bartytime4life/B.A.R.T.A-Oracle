"""Going-concern warnings in annual reports, tested against cash and assets alone. docs/GOING-CONCERN-PROTOCOL.md came first."""
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
from statistics import fmean

import cpi_lab
import event_lab
from physical import canonical, digest, require
import population

PROTOCOL = "fd0371cf24e426f0e41099adb926d5e324edd70fea77589e5d4d525bb627baa9"
PIN = "a113d0fda95dc2e8bd549a958aed9e829bb875ee0f04429b08b607013bea9a1e"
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


def judge(rows, unknown, history):
    """Cash and assets alone against the same model with the warning added."""
    def score(row):
        plain = event_lab.logistic([dict(x=r["x"][:1], y=r["y"]) for r in history], row["x"][:1])
        return dict(row, plain=plain, warned=event_lab.logistic(history, row["x"]))

    def gaps(row, y):
        return (row["warned"]-y)**2-(row["plain"]-y)**2, event_lab.log_loss(row["warned"], y)-event_lab.log_loss(row["plain"], y)
    rows, unknown = [score(r) for r in rows], [score(r) for r in unknown]
    scores = {m: dict(brier=fmean((r[m]-r["y"])**2 for r in rows), log=fmean(event_lab.log_loss(r[m], r["y"]) for r in rows))
              for m in ("plain", "warned")}
    found = {name: cpi_lab.paired([gaps(r, r["y"])[i] for r in rows]) for i, name in enumerate(("brier", "log"))}
    worst = fmean([gaps(r, r["y"])[0] for r in rows]+[max(gaps(r, 0)[0], gaps(r, 1)[0]) for r in unknown])
    return dict(scores=scores, gaps=found, worst=worst,
                passed=found["brier"][0] <= -.01 and found["brier"][2] < 0 and found["log"][2] < 0)


def release():
    cpi_lab.checked("docs/GOING-CONCERN-PROTOCOL.md", PROTOCOL)
    source = json.loads(cpi_lab.checked("evidence/going-concern.json", PIN))
    rows, review = source["rows"], source["review"]
    require([r[:3] for r in review] == [[r[1], r[2], r[5]] for r in draw(rows)], "Review sample")
    right = sum(r[3] for r in review if r[2])
    records = {r[2]: r for r in population.release()["records"]}
    require(len({r[0] for r in rows}) == len(rows), "Repeated signal")
    usable, blank = [], 0
    for acc, cik, _, _, filed, warned, _ in rows:
        record = records[acc]
        require(record[0] == cik and filed <= record[3][:10] < "2015", "Signal date")
        if record[7] is None or not record[8]:
            blank += 1
            continue
        usable.append(dict(acc=acc, when=record[3], train=record[5], x=[record[7]/record[8], warned], y=record[10]))
    usable.sort(key=lambda r: (r["when"], r["acc"]))
    groups = {name: [r for r in usable if r["train"] is train and (r["y"] is None) is missing]
              for name, train, missing in (("training", True, False), ("test", False, False), ("unknown", False, True))}
    counts = {}
    for name, group in groups.items():
        told = [r for r in group if r["x"][1]]
        counts[name] = dict(n=len(group), warned=len(told))
        if name != "unknown":
            counts[name].update(positive=sum(r["y"] for r in group), warnedPositive=sum(r["y"] for r in told))
    result = dict(verdict="ABSTAIN", tradeEligible=False, linked=len(rows), dropped=source["dropped"], blank=blank,
                  warned=sum(r[5] for r in rows), review=dict(flagged=sum(r[2] for r in review), right=right,
                                                            quiet=sum(not r[2] for r in review),
                                                            missed=sum(not r[2] and not r[3] for r in review)), counts=counts)
    if right >= 54 and counts["training"]["warned"] >= 30 and counts["test"]["warned"] >= 20:
        result["result"] = judge(groups["test"], groups["unknown"], groups["training"])
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", type=Path, nargs=2, metavar=("REPORTS", "LISTS"), help="Recreate the links from saved reports and filing lists")
    folders = parser.parse_args().rebuild
    print(canonical(dict(zip(("rows", "dropped"), link(*folders))) if folders else release()))
