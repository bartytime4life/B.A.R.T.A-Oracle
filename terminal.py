"""Private, retrospective Market History archives. No trading or return simulation."""
import argparse
import hashlib
import json
import math
import time
from pathlib import Path
from urllib.request import build_opener

from filings import RefuseRedirect
from us_history import sessions

ROOT = Path(__file__).resolve().parent
LIMIT = 300_000
TERMS = "https://getmarkethistory.com/docs/terms"
BASE = "https://getmarkethistory.com/api/v1/bars/stocks/us/"
CASES = {
    "IRBT": dict(name="iRobot", alias="IRBTQ", providerId=21658, venue="Nasdaq",
                 suspension="2025-12-22", end="2025-12-23", removal="2026-01-26",
                 outcome="No legacy common recovery under plan. Cancelled Jan 23, 2026.",
                 sources={"Suspension": "https://www.sec.gov/Archives/edgar/data/1159167/000135445726000045/irbtdelistreason.txt",
                          "Plan": "https://www.sec.gov/Archives/edgar/data/1159167/000119312525318337/d97115d8k.htm", "Effective": "https://www.sec.gov/Archives/edgar/data/1159167/000115916726000006/irbt-20260122.htm"}),
    "NKLA": dict(name="Nikola", alias="NKLAQ", providerId=22480, venue="Nasdaq",
                 suspension="2025-02-26", end="2025-03-01", removal=None,
                 outcome="No equity distribution. FINRA reports Dec 12, 2025 effectiveness. OCC references Dec 26. Timing held for review.",
                 sources={"Suspension": "https://www.sec.gov/Archives/edgar/data/1731289/000173128925000011/nkla-20250219.htm",
                          "FINRA": "https://www.finra.org/sites/default/files/2025-12/UPC-125-2025-NKLAQ.pdf",
                          "OCC": "https://infomemo.theocc.com/infomemos?number=58050"}),
    "X": dict(name="U.S. Steel", alias="X", providerId=24139, venue="NYSE",
              suspension="2025-06-18", end="2025-06-21", removal="2025-06-30",
              outcome="USD 55 gross cash per eligible share, Jun 18, 2025.",
              sources={"NYSE terms": "https://www.sec.gov/Archives/edgar/data/876882/000087688225000016/ruleprovisionnotice.htm"}),
    "HES": dict(name="Hess", alias="HES", providerId=21340, venue="NYSE",
                suspension="2025-07-18", end="2025-07-20", removal="2025-07-29",
                outcome="1.025 Chevron shares per eligible share, Jul 18, 2025. Fractional cash excluded.",
                sources={"NYSE terms": "https://www.sec.gov/Archives/edgar/data/4447/000087666125000523/ruleprovisionnotice.htm"}),
}


def calendar(case):
    return [d for d in sessions(case["suspension"]) if "2025-01-01" <= d < case["suspension"]]


def summarize(symbol, raw, earlier=False):
    case = CASES[symbol]
    days = (["2024-12-26", "2024-12-27", "2024-12-30", "2024-12-31"] + calendar(case)[:2]
            if earlier else calendar(case))
    lines = raw.splitlines()
    if len(raw) > LIMIT or len(lines) != len(days):
        raise ValueError(f"{symbol} incomplete or extra sessions")
    peak = drawdown = 0
    for day, line in zip(days, lines, strict=True):
        row = json.loads(line)
        hour = "04" if "2025-03-09" <= day < "2025-11-02" else "05"
        if (row["timestamp"] != day + "T" + hour + ":00:00Z"
                or row["symbol_id"] != case["providerId"] or row["symbol"] != case["alias"]
                or row["is_gap"] is not False or row["gap_fill_method"] != 0):
            raise ValueError(f"{symbol} identity, gap or calendar mismatch on {day}")
        o, h, low, c, v, n = (row[k] for k in ("open", "high", "low", "close", "volume", "trade_count"))
        if (not all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in (o,h,low,c,v,n))
                or not low <= min(o,c) <= max(o,c) <= h or type(n) is not int):
            raise ValueError(f"{symbol} invalid bar on {day}")
        peak = max(peak, c)
        drawdown = min(drawdown, c / peak - 1)
    return dict(first=days[0], last=days[-1], count=len(days), drawdownPct=round(drawdown*100, 2),
                sha256=hashlib.sha256(raw).hexdigest())


def catalog(earlier=False):
    pins = json.loads((ROOT / ("evidence/earlier.json" if earlier else "evidence/terminal.json")).read_text(encoding="utf8"))
    return [dict(symbol=s, **(dict(c, end="2025-01-04") if earlier else c), **pins[s])
            for s,c in CASES.items()]


def fetch(case):
    start = "2024-12-26" if case["first"].startswith("2024") else "2025-01-01"
    url = BASE + case["symbol"] + "/1d?start=" + start + "&end=" + case["end"]
    with build_opener(RefuseRedirect()).open(url, timeout=30) as response:
        headers = {"X-Hours":"regular", "X-Feed":"consolidated", "X-Format":"jsonl",
                   "X-Session":"exchange America/New_York 00:00", "X-Row-Count":str(case["count"])}
        if response.status != 200 or any(response.headers.get(k) != v for k,v in headers.items()):
            raise ValueError("Unexpected provider metadata or truncated window")
        return response.read(LIMIT+1)


def audit(folder, download=False, earlier=False):
    if download:
        if folder.resolve().is_relative_to(ROOT):
            raise ValueError("Use private storage outside the repository")
        folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    for i, case in enumerate(catalog(True) if earlier else catalog()):
        symbol = case["symbol"]
        path = folder / (symbol + ".jsonl")
        if download:
            if i:
                time.sleep(31)
            raw = fetch(case)
        else:
            with path.open("rb") as src:
                raw = src.read(LIMIT+1)
        result = summarize(symbol, raw, earlier)
        if any(case[k] != v for k,v in result.items()):
            raise ValueError(f"{symbol} changed archive. Independent review required")
        if download:
            with path.open("xb") as out:
                out.write(raw)
        print(symbol, json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--download", type=Path, help="New private directory. Review " + TERMS)
    group.add_argument("--verify", type=Path, help="Offline directory")
    parser.add_argument("--earlier", action="store_true", help="Separate December bridge directory")
    args = parser.parse_args()
    audit(args.download or args.verify, args.download is not None, args.earlier)
