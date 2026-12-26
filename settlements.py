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


def dashboard():
    return {s: dict(memo=ISSUES[s][3], rows=[[PREV[d], d, c, n, p] for d,c,n,p in rows])
            for s,rows in release()["series"].items()}


def reconcile(folder):
    """Compare pinned regular-session closes against SEC reference candidates in cents."""
    data = dashboard()
    result = {}
    for case in terminal.catalog():
        symbol = case["symbol"]
        with (folder / (symbol + ".jsonl")).open("rb") as f:
            raw = f.read(terminal.LIMIT + 1)
        if sha256(raw).hexdigest() != case["sha256"]:
            raise ValueError("Unreviewed private input")
        rows = [json.loads(line, parse_float=Decimal) for line in raw.splitlines()]
        closes = {r["timestamp"][:10]: r["close"] * 100 for r in rows}
        differences = [abs(closes[day] - cents) for day, _, cents, _, _ in data[symbol]["rows"]
                       if day in closes and cents is not None]
        result[symbol] = dict(overlap=len(differences), overOneCent=sum(d > 1 for d in differences))
    return result


PIN = "f1ddfa9096d1c81d4ee3e3b5c0b2479d9966cb079732b6b550bad216c4c2dfd7"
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
        print(json.dumps(reconcile(args.compare), sort_keys=True))
    print(len(PARTS), "archives verified", sum(map(len, expected["series"].values())), "balances")
