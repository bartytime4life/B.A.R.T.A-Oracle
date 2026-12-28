"""Bounded source discovery, local dataset audits and pinned EquitAI release."""
import argparse
import csv
import gzip
import io
import json
import re
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
from importlib import import_module
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import build_opener, Request

import daily_windows
import terminal
import settlements
from vintages import release
from filings import RefuseRedirect, calendar_day, instant

ROOT = Path(__file__).resolve().parent / "evidence" / "equitai"
CSV_HASH = "bff7723cee70ebf2f4032b818bb5f133826fb62efcd16468f366b53eb136628f"
GZ_HASH = "4d8e35d21c43f4d437d937450527aefa82e85e354b9f302be99f65083497d239"
LICENSE_HASH = "a5d1d2d4f3810dd0c904c0c8f6716c1b12fc2f3abb00bbafffe33e3ccbd7d822"
HEADER = "rebalance_date,symbol,V,G,Q,S,I,int_4d,cont_4d".split(",")
LIMIT = 8 * 1024 * 1024
HF = "https://huggingface.co/api/datasets"
GH = "https://api.github.com/search/repositories"
NAME = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,119}"


def digest(raw):
    return sha256(raw).hexdigest()


def canonical(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def audit_csv(raw):
    """Inspect candidate content without inferring licensing or availability from column names."""
    require(0 < len(raw) <= LIMIT, "Empty or oversized file")
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    header = next(reader, [])
    require(0 < len(header) <= 128 and len(set(header)) == len(header) and all(header), "Bad header")
    columns = set(header)
    date_key = next((k for k in ("rebalance_date", "date", "as_of") if k in columns), None)
    id_key = next((k for k in ("security_id", "symbol", "ticker") if k in columns), None)
    seen, dates, symbols = set(), Counter(), set()
    count = missing = duplicates = late = 0
    for fields in reader:
        require(len(fields) == len(header), "Ragged CSV")
        row = dict(zip(header, fields))
        count += 1
        missing += sum(not x.strip() or (k != id_key and x.strip().lower() in
                                             {"na", "null", "nan", "n/a"}) for k, x in row.items())
        if date_key:
            day = row[date_key]
            calendar_day(day)
            dates[day] += 1
            if row.get("filing_date"):
                late += calendar_day(row["filing_date"]) > calendar_day(day)
        if id_key:
            key = row[id_key]
            symbols.add(key)
            if date_key:
                duplicates += (day, key) in seen
                seen.add((day, key))
        if header == HEADER:
            require(re.fullmatch("[A-Z-]{1,5}", key) and day.endswith("-01"), "Invalid score key")
            require(all(re.fullmatch("10|[1-9]", v) for v in fields[2:7]), "Invalid pillar")
            expected = (sum(map(int, fields[2:6])) * 5 + 1) // 2
            require(str(expected) == fields[7], "Integer composite differs")
            require(re.fullmatch(r"[0-9]{2,3}\.\d{4}", fields[8]) and
                    10 <= float(fields[8]) <= 100, "Invalid continuous score")
    require(count, "Empty table")
    blockers = []
    if not date_key or not id_key:
        blockers.append("No date and security key")
    if id_key != "security_id":
        blockers.append("No stable security ID")
    if not {"accession", "accepted_at", "filing_date"} <= columns:
        blockers.append("Filing lineage incomplete")
    if not {"delisting_date", "recovery"} <= columns:
        blockers.append("Exit evidence incomplete")
    if duplicates or missing or late:
        blockers.append("Duplicate, missing or late data")
    pinned = digest(raw) == CSV_HASH
    if not pinned:
        blockers.append("Unverified data rights")
    return dict(kind="file", sha256=digest(raw), rows=count, identifiers=len(symbols),
                dates=len(dates), start=min(dates, default=None), end=max(dates, default=None),
                duplicates=duplicates, missing=missing, filingsAfterDate=late if date_key and "filing_date" in columns else None,
                license="CC BY 4.0" if pinned else "Unknown", blockers=blockers,
                state="RESEARCH ONLY" if pinned else "QUARANTINE", tradeEligible=False)


def attrition(raw):
    """Retrospective diagnostics only. Keep the starting denominator through every gap."""
    by_date = {}
    for day, symbol, *_ in list(csv.reader(io.StringIO(raw.decode("ascii"))))[1:]:
        members = by_date.setdefault(day, set())
        require(symbol not in members, "Duplicate cohort entry")
        members.add(symbol)
    end = by_date[max(by_date)]
    future, recurring, result = set(), set(), {}
    for day in sorted(by_date, reverse=True):
        members = by_date[day]
        result[day] = dict(original=len(members), absentAtEnd=len(members - end),
                           presentAtEnd=len(members & end), gapThenReturn=len(members & recurring),
                           ranking="DENY")
        recurring.update(future - members)
        future.update(members)
    return result


# Dashboard data key: module and the function that verifies and returns its evidence.
STUDIES = {
    "allocation": ("allocation", "release"),
    "assetQuality": ("asset_quality", "release"),
    "bankruptcy": ("bankruptcy", "release"),
    "chronology": ("chronology", "release"),
    "coverage": ("coverage_lab", "release"),
    "creditStudy": ("credit_study", "release"),
    "distressStudy": ("distress", "release"),
    "economic": ("economic", "release"),
    "filingReview": ("filing_review", "receipts"),
    "financing": ("financing", "release"),
    "ghost": ("ghost", "release"),
    "liquidity": ("liquidity", "release"),
    "macro": ("macro", "release"),
    "payroll": ("payroll", "release"),
    "physical": ("physical", "release"),
    "policy": ("policy", "release"),
    "population": ("population", "release"),
    "preservation": ("preservation", "release"),
    "proof": ("accounting", "release"),
    "quarterly": ("quarterly", "timeline"),
    "reconstruction": ("reconstruct", "release"),
    "recovery": ("recovery", "dashboard"),
    "returnStudy": ("return_study", "release"),
    "rollover": ("rollover", "release"),
    "statement16": ("statement16", "release"),
    "surveillance": ("surveillance", "release"),
    "timing": ("timing", "release"),
    "trajectory": ("trajectory", "release"),
    "xray": ("xray", "release"),
}


def load_studies():
    """Return verified studies, and an error type for each one that failed its checks.

    A failed study is withheld, never shown partly or unverified."""
    data, unavailable = {}, {}
    for key, (module, function) in STUDIES.items():
        try:
            data[key] = getattr(import_module(module), function)()
        except Exception as exc:
            unavailable[key] = type(exc).__name__
    return data, unavailable


def bundle():
    """Return the dashboard script. Tests, previews and --verify need every study."""
    script, unavailable = dashboard()
    require(not unavailable, "Studies unavailable: " + ", ".join(sorted(unavailable)))
    return script


@lru_cache(maxsize=1)
def dashboard():
    """Return the dashboard script and the studies it had to leave out."""
    compressed = (ROOT / "sample_2018_2023_scores.csv.gz").read_bytes()
    terms = (ROOT / "DATA_LICENSE.md").read_bytes().replace(b"\r\n", b"\n")
    require(digest(compressed) == GZ_HASH and digest(terms) == LICENSE_HASH, "EquitAI release changed")
    raw = gzip.decompress(compressed)
    require(digest(raw) == CSV_HASH, "EquitAI content mismatch")
    audit = audit_csv(raw)
    require((audit["rows"], audit["identifiers"], audit["dates"], audit["duplicates"],
             audit["missing"]) == (68420, 1234, 72, 0, 0), "EquitAI coverage mismatch")
    reviews = (ROOT / "reviews.json").read_bytes()
    require(digest(reviews) == "5914b68c8ef16822a6371f5076fef365e4297fc5b37da4da5fb6f0acd6f08ba8",
            "Review evidence changed")
    evidence = json.loads(reviews)
    last = {}
    for line in raw.decode("ascii").splitlines()[1:]:
        day, symbol, _ = line.split(",", 2)
        last[symbol] = max(day, last.get(symbol, ""))
    audit["absentAtEnd"] = sum(day < audit["end"] for day in last.values())
    audit["cohorts"] = attrition(raw)
    audit["exitChecks"] = [
        dict(symbol=x["symbol"], lastScore=last[x["symbol"]], overlap=last[x["symbol"]] >= x["flag"],
             removal=x["removal"], suspended=x["suspended"], source=x["url"]) for x in evidence["exits"]]
    audit["filingSpotChecks"] = len(evidence["filings"])
    audit["linkedScoreRows"] = 0
    data, unavailable = load_studies()
    data.update(unavailable=unavailable,
                closeReview=settlements.close_review(), settlementSha256=settlements.PIN,
                otcReview=settlements.otc_review(), settlements=settlements.dashboard(), comparison=settlements.comparison(), earlier=terminal.catalog(True),
                terminal=terminal.catalog(), windows=daily_windows.release(), clovis=daily_windows.clovis_review(),
                vintages=release(), audit=audit, csv=raw.decode("ascii"), reviews=evidence,
                cpi=cpi_dashboard(),
                attribution="EquitAI Research (2026) · DOI 10.5281/zenodo.24654613 · CC BY 4.0",
                source="https://github.com/equitai/point-in-time-quant-benchmark",
                licenseUrl="https://creativecommons.org/licenses/by/4.0/")
    script = ("globalThis.EquitAI=" + canonical(data).replace("<", "\\u003c") + ";").encode()
    return script, unavailable


def cpi_dashboard():
    """A changed public receipt disables only the CPI lab."""
    try:
        import cpi_lab
        return cpi_lab.release()
    except (ImportError, OSError, ValueError, KeyError, TypeError, IndexError):
        return None


def candidates(provider, raw, now):
    payload = json.loads(raw)
    rows = payload if provider == "HF" else payload["items"]
    require(isinstance(rows, list), "Incorrect catalog response")
    found = {}
    for row in rows[:20]:
        if provider == "HF":
            name, updated = row["id"], row.get("lastModified")
            declared = (row.get("cardData") or {}).get("license")
            restricted = bool(row.get("gated") or row.get("private") or row.get("disabled"))
        else:
            name, updated = row["full_name"], row.get("pushed_at")
            declared = (row.get("license") or {}).get("spdx_id")
            restricted = bool(row.get("private") or row.get("archived") or row.get("disabled"))
        require(isinstance(name, str) and re.fullmatch(NAME, name), "Bad source ID")
        if isinstance(declared, list):
            declared = ", ".join(str(d) for d in declared)
        known = isinstance(declared, str) and declared.lower() in {
            "mit", "apache-2.0", "cc-by-4.0", "cc0-1.0", "bsd-3-clause", "odc-by"}
        age = (now - instant(updated)).days if updated else None
        state = "INVESTIGATE" if known and not restricted and age is not None and 0 <= age <= 365 else "HOLD"
        found[name] = dict(provider=provider, name=name, license=str(declared or "Unknown")[:90],
                           scope="dataset metadata" if provider == "HF" else "code only",
                           modified=updated, age=age, restricted=restricted, state=state, tradeEligible=False)
    return sorted(found.values(), key=lambda x: (x["state"] != "INVESTIGATE", x["name"]))


def search(query):
    require(re.fullmatch(r"[a-zA-Z0-9 ._-]{2,72}", query) and query.strip(), "Enter public search terms")
    queries = {"HF": HF + "?" + urlencode(dict(search=query, limit=20, full="true")),
               "GH": GH + "?" + urlencode(dict(q=query, per_page=20))}
    results, sources = [], {}
    for provider, url in queries.items():
        try:
            req = Request(url, headers={"User-Agent": "OracleResearch/1", "Accept": "application/json"})
            with build_opener(RefuseRedirect()).open(req, timeout=20) as r:
                require(r.geturl() == url and r.status == 200, "Unexpected response")
                raw = r.read(LIMIT + 1)
            require(len(raw) <= LIMIT, "Oversized metadata")
            batch = candidates(provider, raw, datetime.now(timezone.utc))
            sources[provider] = dict(sha256=digest(raw), count=len(batch))
            results.extend(batch)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            sources[provider] = dict(error="Unavailable or invalid metadata")
    return dict(kind="search", query=query, sources=sources, results=results, tradeEligible=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--search", help="Send these public keywords to Hugging Face and GitHub")
    group.add_argument("--inspect", type=Path, help="Audit a local CSV offline")
    group.add_argument("--verify", action="store_true", help="Verify the bundled archive offline")
    parser.add_argument("--out", type=Path, help="New local JSON receipt")
    args = parser.parse_args()
    if args.verify:
        report = json.loads(bundle()[len("globalThis.EquitAI="):-1])["audit"]
    elif args.inspect:
        with args.inspect.open("rb") as f:
            report = audit_csv(f.read(LIMIT + 1))
    else:
        report = search(args.search)
    receipt = dict(schema="oracle-discovery-1", checked=datetime.now(timezone.utc).isoformat(),
                   report=report, sha256=digest(canonical(report).encode()))
    if args.out:
        with args.out.open("x", encoding="utf-8") as out:
            out.write(canonical(receipt))
    print(canonical(receipt))


if __name__ == "__main__":
    main()
