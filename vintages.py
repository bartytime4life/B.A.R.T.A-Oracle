"""Accession-bound SEC facts and reviewed common stock outcomes. No trading IO."""
import argparse
from datetime import date
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from filings import ARCHIVE, calendar_day, digest, MAX_BYTES, read_limited
from us_history import ISSUES, build, require

ROOT = Path(__file__).resolve().parent / "evidence"
RELEASE = ROOT / "vintages.json"
PIN = "571f38fb296624f2447e737cbd48a6d630824e8767ef63052410b9d70da14aa4"
DOCUMENTS = ["aapl-20230930.htm", "msft-20230930.htm", "amzn-20230930.htm", "tsla-20230930.htm",
             "sivb-20221231.htm", "twtr-20220630.htm", "bbby201910k.htm", "bbby10q-2020q1.htm"]


def extract(raw, review):
    """Limited to reviewed US GAAP instant contexts, USD consolidated totals."""
    require(0 < len(raw) <= MAX_BYTES and b"<!DOCTYPE" not in raw.upper(), "Unexpected inline filing")
    root = ET.fromstring(raw)
    units = {u.get("id") for u in root.findall(".//{*}unit")
             if len(u) == 1 and u.findtext("{*}measure", "").strip() == "iso4217:USD"}
    contexts = {c.get("id") for c in root.findall(".//{*}context")
                if c.findtext("{*}period/{*}instant") == review["period"]
                and c.findtext("{*}entity/{*}identifier", "").lstrip("0") == review["cik"]
                and c.find("{*}entity/{*}segment") is None and c.find("{*}scenario") is None}
    values = {}
    for x in root.findall(".//{*}nonFraction"):
        name = x.get("name")
        if (name not in ("us-gaap:Assets", "us-gaap:Liabilities") or
                x.get("contextRef") not in contexts or x.get("unitRef") not in units):
            continue
        text = "".join(x.itertext()).strip().replace(",", "")
        scale = int(x.get("scale", "0"))
        require(re.fullmatch(r"[0-9]{1,15}", text) and 0 <= scale <= 9 and not x.get("sign"),
                "Unsupported filing number")
        amount = int(text) * 10**scale
        require(values.setdefault(name, amount) == amount and 0 < amount < 2**53, "Conflicting totals")
    require("us-gaap:Assets" in values, "Missing total assets")
    return values


def reproduce(folder):
    reviews = json.loads((ROOT / "equitai/reviews.json").read_bytes())["filings"]
    hashes = {f["id"]: f["sha256"] for f in release()["filings"]}
    results = []
    for f, document in zip(reviews, DOCUMENTS, strict=True):
        raw = read_limited(folder / (f["id"] + ".htm"))
        require(digest(raw) == hashes[f["id"]], "Unexpected original document")
        url = ARCHIVE + f["cik"] + "/" + f["id"].replace("-", "") + "/" + document
        results.append(dict(**f, primary=url, sha256=digest(raw), usd=extract(raw, f)))
    return results


def check_events(data):
    """Reject contradictory prices, late sessions and retroactive cash assumptions."""
    outcomes = {}
    for x in data["outcomes"]:
        key = x["issue"]
        require(key in data["issues"] and key not in outcomes, "Duplicate or unknown outcome")
        require(type(x["cents"]) is int and x["cents"] >= 0 and x["source"].startswith(ARCHIVE),
                "Invalid gross terms")
        require(calendar_day(x["effective"]) <= calendar_day(x["filed"]), "Premature confirmation")
        outcomes[key] = x
    seen = set()
    for p in data["prices"]:
        key = p["issue"], p["date"]
        require(key not in seen and p["issue"] in data["issues"], "Duplicate or unknown observation")
        seen.add(key)
        require(p["source"].startswith(ARCHIVE) and type(p["cents"]) is int and p["cents"] > 0,
                "Invalid price")
        require(calendar_day(p["date"]) <= calendar_day(p["filed"]), "Price published before session")
        x = outcomes.get(p["issue"])
        require(not x or p["date"] <= x["effective"], "Price after common shares ended")
        if "splitFactor" in p:
            require(p["splitFactor"] == 200 and p["issue"] == "0000895126-common-legacy" and
                    p["date"] < "2020-04-14" <= p["filed"] and
                    p["reportedCents"] == p["cents"] * 200, "Reverse split mismatch")


def verify_sources(folder):
    """Exact byte comparison only. See the release for report URLs and source locators."""
    records = release()["documents"]
    for doc in records:
        path = folder / doc["file"]
        require(path.stat().st_size == doc["bytes"] and digest(path.read_bytes()) == doc["sha256"],
                "Changed source " + doc["file"])
    return {"matchedDocuments": len(records)}


def release():
    raw = RELEASE.read_bytes()
    require(digest(raw) == PIN, "Issue evidence changed")
    data = json.loads(raw)
    check_events(data)
    return data


def snapshot(day, issue, shares=1, archive=None):
    """End-of-day research view. Unknown values never become zero or cash."""
    calendar_day(day)
    require(type(shares) is int and 1 <= shares <= 1000000, "Invalid whole shares")
    data = release()
    record = data["issues"][issue]
    facts = [f for f in data["filings"] if issue == f["cik"].zfill(10) + "-common" and max(f["filed"], f["accepted"][:10]) <= day]
    prices = [p for p in data["prices"] if p["issue"] == issue and p["filed"] <= day and p["date"] <= day]
    outcome = next((x for x in data["outcomes"] if x["issue"] == issue and
                    max(x["effective"], x["filed"]) <= day), None)
    result = dict(asOf=day, issue=issue, identity=record, shares=shares, filings=facts,
                  reportedPrices=prices, outcome=outcome, tradeEligible=False, cashCreditedCents=0,
                  grossCents=None if outcome is None else outcome["cents"] * shares)
    if archive is not None:
        require(issue in ISSUES.values() and record["figi"], "No reviewed price mapping")
        tape = next(t for t in archive["stocks"] if t["issue"] == issue)
        require(ISSUES.get(tape["symbol"]) == issue and tape["symbol"] == record["symbol"]
                and tape["basis"] == "raw USD cents", "Wrong security or basis")
        # A missing session stays missing, even if yesterday's close is available.
        price = next((row[1] for row in tape["rows"] if row[0] == day), None)
        result.update(sessionCloseCents=price, source=tape["source"], vintage="current history",
                      priceHash=archive["sha256"][tape["symbol"]+"-eod.json"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", default=date.today().isoformat())
    parser.add_argument("--issue", choices=release()["issues"])
    parser.add_argument("--shares", type=int, default=1)
    parser.add_argument("--archive", type=Path, help="Local us_history raw directory")
    parser.add_argument("--through", help="Last completed archive session")
    parser.add_argument("--verify-originals", type=Path, help="Local pinned SEC documents")
    parser.add_argument("--verify-sources", type=Path, help="Verify new price and SVB source files")
    args = parser.parse_args()
    if args.verify_sources:
        if args.issue or args.verify_originals:
            parser.error("Use --verify-sources on its own")
        print(json.dumps(verify_sources(args.verify_sources)))
        return
    if args.verify_originals:
        require(reproduce(args.verify_originals) == release()["filings"], "Original documents differ")
    if args.issue:
        archive = build(args.archive, args.through) if args.archive else None
        report = snapshot(args.as_of, args.issue, args.shares, archive)
    elif args.verify_originals:
        report = {"matched": len(release()["filings"])}
    else:
        parser.error("Select an issue or verify originals")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
