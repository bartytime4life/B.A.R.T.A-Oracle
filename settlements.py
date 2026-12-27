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
    "JOANQ": ("2be419fe310a09d0086246a3", "2024-03-28", "2024-04-29", 54390),
    "EXPRQ": ("7b1ea6a57b74247cf6e80c6c", "2024-04-25", "2024-12-30", 55843),
    "TCSGQ": ("37a4f4ebb28968946631d72f", "2024-12-26", "2025-01-27", 55963),
    "ENDPQ": ("1a58dbc1d00ed789b561b1e8", "2022-09-01", "2024-04-22", 50936),
    "SRNEQ": ("0aafa70b64a2879b6981ecee", "2023-02-23", "2024-04-12", 51992),
    "YELLQ": ("b7ba8c9115d3949474585389", "2023-08-16", "2026-06-30", "https://investors.myyellow.com/stock-information"),
    "AUDAQ": ("f6fbb3664b9edd8fea0f8f1f", "2024-01-09", "2024-09-27", "https://www.sec.gov/Archives/edgar/data/1067837/000162828024036469/aud-20240630.htm"),
    "GOLLQ": ("d8118a3929d6842eb5ce9e9d", "2024-01-29", "2025-06-05", 54016),
    "BIGGQ": ("1206a9fcccc83c072355ded6", "2024-09-10", "2025-05-30", 55162),
    "SICPQ": ("a8eda5261ec4c98e69f57dec", "2024-09-19", "2026-03-30", 55210),
    "CORZQ": ("c45561b04475101df5a344e3", "2023-01-03", "2024-01-22", 51705),
    "REVRQ": ("77e9cc2af6aed920350a65c6", "2022-10-21", "2023-05-01", 51222),
    "PRTYQ": ("de9844a58ba43c71f563a773", "2023-02-14", "2023-10-11", 51793),
    "PTRAQ": ("0c5b7e0ec53f76d0bbc63fdd", "2023-08-17", "2024-03-12", 53049),
    "WEWKQ": ("a05090bddcf765385f67ee67", "2023-11-08", "2024-06-10", 53516),
    "RADCQ": ("b7a036933fc321eebe076a07", "2023-10-17", "2024-08-29", 53383),
    "SAVEQ": ("60efa88d01bea7136eac0b8f", "2024-11-19", "2025-03-11", 55567),
    "IRBT": ("b3d139ba258e8ee625344844", "2022-09-01", "2025-12-19", None),
    "IRBTQ": ("b3d139ba258e8ee625344844", "2025-12-22", "2026-01-22", 57986),
    "NKLA": ("d4e4f5abac2f05592f5560e3", "2024-06-24", "2025-02-25", None),
    "NKLAQ": ("d4e4f5abac2f05592f5560e3", "2025-02-26", "2025-12-11", 56113),
    "FRC": ("25cb7c7c51b99a524529f46c", "2022-09-01", "2023-04-28", None),
    "FRCB": ("25cb7c7c51b99a524529f46c", "2023-05-03", "2026-11-30", 52352),
    "CLVSQ": ("3daa6013823f6d5e9f52fd34", "2022-12-21", "2023-07-07", 51627),
    "BBBY": ("ea583dbe840cb2b5e4ec2940", "2022-09-01", "2023-05-02", None),
    "BBBYQ": ("ea583dbe840cb2b5e4ec2940", "2023-05-03", "2023-09-28", 52354),
    "X": ("755cc3d7ce1c6530909bdf28", "2022-09-01", "2025-06-17", None),
    "HES": ("6e89ebb8b84e2366a999e995", "2022-09-01", "2025-07-17", None),
    "TWTR": ("fb2fff63febb244f27cc92d5", "2022-09-01", "2022-10-27", None),
    "SIVB": ("ab642e77081fa468dace0399", "2022-09-01", "2023-03-09", None),
    "SBNY": ("c50992d4f5d6ffea797317d2", "2022-09-01", "2023-03-10", None),
}
DAYS = list(sessions("2026-11-30"))
PREV = dict(zip(DAYS[1:], DAYS))
# NSCC A9538. Jan 9 was a settlement day, never an equity trading session.
# Keep the listed comparison cohort frozen and exclude ambiguous Jan 10 repeats.
PREV["2025-01-09"] = "2025-01-08"
PARTS = [f"{y}{m:02}{h}" for y in range(2022, 2027) for m in range(1,13)
         if 202209 <= y*100+m <= 202611 for h in "ab"]
MAX = 5_000_000


def archive_lines(raw, part):
    if part not in PARTS or len(raw) > MAX:
        raise ValueError("Archive outside review")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        item, = z.infolist()
        if item.file_size > 20_000_000:
            raise ValueError("Oversize member")
        lines = z.read(item).decode("latin1").splitlines()
    if lines[0].strip() != "SETTLEMENT DATE|CUSIP|SYMBOL|QUANTITY (FAILS)|DESCRIPTION|PRICE":
        raise ValueError("Unexpected SEC columns")
    return lines[1:]


def parse(raw, part):
    for line in archive_lines(raw, part):
        fields = line.split("|")
        if len(fields) < 3 or fields[2] not in ISSUES:
            continue
        stamp, identity, symbol, qty, _, price = fields
        fingerprint, start, end, otc = ISSUES[symbol]
        if sha256(identity.encode()).hexdigest()[:24] != fingerprint:
            continue
        day = date.fromisoformat(stamp).isoformat()
        if day == "2025-01-10" or (day == "2025-01-09" and not otc):
            continue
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


def archive_url(part):
    if part not in PARTS:
        raise ValueError("Unknown SEC source")
    base = BASE.replace("/data/", "/data/other/") if part.startswith("202605") else BASE
    return base + part + ".zip"


def compile_sample(folder, contact=None, pins=None):
    result = dict(archives={}, series={s: [] for s in ISSUES})
    seen = set()
    for part in PARTS:
        path = folder / ("cnsfails"+part+".zip")
        fetch = contact and not path.exists()
        if fetch:
            time.sleep(1)
            request = Request(archive_url(part), headers={"User-Agent":"Oracle Research "+contact})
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
    return dict(expected=len(days), spans=spans,
                windows={str(h): window_audit(days, spans, h) for h in (5, 20, 60, 120)})


def window_audit(days, spans, horizon):
    """Earliest least-incomplete interval. Descriptive only, never a test sample."""
    if type(horizon) is not int or horizon <= 0:
        raise ValueError("Invalid horizon")
    kinds = []
    for span in spans:
        start = len(kinds)
        length, kind = span["count"], span["kind"]
        if (type(length) is not int or length <= 0 or start + length > len(days)
                or kind not in ("priced", "absent", "withheld")
                or days[start] != span["first"] or days[start + length - 1] != span["last"]):
            raise ValueError("Invalid session partition")
        kinds.extend([kind] * length)
    if len(kinds) != len(days):
        raise ValueError("Incomplete partition")
    if len(days) < horizon:
        return dict(status="short", completeWindows=0)
    gaps = [0]
    for kind in kinds:
        gaps.append(gaps[-1] + int(kind != "priced"))
    counts = [gaps[i + horizon] - gaps[i] for i in range(len(days) - horizon + 1)]
    start = counts.index(min(counts))
    stop = start + horizon
    missing = []
    for i in range(start, stop):
        if kinds[i] == "priced":
            continue
        if i == start or kinds[i] != kinds[i - 1]:
            missing.append(dict(reason=kinds[i], first=days[i], count=0))
        missing[-1]["last"] = days[i]
        missing[-1]["count"] += 1
    return dict(status="gaps" if missing else "covered", completeWindows=counts.count(0),
                first=days[start], last=days[stop - 1], missing=counts[start], ranges=missing)


def dashboard():
    result = {}
    for symbol, records in release()["series"].items():
        memo = ISSUES[symbol][3]
        rows = [[PREV[d], d, c, n, p] for d,c,n,p in records]
        result[symbol] = dict(memo=memo, rows=rows)
        if memo:
            result[symbol]["coverage"] = coverage(symbol, rows)
    return result


def check_raw_date(lines, symbol, day, expected_count, cents):
    """Count all records on a date before ticker filtering. Stop on identity drift."""
    stamp = day.replace("-", "")
    fingerprint = ISSUES[symbol][0]
    count = 0
    hits = []
    for line in lines:
        if not line.startswith(stamp):
            continue
        fields = line.split("|")
        if len(fields) != 6 or fields[0] != stamp:
            raise ValueError("Malformed settlement record")
        count += 1
        same_issue = sha256(fields[1].strip().upper().encode()).hexdigest()[:24] == fingerprint
        same_symbol = fields[2].strip().upper() == symbol
        if same_symbol != same_issue:
            raise ValueError("Ticker or security identity changed. Review required.")
        if same_issue:
            hits.append(fields[-1])
    expected = [] if cents is None else [f"{cents // 100}.{cents % 100:02}"]
    if count != expected_count or hits != expected:
        raise ValueError("Recheck settlement count or matching prices")


def otc_review(folder=None):
    """Frozen PR 16 questions. External comparisons never supply prices."""
    data = dashboard()
    release_hashes = release()["archives"]
    checks = [
        ("SAVEQ", "2024-12-12", "Conflict"),
        ("SAVEQ", "2025-01-08", "SEC cent reference"),
        ("SAVEQ", "2025-01-22", "Two displays agree"),
        ("PTRAQ", "2023-10-06", "Single display"),
        ("PTRAQ", "2023-10-13", "Single display"),
        ("PTRAQ", "2023-10-19", "Single display"),
        ("PTRAQ", "2023-11-09", "Single display"),
    ]
    # All securities on the checked settlement date, including rows outside ISSUES.
    counts = {"2024-12-13": 4993, "2025-01-09": 4603, "2025-01-23": 5141,
              "2023-10-09": 0, "2023-10-16": 4781, "2023-10-20": 4590, "2023-11-10": 5575}
    reviewed = []
    for symbol, ref, status in checks:
        group = data[symbol]
        window = group["coverage"]["windows"]["60"]
        if not window["first"] <= ref <= window["last"]:
            raise ValueError("Review interval changed")
        day = "2025-01-09" if ref == "2025-01-08" else DAYS[DAYS.index(ref)+1]
        part = day[:7].replace("-", "") + ("a" if day[8:] <= "15" else "b")
        rows = [row for row in group["rows"] if row[0] == ref]
        if status == "SEC cent reference":
            if len(rows) != 1 or rows[0][1:3] != [day, 50] or rows[0][4] != part:
                raise ValueError("Recheck SEC precision and date")
        elif rows:
            raise ValueError("Reassess previously absent reference")
        if folder is not None:
            with (folder / ("cnsfails" + part + ".zip")).open("rb") as src:
                raw = src.read(MAX + 1)
            if sha256(raw).hexdigest() != release_hashes[part]:
                raise ValueError("Unreviewed SEC archive " + part)
            check_raw_date(archive_lines(raw, part), symbol, day, counts[day],
                           rows[0][2] if rows else None)
        links = {"ChartExchange": f"https://chartexchange.com/symbol/otc-{symbol.lower()}/historical/"}
        if symbol == "SAVEQ":
            links["Quiver"] = "https://www.quiverquant.com/stock/SAVEQ/historical-prices/"
        reviewed.append(dict(symbol=symbol, reference=ref, status=status, comparisons=links,
                             fileDate=day, dateRows=counts[day],
                             identityCheck=("no settlement" if not counts[day] else
                                            "matched" if rows else "no ticker or identifier match"),
                             settlementChecked=None if day == "2023-10-09" else day,
                             archive=archive_url(part),
                             archiveSha256=release_hashes[part], secCents=rows[0][2] if rows else None))
    return dict(reviewed="2026-12-26", cases=reviewed,
                rawReplay=folder is not None, settlementSha256=PIN,
                holiday="https://www.dtcc.com/-/media/Files/pdf/2023/9/13/a9338.pdf",
                calendar="https://www.dtcc.com/Globals/PDFs/2025/January/03/a9538",
                scope="SEC cents only. Display comparisons may share feeds. No vendor storage rights inferred.")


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



def reference_targets():
    """Map every original >1 cent exception to the pinned SEC fact."""
    rows = dashboard()
    targets = {}
    for symbol, case in comparison().items():
        cents = {(d, b, p): c for d, b, c, _, p in rows[symbol]["rows"]}
        for day, settlement, part in case["exceptions"]:
            price = cents[day, settlement, part]
            if price is None or (symbol, day) in targets:
                raise ValueError("Missing or duplicate exception")
            targets[symbol, day] = price
    return targets


def close_review():
    raw = FILE.with_name("close-review.json").read_bytes()
    if sha256(raw).hexdigest() != "b2894901350436695a1d210fd9f37593451c9dd68c15e44d626e111e2ca26774":
        raise ValueError("Changed closing evidence")
    review = json.loads(raw)
    labels = {(s, d): status for s, item in review["facts"].items()
              for d, status in item["review"].items()}
    if (labels.keys() != reference_targets().keys() or
            not set(labels.values()) <= {"exact", "cent-rounded"}):
        raise ValueError("Review no longer covers the exception set")
    for s, outcome in review["outcomes"].items():
        if "reviewThrough" in outcome:
            if ISSUES[s][2] != outcome["reviewThrough"] or outcome["planCents"] is not None:
                raise ValueError("Unresolved review boundary")
        elif ISSUES[s][2] >= outcome["effective"]:
            raise ValueError("Window includes an exit or successor")
    return review


def recheck(path):
    """User-supplied unadjusted closes. No network, no price export, no promotion."""
    import csv
    targets = reference_targets()
    results = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        if next(reader, None) != ["symbol", "session", "close_usd"]:
            raise ValueError("Expected symbol,session,close_usd")
        for symbol, day, price in reader:
            key = symbol, day
            if key not in targets or key in results:
                raise ValueError("Unknown or duplicate case")
            if not re.fullmatch(r"[0-9]{1,7}(?:\.[0-9]{1,8})?", price) or Decimal(price) <= 0:
                raise ValueError("Invalid close")
            delta = abs(Decimal(price)*100 - targets[key])
            results[key] = ("exact" if delta == 0 else "cent-rounded" if delta < Decimal("0.5")
                            else "review")
    if results.keys() != targets.keys():
        raise ValueError("Incomplete reference review")
    labels = close_review()["facts"]
    changed = sorted([s,d] for (s,d),result in results.items() if labels[s]["review"][d] != result)
    return dict(checked=len(results), changed=changed)



PIN = "975faf425757db07d131f1df14b4a1de5ae1aaac2d2168dd079a51e58f2eda92"
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--download", metavar="CONTACT", help="SEC identification including email")
    parser.add_argument("--compare", type=Path, help="Original private terminal archive directory")
    parser.add_argument("--references", type=Path, help="Optional licensed 76-row close check CSV")
    parser.add_argument("--audit-otc", action="store_true",
                        help="Offline replay of the seven OTC checks against six local SEC archives")
    args = parser.parse_args()
    if args.audit_otc:
        if args.download or args.compare or args.references:
            parser.error("--audit-otc is a standalone offline check")
        print(json.dumps(otc_review(args.folder), indent=2, sort_keys=True))
        raise SystemExit(0)
    if args.download:
        if not re.fullmatch(r"[ -~]+@[^\s@]+", args.download):
            parser.error("Include your contact email for SEC requests")
        args.folder.mkdir(exist_ok=True, parents=True)
    expected = release()
    if compile_sample(args.folder, args.download, expected["archives"]) != expected:
        raise ValueError("Cannot reproduce published evidence")
    if args.references:
        check = recheck(args.references)
        print(json.dumps(check))
        if check["changed"]:
            raise ValueError("Independent closing figures require review")
    if args.compare:
        report = reconcile(args.compare)
        if report != comparison():
            raise ValueError("Comparison mismatch")
        print(json.dumps(report, sort_keys=True))
    print(len(PARTS), "archives verified", sum(map(len, expected["series"].values())), "balances")
