"""Offline historical close windows. No interpolation, order or portfolio API."""
import argparse
import hashlib
import json
import re
import subprocess
from datetime import date, datetime, timedelta
from pathlib import Path

FILE = Path(__file__).parent / "evidence" / "daily-windows.json"
PIN = "bd2426ccf4336e464c9344af337dbd74c15f326bdb0e03fbdea5de3ac51c6235"
# Explicit closures within these short US trading windows only.
CLOSED = {"2010-11-25", "2010-12-24", "2011-01-17", "2012-01-02", "2012-01-16", "2012-02-20"}

# Dated corrections, applied when the record is read. The pinned file keeps its original values.
CORRECTIONS = [dict(
    issue="0000872821-WL", made="2027-01-01", recorded="2011-05-25", corrected="2011-05-19",
    source="https://www.sec.gov/Archives/edgar/data/36270/000095012311052112/l42734e8vk.htm",
    note="M&T reported the completed merger and the exchange ratio in an 8-K six days before the filing cited first.")]


def extract(text):
    # Match the direct close AND the separate running average. Never parse a mean-only table.
    triples = re.findall(r"(\d+/\d+/\d{4}) +\$([0-9]+\.\d\d) +\$([0-9]+\.\d\d)", text)
    return sorted([[datetime.strptime(day, "%m/%d/%Y").date().isoformat(),
                    int(price.replace(".", "")), int(avg.replace(".", ""))]
                   for day, price, avg in triples])


def validate(window):
    start, stop = map(date.fromisoformat, (window["first"], window["last"]))
    days = [start + timedelta(days=i) for i in range((stop-start).days+1)]
    expected = [d.isoformat() for d in days if d.weekday() < 5 and d.isoformat() not in CLOSED]
    if not expected or [r[0] for r in window["rows"]] != expected:
        raise ValueError("Incomplete, duplicate or unordered trading sessions")
    if stop > date.fromisoformat(window["publication"]):
        raise ValueError("Invalid publication date")
    total = 0
    for count, (_, price, mean) in enumerate(window["rows"], 1):
        if type(price) is not int or price <= 0 or type(mean) is not int:
            raise ValueError("Expected positive cents")
        total += price
        if abs(total - count * mean) * 2 > count:
            raise ValueError("Published running mean differs by more than half a cent")


def amend(windows, corrections):
    for fix in corrections:
        found = [w for w in windows if w["issue"] == fix["issue"]]
        if len(found) != 1 or found[0]["terms"]["filed"] != fix["recorded"] or not (
                found[0]["terms"]["effective"] <= fix["corrected"] < fix["recorded"]):
            raise ValueError("Correction does not match the record")
        terms = found[0]["terms"]
        terms.update(filed=fix["corrected"], source=fix["source"],
                     correction=dict(made=fix["made"], recorded=fix["recorded"], source=terms["source"], note=fix["note"]))


def release():
    raw = FILE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("Daily evidence changed")
    data = json.loads(raw)
    for w in data:
        validate(w)
    amend(data, CORRECTIONS)
    return data


def snapshot(issue, cutoff):
    date.fromisoformat(cutoff)
    window = next(x for x in release() if x["issue"] == issue)
    return dict(issue=issue, cutoff=cutoff, ranking="DENY", tradeEligible=False,
                prices=window["rows"] if cutoff >= window["publication"] else [],
                terms=window["terms"] if cutoff >= window["terms"]["filed"] else None)


def clovis_review():
    """Conditional ranges only. Never feed rounded cumulative averages to the price API."""
    raw = FILE.with_name("clovis-means.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "a2c00ff449c03b768d82636a4005f3f0d62011f7693d05959937d47c09b87145":
        raise ValueError("Clovis source changed")
    data = json.loads(raw)
    from us_history import sessions
    expected = [s for s in sessions("2016-02-12") if s >= "2015-11-16"]
    if [r[0] for r in data["means"]] != expected:
        raise ValueError("Clovis calendar changed")
    previous = 0
    bounds = []
    for n, (day, mean) in enumerate(data["means"], 1):
        # Under nearest-cent rounding, cumulative error is at most n/2 cents.
        # A difference of consecutive sums has error at most n-0.5 cents.
        diff = n * mean - previous
        previous = n * mean
        bounds.append([day, diff - n + 1, diff + n - 1])
    return dict(**data, conditionalBoundsCents=bounds, priceEligible=False, tradeEligible=False)


def verify(folder):
    for w in release():
        path = folder / w["file"]
        if path.stat().st_size > 2000000 or hashlib.sha256(path.read_bytes()).hexdigest() != w["sha256"]:
            raise ValueError("Original PDF changed")
        text = subprocess.check_output(["pdftotext", "-layout", str(path.resolve()), "-"], timeout=30)
        if extract(text.decode()) != w["rows"]:
            raise ValueError("Re-extraction mismatch")
    return {"verified": True, "documents": len(release())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    arg = parser.add_mutually_exclusive_group(required=True)
    arg.add_argument("--verify", type=Path)
    arg.add_argument("--issue", choices=[x["issue"] for x in release()])
    parser.add_argument("--as-of", default=date.today().isoformat())
    args = parser.parse_args()
    print(json.dumps(verify(args.verify) if args.verify else snapshot(args.issue, args.as_of)))
