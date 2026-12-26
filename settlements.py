"""Reproduce the retrospective SEC fail-balance sample. Never a simulation feed."""
import argparse
import io
import json
import re
import time
import zipfile
from datetime import date
from decimal import Decimal

import terminal
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, build_opener

from filings import RefuseRedirect
from us_history import sessions

BASE = "https://www.sec.gov/files/data/fails-deliver-data/cnsfails"
FILE = Path(__file__).resolve().parent / "evidence" / "settlements.json"
# Reviewed issue fingerprint, inclusive reference session window, OTC memo if applicable.
# Exclude suspension gaps, new BBBY, pre-split NKLA and post-cancellation balances.
ISSUES = {
    "SAVEQ": ("60efa88d01bea7136eac0b8f", "2024-11-19", "2025-03-11", 55567),
    "IRBT": ("b3d139ba258e8ee625344844", "2022-09-01", "2025-12-19", None),
    "IRBTQ": ("b3d139ba258e8ee625344844", "2025-12-22", "2026-01-22", 57986),
    "NKLA": ("d4e4f5abac2f05592f5560e3", "2024-06-24", "2025-02-25", None),
    "NKLAQ": ("d4e4f5abac2f05592f5560e3", "2025-02-26", "2025-12-11", 56113),
    "FRC": ("25cb7c7c51b99a524529f46c", "2022-09-01", "2023-04-28", None),
    "FRCB": ("25cb7c7c51b99a524529f46c", "2023-05-03", "2026-01-30", 52352),
    "CLVSQ": ("3daa6013823f6d5e9f52fd34", "2022-12-21", "2023-07-07", 51627),
    "BBBY": ("ea583dbe840cb2b5e4ec2940", "2022-09-01", "2023-05-02", None),
    "BBBYQ": ("ea583dbe840cb2b5e4ec2940", "2023-05-03", "2023-09-28", 52354),
    "X": ("755cc3d7ce1c6530909bdf28", "2022-09-01", "2025-06-17", None),
    "HES": ("6e89ebb8b84e2366a999e995", "2022-09-01", "2025-07-17", None),
    "TWTR": ("fb2fff63febb244f27cc92d5", "2022-09-01", "2022-10-27", None),
    "SIVB": ("ab642e77081fa468dace0399", "2022-09-01", "2023-03-09", None),
    "SBNY": ("c50992d4f5d6ffea797317d2", "2022-09-01", "2023-03-10", None),
}
DAYS = list(sessions("2026-01-30"))
PREV = dict(zip(DAYS[1:], DAYS))
PARTS = [f"{y}{m:02}{h}" for y in range(2022, 2027) for m in range(1,13)
         if 202209 <= y*100+m <= 202601 for h in "ab"]
MAX = 5_000_000


def parse(raw, part):
    if part not in PARTS or len(raw) > MAX:
        raise ValueError("Archive outside review")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        item, = z.infolist()
        if item.file_size > 20_000_000:
            raise ValueError("Oversize member")
        lines = z.read(item).decode("latin1").splitlines()
    if lines[0].strip() != "SETTLEMENT DATE|CUSIP|SYMBOL|QUANTITY (FAILS)|DESCRIPTION|PRICE":
        raise ValueError("Unexpected SEC columns")
    for line in lines[1:]:
        fields = line.split("|")
        if len(fields) < 3 or fields[2] not in ISSUES:
            continue
        stamp, identity, symbol, qty, _, price = fields
        fingerprint, start, end, _ = ISSUES[symbol]
        if sha256(identity.encode()).hexdigest()[:24] != fingerprint:
            continue
        day = date.fromisoformat(stamp).isoformat()
        if day in ("2025-01-09", "2025-01-10"):
            continue  # settlement-only Jan 9 and ambiguous next-day reference
        if day not in PREV or not stamp.startswith(part[:6]):
            raise ValueError(f"Check settlement calendar {part} {day}")
        if not start <= PREV[day] <= end:
            continue
        if not qty.isdigit() or int(qty) < 1:
            raise ValueError("Bad balance")
        if price == ".":
            cents = None
        elif re.fullmatch(r"[0-9]+\.[0-9]{2}", price):
            cents = int(price.replace(".", ""))
            if cents <= 1:
                cents = None  # uncertain rounded low prices
        else:
            raise ValueError(f"Check price field {price!r}")
        yield symbol, [day, cents, int(qty), part]


def compile_sample(folder, contact=None, pins=None):
    result = dict(archives={}, series={s: [] for s in ISSUES})
    seen = set()
    for part in PARTS:
        path = folder / ("cnsfails"+part+".zip")
        fetch = contact and not path.exists()
        if fetch:
            time.sleep(1)
            request = Request(BASE+part+".zip", headers={"User-Agent":"Oracle Research "+contact})
            with build_opener(RefuseRedirect()).open(request, timeout=45) as response:
                raw = response.read(MAX+1)
        else:
            with path.open("rb") as f:
                raw = f.read(MAX+1)
        digest = sha256(raw).hexdigest()
        if pins is not None and pins[part] != digest:
            raise ValueError("Source revision requires review: "+part)
        result["archives"][part] = digest
        for symbol, row in parse(raw, part):
            key = symbol, row[0]
            if key in seen:
                raise ValueError(f"Duplicate {key}")
            seen.add(key)
            result["series"][symbol].append(row)
        if fetch:
            with path.open("xb") as f:
                f.write(raw)
    for rows in result["series"].values():
        rows.sort()
    return result


def release():
    raw = FILE.read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise ValueError("Changed retrospective evidence")
    return json.loads(raw)


def coverage(symbol, rows):
    """Partition the entire review interval. A missing row always ends a run."""
    _, first, last, memo = ISSUES[symbol]
    if not memo:
        raise ValueError("OTC coverage only")
    days = [d for d in DAYS if first <= d <= last and d < DAYS[-1]]
    index = {}
    for i, (ref, day, cents, _, _) in enumerate(rows):
        if ref not in days or PREV[day] != ref or ref in index or (i and rows[i-1][0] >= ref):
            raise ValueError("Invalid reference sequence")
        if cents is not None and (type(cents) is not int or cents <= 1):
            raise ValueError("Unusable price")
        index[ref] = i
    spans = []
    for d in days:
        j = index.get(d)
        kind = "absent" if j is None else "withheld" if rows[j][2] is None else "priced"
        if not spans or spans[-1]["kind"] != kind:
            spans.append(dict(kind=kind, first=d, offset=j, count=0))
        spans[-1]["last"] = d
        spans[-1]["count"] += 1
    return dict(expected=len(days), spans=spans)


def dashboard():
    result = {}
    for symbol, records in release()["series"].items():
        memo = ISSUES[symbol][3]
        rows = [[PREV[d], d, c, n, p] for d,c,n,p in records]
        result[symbol] = dict(memo=memo, rows=rows)
        if memo:
            result[symbol]["coverage"] = coverage(symbol, rows)
    return result


def classify(last_minute, sec_cents):
    """Inclusive rounding envelope. Compatibility does not identify an auction print."""
    diff = abs(Decimal(last_minute) * 100 - sec_cents)
    if diff == 0:
        return "equal"
    if diff <= Decimal("0.5"):
        return "withinHalfCent"
    return "withinCent" if diff <= 1 else "overOneCent"


def reconcile(folder):
    """Summary and exception dates only. No replication of vendor prices."""
    data = dashboard()
    result = {}
    for case in terminal.catalog():
        symbol = case["symbol"]
        with (folder / (symbol + ".jsonl")).open("rb") as f:
            raw = f.read(terminal.LIMIT + 1)
        if sha256(raw).hexdigest() != case["sha256"]:
            raise ValueError("Unreviewed private input")
        rows = [json.loads(line, parse_float=Decimal) for line in raw.splitlines()]
        closes = {r["timestamp"][:10]: r["close"] for r in rows}
        counts = dict(equal=0, withinHalfCent=0, withinCent=0, overOneCent=0)
        exceptions = []
        for day, settlement, cents, _, part in data[symbol]["rows"]:
            if day not in closes or cents is None:
                continue
            kind = classify(closes[day], cents)
            counts[kind] += 1
            if kind == "overOneCent":
                exceptions.append([day, settlement, part])
        result[symbol] = dict(overlap=sum(counts.values()), **counts, exceptions=exceptions)
    return result


def comparison():
    raw = FILE.with_name("comparison.json").read_bytes()
    if sha256(raw).hexdigest() != "ab504d1b9bb3e563f17a0863749decfc5a59eccea671069e800f0a9fefaa8cc6":
        raise ValueError("Changed comparison evidence")
    return json.loads(raw)



PIN = "a67d04a0542dd5e52e31caa487a139ee19b921e28e90a7f8c9e848379f4c7fe2"
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--download", metavar="CONTACT", help="SEC identification including email")
    parser.add_argument("--compare", type=Path, help="Original private terminal archive directory")
    args = parser.parse_args()
    if args.download:
        if not re.fullmatch(r"[ -~]+@[^\s@]+", args.download):
            parser.error("Include your contact email for SEC requests")
        args.folder.mkdir(exist_ok=True, parents=True)
    expected = release()
    if compile_sample(args.folder, args.download, expected["archives"]) != expected:
        raise ValueError("Cannot reproduce published evidence")
    if args.compare:
        report = reconcile(args.compare)
        if report != comparison():
            raise ValueError("Comparison mismatch")
        print(json.dumps(report, sort_keys=True))
    print(len(PARTS), "archives verified", sum(map(len, expected["series"].values())), "balances")
