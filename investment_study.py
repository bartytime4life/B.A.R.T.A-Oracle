"""Does heavy capital spending come before faster sales growth? Offline study with frozen rules.

Rules: docs/INVESTMENT-PROTOCOL.md. Nothing here feeds a forecast, paper trade or the ledger.
"""
from __future__ import annotations

import argparse
import base64
from bisect import bisect_left
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
import io
import json
import math
from pathlib import Path
import random
import re
from statistics import fmean, median
import time
import zipfile
import zlib
from datetime import date, timedelta

import filings
from physical import canonical, digest, require

ROOT = Path(__file__).resolve().parent
PROTOCOL = ROOT / "docs/INVESTMENT-PROTOCOL.md"
DESIGN = "7340bdfe5d26e7be759c8865fbda802ea191b75e7f4a1e132f5d92c242f82543"
BASE = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/"
PACKAGES = [f"{year}q{quarter}.zip" for year in range(2009, 2016) for quarter in range(1, 5)]
SEAL, SPLIT, LAST = "2016", "2014", "2015"      # Prefixes compared with ISO acceptance times
FLOW, POINT = "4", "0"
TAGS = {
    "revenue": (FLOW, ("Revenues", "SalesRevenueNet")),
    "capital": (FLOW, ("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets")),
    "depreciation": (FLOW, ("Depreciation", "DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
                            "DepreciationAmortizationAndAccretionNet")),
    "assets": (POINT, ("Assets",)),
}
DURATION = {tag: quarters for quarters, tags in TAGS.values() for tag in tags}
SIGNALS = ("intensity", "change")
SIMPLE = ("none", "last", "median")
OTHERS = SIMPLE + ("groups",)
FLOOR = 10_000_000
CELL, TRAIN_MIN, SCORE_MIN, INDUSTRY_MIN = 20, 300, 200, 20
DRAWS, SEED, TAIL, EDGE = 10_000, 20261228, 0.0125, 0.02
MISSING = ("no later 10-K", "changed fiscal year", "no usable revenue")
COVERED = (1000, 6000, "2011")                   # What the earlier coverage study read
ACCEPTED = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d(:\d\d(\.\d+)?)?")
MAX_ZIP = 200 * 1024 * 1024


def frozen():
    require(digest(PROTOCOL.read_bytes()) == DESIGN, "The study protocol changed")


def iso(text):
    return date.fromisoformat(f"{text[:4]}-{text[4:6]}-{text[6:]}").isoformat()


def shift(day, years):
    """Period ends in these files are month ends, so move to the same month's last day."""
    d = date.fromisoformat(day)
    year, month = (d.year + years + 1, 1) if d.month == 12 else (d.year + years, d.month + 1)
    return (date(year, month, 1) - timedelta(days=1)).isoformat()


# Reading the packages

def table(archive, name, needed):
    """Yield the needed columns by header name, since the SEC has changed the layout before."""
    with archive.open(name) as raw, io.TextIOWrapper(raw, encoding="latin1", newline="\n") as lines:
        header = next(lines).rstrip("\r\n").split("\t")
        require(set(needed) <= set(header), f"Unexpected {name} layout")
        extra = [header.index(c) for c in ("segments",) if c in header]
        places = [header.index(c) for c in needed]
        for line in lines:
            cells = line.rstrip("\r\n").split("\t")
            if len(cells) < len(header) - 1:
                raise ValueError(f"Damaged row in {name}")
            if any(cells[i] for i in extra):
                continue
            yield [cells[i] for i in places]


def amount(text):
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    return float(value) if value.is_finite() and abs(value) < 2**53 else None


def read_package(path):
    """Return every original 10-K accepted before 2016 with the values the study may use."""
    require(path.name in PACKAGES, "Package outside 2009 to 2015")
    found = {}
    with zipfile.ZipFile(path) as archive:
        for acc, cik, sic, country, form, period, accepted in table(
                archive, "sub.txt", ("adsh", "cik", "sic", "countryba", "form", "period", "accepted")):
            if form != "10-K" or not period:
                continue
            require(ACCEPTED.fullmatch(accepted), "Acceptance time")
            if accepted >= SEAL:
                continue
            require(acc not in found, "Duplicate accession")
            end = iso(period)
            found[acc] = dict(acc=acc, cik=int(cik), sic=int(sic) if sic.isdigit() else None, us=country == "US",
                              end=end, accepted=accepted, raw=defaultdict(set))
        for acc, tag, version, day, quarters, unit, coreg, value in table(
                archive, "num.txt", ("adsh", "tag", "version", "ddate", "qtrs", "uom", "coreg", "value")):
            if (acc in found and DURATION.get(tag) == quarters and version.startswith("us-gaap/")
                    and unit == "USD" and not coreg and value):
                found[acc]["raw"][tag, iso(day)].add(amount(value))
    return list(found.values())


def pick(filing, measure, days):
    """Use the first tag that has every needed date. A conflict makes the measure missing."""
    for tag in TAGS[measure][1]:
        values = [filing["raw"].get((tag, day)) for day in days]
        if all(values):
            return [next(iter(v)) for v in values] if all(len(v) == 1 and None not in v for v in values) else None
    return None


def firsts(docs):
    """The first accepted 10-K for each company and period."""
    kept = {}
    for doc in sorted(docs, key=lambda d: (d["accepted"], d["acc"])):
        kept.setdefault((doc["cik"], doc["end"]), doc)
    return kept


# One row per signal filing

def limited(value):
    return max(-1.0, min(1.0, value))


def signal_row(doc):
    """Everything here comes from one filing, so a later filing cannot change it."""
    if not doc["us"] or not doc["sic"] or 6000 <= doc["sic"] < 7000:
        return None
    now, before = doc["end"], shift(doc["end"], -1)
    sales = pick(doc, "revenue", (now, before))
    if not sales or min(sales) < FLOOR:
        return None
    spent, worn = pick(doc, "capital", (now,)), pick(doc, "depreciation", (now,))
    both, assets = pick(doc, "capital", (now, before)), pick(doc, "assets", (now, before))
    return dict(cik=doc["cik"], sic=doc["sic"], industry=doc["sic"] // 100, end=now, acc=doc["acc"],
                accepted=doc["accepted"], growth=limited(math.log(sales[0] / sales[1])),
                intensity=spent[0] / worn[0] if spent and worn and spent[0] >= 0 and worn[0] > 0 else None,
                change=both[0] / assets[0] - both[1] / assets[1]
                if both and assets and min(both) >= 0 and min(assets) > 0 else None)


def outcome(row, kept, later):
    """Return (value, acceptance time, reason it is missing)."""
    after = shift(row["end"], 1)
    doc = kept.get((row["cik"], after))
    if doc and doc["accepted"] > row["accepted"]:
        sales = pick(doc, "revenue", (after, row["end"]))
        if not sales or sales[1] <= 0:
            return None, doc["accepted"], MISSING[2]
        return (limited(math.log(sales[0] / sales[1])) if sales[0] > 0 else -1.0), doc["accepted"], None
    moved = any(d["accepted"] > row["accepted"] and d["end"] > row["end"] and d["end"][5:7] != row["end"][5:7]
                for d in later[row["cik"]])
    return None, None, MISSING[1] if moved else MISSING[0]


def panel(docs):
    require(all(d["accepted"] < SEAL for d in docs), "Sealed filing")
    require(len({d["acc"] for d in docs}) == len(docs), "Duplicate accession across packages")
    kept = firsts(docs)
    later = defaultdict(list)
    for doc in kept.values():
        later[doc["cik"]].append(doc)
    rows = []
    for key in sorted(kept):
        row = signal_row(kept[key])
        if row:
            row["outcome"], row["known"], row["missing"] = outcome(row, kept, later)
            rows.append(row)
    return rows


# Forecasts, fitted on training rows only

def cuts(values, groups):
    ordered = sorted(values)
    return [ordered[math.ceil(len(ordered) * k / groups) - 1] for k in range(1, groups)]


def fit(train, signal):
    growth, level = cuts([r["growth"] for r in train], 5), cuts([r[signal] for r in train], 3)
    wide, narrow = defaultdict(list), defaultdict(list)
    for r in train:
        g = bisect_left(growth, r["growth"])
        wide[g].append(r["outcome"])
        narrow[g, bisect_left(level, r[signal])].append(r["outcome"])
    middle = median(r["outcome"] for r in train)
    return dict(growth=growth, level=level, median=middle, wide={g: median(v) for g, v in wide.items()},
                narrow={k: median(v) for k, v in narrow.items() if len(v) >= CELL})


def predict(model, row, signal):
    g = bisect_left(model["growth"], row["growth"])
    group = model["wide"].get(g, model["median"])
    return dict(none=0.0, last=row["growth"], median=model["median"], groups=group,
                signal=model["narrow"].get((g, bisect_left(model["level"], row[signal])), group))


# Scoring

def intervals(scored):
    """Resample whole industries. Each draw uses the same industries for every comparison."""
    clusters = defaultdict(lambda: [0, *[0.0] * len(OTHERS)])
    for row, guess in scored:
        total, own = clusters[row["industry"]], abs(row["outcome"] - guess["signal"])
        total[0] += 1
        for i, name in enumerate(OTHERS, 1):
            total[i] += abs(row["outcome"] - guess[name]) - own
    groups = [clusters[k] for k in sorted(clusters)]
    rng, draws = random.Random(SEED), [[] for _ in OTHERS]
    for _ in range(DRAWS):
        sums = [sum(column) for column in zip(*rng.choices(groups, k=len(groups)))]
        for i, values in enumerate(draws, 1):
            values.append(sums[i] / sums[0])
    at = math.floor(DRAWS * TAIL)
    result = {}
    for name, values in zip(OTHERS, draws):
        values.sort()
        result[name] = [values[at], values[-1 - at]]
    return result


def errors(scored):
    return {name: fmean(abs(r["outcome"] - g[name]) for r, g in scored) for name in (*OTHERS, "signal")}


def bounds(scored, lost):
    """Rescore as if every missing company had done very badly, very well, or whatever moves the answer most."""
    result = {}
    for label, value in (("badly", -1.0), ("well", 1.0)):
        result[label] = errors(scored + [({"outcome": value}, g) for _, g in lost])
    count = len(scored) + len(lost)
    base = errors(scored)
    for label, side in (("hurt", -1), ("help", 1)):
        result[label] = {name: ((base[name] - base["signal"]) * len(scored)
                                + side * sum(abs(g[name] - g["signal"]) for _, g in lost)) / count for name in OTHERS}
    return result


def study(rows, signal, seen=frozenset()):
    usable = [r for r in rows if r[signal] is not None]
    train = [r for r in usable if r["accepted"] < SPLIT and r["outcome"] is not None and r["known"] < SPLIT]
    test = [r for r in usable if SPLIT <= r["accepted"] < LAST]
    found = [r for r in test if r["outcome"] is not None]
    result = dict(signal=signal, train=len(train), eligible=len(test), scored=len(found),
                  industries=len({r["industry"] for r in found}),
                  noSignal=sum(SPLIT <= r["accepted"] < LAST and r[signal] is None for r in rows),
                  missing={m: sum(r["missing"] == m for r in test) for m in MISSING},
                  trainMissing=sum(r["accepted"] < SPLIT and not (r["outcome"] is not None and r["known"] < SPLIT)
                                   for r in usable), decision="ABSTAIN")
    if len(train) < TRAIN_MIN or len(found) < SCORE_MIN or result["industries"] < INDUSTRY_MIN:
        return dict(result, verdict="insufficient data")
    model = fit(train, signal)
    scored = [(r, predict(model, r, signal)) for r in found]
    lost = [(r, predict(model, r, signal)) for r in test if r["outcome"] is None]
    error, spread, limits = errors(scored), intervals(scored), bounds(scored, lost)
    best = min(error[name] for name in SIMPLE)
    checks = dict(
        beatsAll=all(error[n] > error["signal"] and spread[n][0] > 0 for n in OTHERS),
        largeEnough=error["signal"] <= best * (1 - EDGE),
        survivesMissing=all(limits[k]["signal"] < min(limits[k][n] for n in OTHERS) for k in ("badly", "well")))
    unused = [(r, g) for r, g in scored if not covered(r) and r["cik"] not in seen]
    return dict(result, errors=error, intervals=spread, bounds=limits, checks=checks,
                verdict="passed" if all(checks.values()) else "failed",
                overlap=dict(archive=sum(covered(r) for r in found), named=sum(r["cik"] in seen for r in found),
                             unused=len(unused), unusedErrors=errors(unused) if unused else None))


def covered(row):
    """Inside the files the coverage study already read."""
    return COVERED[0] <= row["sic"] < COVERED[1] and row["accepted"] >= COVERED[2]


# Evidence that holds company numbers without a "cik" label: the first column of a table, or the keys.
COLUMNS = {"recovery.json": "rows", "chronology.json": "records", "population.json": "records"}
KEYS = {"ghost-events.json": None, "statement16.json": "index"}


def named(folder=ROOT / "evidence"):
    """Company numbers that appear in committed evidence."""
    seen = set()

    def walk(item):
        if isinstance(item, dict):
            for key, value in item.items():
                if key.lower() == "cik" and str(value).isdigit():
                    seen.add(int(value))
                elif key.endswith("CIKs") and isinstance(value, list):
                    seen.update(int(v) for v in value if str(v).isdigit())
                walk(value)
        elif isinstance(item, list):
            for value in item:
                walk(value)

    for path in sorted(folder.glob("*.json")):
        data = json.loads(path.read_text())
        if isinstance(data, dict) and isinstance(data.get("payload"), str):
            data = json.loads(zlib.decompress(base64.b64decode(data["payload"])))
        walk(data)
        if path.name in COLUMNS:
            seen.update(int(row[0]) for row in data[COLUMNS[path.name]])
        if path.name in KEYS:
            keys = data[KEYS[path.name]] if KEYS[path.name] else data
            seen.update(int(key) for key in keys)
    return seen


def report(docs, seen=frozenset()):
    rows = panel(docs)
    return dict(protocol=DESIGN, state="exploratory", tradeEligible=False, comparisons=len(SIGNALS) * len(OTHERS),
                filings=len(docs), rows=len(rows), years=dict(sorted(Counter(r["accepted"][:4] for r in rows).items())),
                studies=[study(rows, s, seen) for s in SIGNALS])


# Files

def receipt(folder):
    require(all((folder / name).is_file() for name in PACKAGES), "All 28 packages are needed")
    return {name: digest((folder / name).read_bytes()) for name in PACKAGES}


def fetch(folder, contact, download=filings.download, wait=time.sleep):
    """Download missing packages from the SEC, one at a time."""
    require(filings.valid_contact(contact), "Add your SEC contact first")
    folder.mkdir(parents=True, exist_ok=True)
    for name in PACKAGES:
        path = folder / name
        if path.exists():
            continue
        try:
            raw = download(BASE + name, contact, limit=MAX_ZIP, accept="application/zip")
        except Exception:
            raise ValueError(f"The SEC did not send {name}. No retry attempted") from None
        require(len(raw) <= MAX_ZIP and zipfile.is_zipfile(io.BytesIO(raw)), "The SEC reply was not a ZIP file")
        part = path.with_suffix(".partial")
        part.write_bytes(raw)
        part.replace(path)
        wait(1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Private folder for the SEC files. Keep it outside the repository")
    step = parser.add_mutually_exclusive_group(required=True)
    step.add_argument("--fetch", action="store_true", help="Download the 28 SEC packages (needs your SEC contact)")
    step.add_argument("--receipt", action="store_true", help="Record file hashes before looking at any outcome")
    step.add_argument("--run", action="store_true", help="Run the frozen study once")
    args = parser.parse_args(argv)
    frozen()
    folder = args.folder.resolve()
    require(folder != ROOT and ROOT not in folder.parents, "Choose a folder outside the repository")
    saved = folder / "receipt.json"
    if args.fetch:
        import sec_contact
        fetch(folder, sec_contact.read())
    elif args.receipt:
        text = canonical(dict(protocol=DESIGN, files=receipt(folder))) + "\n"  # Before the file exists
        with saved.open("x") as out:
            out.write(text)
    else:
        require(saved.is_file(), "Run --receipt first")
        require(json.loads(saved.read_text()) == dict(protocol=DESIGN, files=receipt(folder)),
                "The files or the protocol changed after the receipt")
        docs = [doc for name in PACKAGES for doc in read_package(folder / name)]
        result = dict(report(docs, named()), receipt=digest(saved.read_bytes()))
        with (folder / "result.json").open("x") as out:
            out.write(canonical(result) + "\n")
        for item in result["studies"]:
            print(item["signal"], item["verdict"], item["decision"])


if __name__ == "__main__":
    main()
