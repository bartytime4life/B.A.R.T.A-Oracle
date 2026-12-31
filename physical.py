"""Small, offline economic research panel. No orders or network activity on import."""
from contextlib import closing
import argparse
import calendar
import csv
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import html
import json
from pathlib import Path
import re
import sqlite3
import time
from urllib.request import Request, build_opener

from filings import RefuseRedirect

EVIDENCE = Path(__file__).resolve().parent / "evidence" / "physical.json"
PIN = "7a5ebc83a08b77a386cb193a666c771a4d8287b9f6d71f81042b1c15c7e1447f"
COMPANIES = {
    "ODFL": ("0000878927", "Old Dominion Freight Line", "90849", "OLD DOMINION FREIGHT LINE INC",
             "Owned tractors · company", "PaymentsToAcquireProductiveAssets"),
    "JBHT": ("0000728535", "J.B. Hunt Transport Services", "80806", "J B HUNT TRANSPORT INC",
             "Owned tractors · intermodal only", "PaymentsToAcquirePropertyPlantAndEquipment"),
}
# Carriers the fleet reader follows: SEC company ID, company, USDOT number, accepted registry names,
# scope and the company's own filing that names the legal entity. Registry pages and company sources
# were compared on 2026-12-28. The two above also feed the pinned study, so they stay required.
SEC_FILES = "https://www.sec.gov/Archives/edgar/data/"
CARRIERS = {symbol: (cik, name, dot, (carrier,), scope, "") for symbol, cik, name, dot, carrier, scope in (
    ("ODFL", *COMPANIES["ODFL"][:4], "Whole company"),
    ("JBHT", *COMPANIES["JBHT"][:4], "Main operating subsidiary, not every J.B. Hunt entity"))} | {
    "WERN": ("0000793074", "Werner Enterprises", "53467", ("WERNER ENTERPRISES INC",),
             "Parent's own number. Acquired carriers such as FirstFleet can have others",
             "https://s1.q4cdn.com/812671447/files/Annual_Report/2025/2025-Werner-Annual-Report.pdf"),
    "SNDR": ("0001692063", "Schneider National", "264184", ("SCHNEIDER NATIONAL CARRIERS INC",),
             "Main carrier only. Other Schneider carriers have their own legal entities",
             SEC_FILES + "1692063/000169206326000013/a2025q34x21110k.htm"),
    "SAIA": ("0001177702", "Saia", "29124", ("SAIA MOTOR FREIGHT LINE LLC",),
             "Main operating subsidiary", SEC_FILES + "1177702/000095017025025702/saia-20241231.htm"),
    "ARCB": ("0000894405", "ArcBest", "82866", ("ABF FREIGHT SYSTEM INC",),
             "ABF Freight only, without Panther", SEC_FILES + "894405/000155837024001622/arcb-20231231xex21.htm"),
    "MRTN": ("0000799167", "Marten Transport", "74432", ("MARTEN TRANSPORT LTD",),
             "Parent's own number", "https://www.marten.com/wp-content/uploads/2026/02/2025-Form-10-K.pdf"),
    "XPO": ("0001166003", "XPO", "241829", ("XPO LOGISTICS FREIGHT INC",),
            "North American freight subsidiary only", SEC_FILES + "1166003/0001166003-26-000016-index.html"),
    "HTLD": ("0000799233", "Heartland Express", "134697", ("HEARTLAND EXPRESS INC OF IOWA",),
             "Heartland's own fleet only, without Millis, Smith or CFI",
             SEC_FILES + "799233/000079923325000008/exhibit212024.htm"),
    "KNX": ("0001492691", "Knight-Swift", "54283",
            ("SWIFT TRANSPORTATION CO OF ARIZONA LLC", "SWIFT TRANSPORTATION COMPANY OF ARIZONA LLC"),
            "Swift only, without Knight, U.S. Xpress or AAA Cooper",
            SEC_FILES + "1492691/000149269124000015/knx-ex21112312023.htm"),
}
TRADE = {"Canada": "1220", "Mexico": "2010", "China": "5700"}
YEARS = range(2018, 2026)
AWARDS = "https://api.usaspending.gov/api/v2/search/spending_over_time/"
FILTER = {"group": "fiscal_year", "filters": {
    "time_period": [{"start_date": "2018-10-01", "end_date": "2025-09-30"}],
    "award_type_codes": list("ABCD"), "naics_codes": {"require": ["4841", "4842"]}}}
FMCSA = "https://data.transportation.gov/Trucking-and-Motorcoaches/Company-Census-File/az4n-8mr2"
FIELDS = {"legal_name": "legal name", "status_code": "status", "mcs150_date": "form date",
          "power_units": "truck count", "total_drivers": "driver count"}
REVENUE = "RevenueFromContractWithCustomerIncludingAssessedTax"
LIMIT = 12_000_000


class Rejected(ValueError):
    """A failed check, described in fixed words. Never quotes the reply."""


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check(ok, reason):
    if not ok:
        raise Rejected(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def release():
    raw = EVIDENCE.read_bytes()
    require(digest(raw) == PIN, "Physical evidence changed. Review before promotion.")
    return dict(json.loads(raw), sha256=PIN)


def amount(facts, tag, year, accession):
    rows = facts[tag]["units"]["USD"]
    matches = [r["val"] for r in rows if r["accn"] == accession and r["form"] == "10-K"
               and r.get("start") == f"{year}-01-01" and r["end"] == f"{year}-12-31"]
    require(len(matches) == 1 and type(matches[0]) is int and abs(matches[0]) < 2**53,
            f"Ambiguous or missing {tag} in {accession}")
    return matches[0]


def fleet(raw, symbol, year):
    text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw.decode("utf-8", "replace"))).split())
    patterns = {
        "ODFL": rf"December 31, {year}\s*, we owned ([\d,]+) tractors",
        "JBHT": r"JBI also manage[sd] a fleet of ([\d,]+) company-owned tractors",
    }
    matches = re.findall(patterns[symbol], text)
    require(len(matches) == 1, f"Review tractor language for {symbol} {year}")
    units = int(matches[0].replace(",", ""))
    require(0 < units < 1000000, "Invalid unit count")
    return units


def statements(symbol, read):
    cik, name, dot, carrier, scope, capex = COMPANIES[symbol]
    base = "https://data.sec.gov/"
    sub = json.loads(read(symbol + ".sub", base + "submissions/CIK" + cik + ".json"))
    doc = json.loads(read(symbol + ".facts", base + "api/xbrl/companyfacts/CIK" + cik + ".json"))
    require(int(sub["cik"]) == int(doc["cik"]) == int(cik) and symbol in sub["tickers"], "CIK mismatch")
    f = sub["filings"]["recent"]
    result = []
    for y in YEARS:
        indices = [i for i, form in enumerate(f["form"]) if form == "10-K" and f["reportDate"][i] == f"{y}-12-31"]
        require(len(indices) == 1, f"Review 10-K vintage for {symbol} {y}")
        i = indices[0]
        accession, filename = f["accessionNumber"][i], f["primaryDocument"][i]
        require(re.fullmatch(r"\d{10}-\d\d-\d{6}", accession) and
                re.fullmatch(r"[\w.-]+[.]html?", filename), "Bad EDGAR document")
        accepted = f["acceptanceDateTime"][i]
        require(accepted.endswith("Z") and datetime.fromisoformat(accepted).year == y+1, "Check filing time")
        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{filename}"
        key = f"{symbol}.{y}"
        units = fleet(read(key, url), symbol, y)
        revenue, income, capital, cash = [amount(doc["facts"]["us-gaap"], tag, y, accession)
            for tag in (REVENUE, "OperatingIncomeLoss", capex, "NetCashProvidedByUsedInOperatingActivities")]
        require(revenue > 0 and capital >= 0, "Bad statement amounts")
        result.append(dict(year=y, units=units, revenue=revenue, income=income, capital=capital,
                           cash=cash, accepted=accepted, filed=f["filingDate"][i], accession=accession, key=key))
    return dict(name=name, cik=cik, dot=dot, carrier=carrier, scope=scope, capitalTag=capex, rows=result)


def trade(raw, country):
    text = raw.decode("latin1")
    require(f"U.S. trade in goods with {country}" in text and "not seasonally adjusted" in text
            and "millions of U.S. dollars" in text, "Census scope changed")
    months = {m: i for i, m in enumerate(calendar.month_name) if i}
    rows = {}
    for chunk in re.split(r"</tr>", text, flags=re.I):
        cells = re.findall(r"<td\b[^>]*>([^<]*)</td>", chunk, re.I)
        if not cells:
            continue
        key = cells[0].split()
        if len(key) != 2 or key[0] not in months or not key[1].isdigit() or int(key[1]) not in YEARS:
            continue
        period = f"{key[1]}-{months[key[0]]:02}"
        require(len(cells) == 4 and period not in rows, "Census duplicate or schema change")
        ex, im, bal = [Decimal(c.strip().replace(",", "")) for c in cells[1:]]
        require(min(ex, im) >= 0 and abs(ex - im - bal) <= Decimal("0.11"), "Trade balance mismatch")
        rows[period] = [int(ex * 1000000), int(im * 1000000)]
    require(len(rows) == len(YEARS)*12, "Missing trade months")
    return rows


def procurement(raw):
    doc = json.loads(raw, parse_float=Decimal)
    require(doc["group"] == "fiscal_year", "Unexpected period")
    rows = {}
    for item in doc["results"]:
        fy = item["time_period"]["fiscal_year"]
        value = Decimal(item["Contract_Obligations"])
        require(fy not in rows and value == item["aggregated_amount"] and value.is_finite()
                and value*100 == int(value*100), "Check contract filters")
        rows[fy] = int(value*100)
    require(set(rows) == set(map(str, range(2019, 2026))), "Incomplete contract years")
    return rows


def compile_panel(folder, contact=None):
    sources = {}
    def read(key, url):
        path = folder/key
        if not path.exists() and contact:
            time.sleep(.5)
            body = canonical(FILTER).encode() if url == AWARDS else None
            headers = {"User-Agent": "Oracle research" + (" " + contact if url.startswith(("https://www.sec.gov/", "https://data.sec.gov/")) else ""), "Accept-Encoding": "identity"}
            if body:
                headers["Content-Type"] = "application/json"
            request = Request(url, data=body, headers=headers)
            with build_opener(RefuseRedirect()).open(request, timeout=45) as f:
                raw = f.read(LIMIT+1)
            require(0 < len(raw) <= LIMIT, "Source size outside limits")
            with path.open("xb") as out:
                out.write(raw)
        require(0 < path.stat().st_size <= LIMIT, "Source size outside limits")
        raw = path.read_bytes()
        sources[key] = dict(url=url, sha256=digest(raw))
        return raw
    companies = {k: statements(k, read) for k in COMPANIES}
    imports = {c: trade(read(c, f"https://www.census.gov/foreign-trade/balance/c{code}.html"), c)
               for c, code in TRADE.items()}
    contracts = procurement(read("contracts", AWARDS))
    return dict(companies=companies, trade=imports, contracts=contracts, sources=sources,
                awardFilter=FILTER, revenueTag=REVENUE)


def form_date(value):
    """Year first only: 20250707, 20250707 1200, or 2025-07-07 with an optional time.

    The registry sends text and its layout can change. A refused date reports its shape
    (9 for a digit, A for a letter), never the value.
    """
    text = value.strip()
    match = re.fullmatch(r"([0-9]{4})([0-9]{2})([0-9]{2})(?:\s+[0-9]{3,4})?", text) or re.fullmatch(
        r"([0-9]{4})-([0-9]{2})-([0-9]{2})(?:[T ][0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,6})?)?)?", text)
    try:
        check(match, "")
        return date(*map(int, match.groups()))
    except ValueError:
        shape = "".join("9" if c.isdigit() else "A" if c.isalpha() else c if c in "-/:. " else "?" for c in text[:24])
        raise Rejected("form date is unreadable, shaped like "+(shape or "blank")) from None


def _carrier(row, symbol, observed):
    normalize = lambda x: re.sub("[^A-Z0-9]", "", x.upper())
    for field, name in FIELDS.items():
        value = row.get(field)
        check(value is not None and value != "", name+" is missing")
        check(isinstance(value, str), name+" is not text")
    check(normalize(row["legal_name"]) in map(normalize, CARRIERS[symbol][3]), "legal name differs")
    check(row["status_code"] == "A", "status is not active")
    form = form_date(row["mcs150_date"])
    check(form <= observed, "form date is in the future")
    counts = [row[x].strip() for x in ("power_units", "total_drivers")]
    for name, count in zip(("truck count", "driver count"), counts):
        check(re.fullmatch("[0-9]{1,7}", count), name+" is not a number")
    return dict(dot=CARRIERS[symbol][2], form=form.isoformat(), units=int(counts[0]), drivers=int(counts[1]))


def snapshot(rows, observed):
    """Read only the reviewed carriers. Never retain contact fields.

    A problem holds only that carrier for the day, with the reason in fixed words.
    A reply without any valid carrier is rejected.
    """
    numbers = {spec[2]: symbol for symbol, spec in CARRIERS.items()}
    results, held = {}, {}
    for row in rows:
        symbol = numbers.get(str(row["dot_number"]).strip())
        if not symbol:
            continue
        try:
            check(symbol not in results and symbol not in held, "listed twice")
            results[symbol] = _carrier(row, symbol, observed)
        except Rejected as exc:
            results.pop(symbol, None)
            held[symbol] = str(exc)
    held = {symbol: held.get(symbol, "not in the reply") for symbol in sorted(CARRIERS.keys() - results.keys())}
    if not results:
        causes = sorted(set(held.values()))
        raise Rejected("No valid carrier: "+(causes[0] if len(causes) == 1 else "; ".join(f"{k} {v}" for k, v in held.items())))
    return results, held


def archive_fleet(folder, filename, observed):
    require(observed <= datetime.now(timezone.utc).date(), "Future observation")
    # Hash the exact byte stream parsed, even for a national file.
    h = hashlib.sha256()
    with filename.open("rb") as f:
        def lines():
            for line in f:
                h.update(line)
                yield line.decode("utf-8-sig")
        reader = csv.DictReader(lines(), strict=True)
        reader.fieldnames = [k.strip().lower() for k in reader.fieldnames]
        require(len(set(reader.fieldnames)) == len(reader.fieldnames), "Duplicate columns")
        data, held = snapshot(reader, observed)
    return save_fleet(folder, observed, h.hexdigest(), data, held)


def save_fleet(folder, observed, sha, data, held=(), **extra):
    check(observed <= datetime.now(timezone.utc).date(), "Future observation")
    with closing(sqlite3.connect(folder/"fleet.sqlite3")) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS census(day TEXT PRIMARY KEY, body TEXT NOT NULL, received TEXT NOT NULL)")
        db.execute("BEGIN IMMEDIATE")
        latest = db.execute("SELECT day,body FROM census ORDER BY day DESC LIMIT 1").fetchone()
        # A held carrier can be missing for some days, so compare each with its own last record.
        previous = {}
        for (body,) in db.execute("SELECT body FROM census WHERE day<? ORDER BY day DESC", (observed.isoformat(),)):
            last = json.loads(body)
            for symbol in data.keys() & last["carriers"].keys() - previous.keys():
                previous[symbol] = last["carriers"][symbol], last.get("published")
            if data.keys() <= previous.keys():
                break
        problems = {}
        for symbol, (before, published) in previous.items():
            if data[symbol]["form"] < before["form"]:
                problems[symbol] = "form date is older than before"
            elif published and published == extra.get("published") and data[symbol] != before:
                problems[symbol] = "values changed within one release"
        data = {symbol: row for symbol, row in data.items() if symbol not in problems}
        check(data, "No valid carrier: "+"; ".join(f"{k} {v}" for k, v in sorted(problems.items())))
        reasons = {**(held if isinstance(held, dict) else {}), **problems}
        receipt = dict(source=FMCSA, observed=observed.isoformat(), sha256=sha, carriers=data,
                       held=sorted({*held, *problems}), **extra)
        if reasons:
            receipt["reasons"] = reasons
        encoded = canonical(receipt)
        if latest and encoded == latest[1]:
            return dict(receipt, repeated=True)
        check(not latest or observed.isoformat() > latest[0], "Older or revised snapshot needs manual review")
        changes = {}
        if latest:
            last = json.loads(latest[1])
            if "published" in extra and "published" in last:
                check(extra["published"] >= last["published"], "Publication regressed")
            for symbol, row in data.items():
                if symbol not in previous:
                    continue  # A new carrier starts with no history
                before = previous[symbol][0]
                changes[symbol] = dict(powerUnits=row["units"]-before["units"],
                                       drivers=row["drivers"]-before["drivers"],
                                       sameForm=row["form"] == before["form"])
        db.execute("INSERT INTO census VALUES(?,?,?)", (observed.isoformat(), encoded,
                   datetime.now(timezone.utc).isoformat()))
        return dict(receipt, prior=latest[0] if latest else None, changes=changes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Explicit storage folder on your data volume")
    parser.add_argument("--contact", help="SEC contact email for an explicit public source refresh")
    parser.add_argument("--census", type=Path, help="Authorized FMCSA Company Census CSV")
    parser.add_argument("--observed", type=date.fromisoformat)
    args = parser.parse_args()
    require(not (args.census and args.contact) and bool(args.observed) == bool(args.census),
            "Use --census with --observed only")
    if args.contact:
        require(args.contact.isascii() and re.fullmatch(r"[^\s@]+@[^\s@]+", args.contact), "SEC contact required")
        args.directory.mkdir(parents=True, exist_ok=False)
    if args.census:
        args.directory.mkdir(parents=True, exist_ok=True)
        print(canonical(archive_fleet(args.directory, args.census, args.observed)))
    else:
        candidate = compile_panel(args.directory, args.contact)
        original = release()
        # Manual SAFER observations and reviewed relationships are not API fields.
        for carrier in original["companies"].values():
            del carrier["snapshot"], carrier["relation"]
        if args.contact:
            with (args.directory/"candidate.json").open("x", encoding="ascii") as f:
                f.write(canonical(dict(candidate, retrieved=datetime.now(timezone.utc).isoformat())))
        changed = [k for k, v in candidate["sources"].items() if original["sources"].get(k) != v]
        print(canonical(dict(changed=changed, tradeEligible=False, panelSha256=digest(canonical(candidate).encode()))))
        require(all(original[k] == v for k, v in candidate.items()), "Hold for revision review")


if __name__ == "__main__":
    main()
