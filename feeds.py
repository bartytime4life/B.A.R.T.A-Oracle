"""Operator-triggered U.S. Treasury nominal CMT ingest. No orders or credentials."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
from urllib import request
from xml.etree import ElementTree as ET

BASE = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
SERIES = "daily_treasury_yield_curve"
TENORS = ["1M", "1.5M", "2M", "3M", "4M", "6M", "1Y", "2Y", "3Y", "5Y", "7Y", "10Y", "20Y", "30Y"]
FIELDS = ["BC_" + key[:-1].replace(".", "_") + ("MONTH" if key.endswith("M") else "YEAR") for key in TENORS]
ATOM = "{http://www.w3.org/2005/Atom}"
DATA = "{http://schemas.microsoft.com/ado/2007/08/dataservices}"
META = "{http://schemas.microsoft.com/ado/2007/08/dataservices/metadata}"
MAX_BYTES = 1_000_000
APP = Path(__file__).resolve().parent / "web" / "treasury.js"
PREFIX = "globalThis.Treasury = "
# Digest of the original 246 rows after converting yields to floats.
BASE_DIGEST = "b98ec5d44201df896c8975cbcd6b9980718bd9ae91e7b01b4a7e586f28b30608"


def canonical(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def feed_url(month: str, today: date) -> str:
    if not re.fullmatch(r"[0-9]{4}(0[1-9]|1[012])", month):
        raise ValueError("Choose YYYYMM")
    if not "202503" <= month <= today.strftime("%Y%m"):
        raise ValueError("Choose March 2025 or later, through this month")
    return f"{BASE}pages/xml?data={SERIES}&field_tdr_date_value_month={month}"


def validated(row: dict, today: date) -> dict:
    if type(row) is not dict or set(row) != {"date", "values"}:
        raise ValueError("Unexpected record structure")
    day = date.fromisoformat(row["date"])
    if day.isoformat() != row["date"] or day.weekday() > 4 or day > today:
        raise ValueError("Invalid observation date")
    values = row["values"]
    if type(values) is not list or len(values) != len(TENORS):
        raise ValueError("Missing maturities")
    # Broad plausibility gates for this nominal series. Never clip or impute.
    if any(type(v) not in (float, int) or not 0 <= v <= 30 or
           not math.isfinite(v) or v != round(v, 2) for v in values):
        raise ValueError("Invalid rate in percentage points")
    return {"date": day.isoformat(), "values": [float(v) for v in values]}


def parse_month(raw: bytes, month: str, today: date, empty: bool = False) -> list[dict]:
    """Accept only the post-February-2025 nominal schema. No forward fills."""
    feed_url(month, today)
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("Empty or oversized feed")
    source = raw.decode("utf-8-sig")
    if "<!" in source or "\0" in source:
        raise ValueError("Unexpected XML declaration")
    root = ET.fromstring(source)
    entries = root.findall(ATOM + "entry")
    if root.tag != ATOM + "feed" or not (not empty) <= len(entries) <= 23:
        raise ValueError("Expected a nonempty monthly Atom feed")
    rows = []
    for item in entries:
        props = item.findall(f"{ATOM}content/{META}properties")
        if len(props) != 1:
            raise ValueError("Expected one properties element per entry")

        def value(name: str) -> str:
            matches = props[0].findall(DATA + name)
            if (len(matches) != 1 or len(matches[0]) or
                    matches[0].get(META + "null") in ("true", "1") or not matches[0].text):
                raise ValueError(f"Absent, repeated or malformed field {name}")
            return matches[0].text.strip()

        stamp = value("NEW_DATE")
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T00:00:00(?:\.0+)?Z?)?", stamp):
            raise ValueError("Expected an observation date")
        day = stamp[:10]
        if day.replace("-", "")[:6] != month:
            raise ValueError("Wrong month")
        values = []
        for field in FIELDS:
            token = value(field)
            if not re.fullmatch(r"[0-9]{1,2}(?:\.[0-9]{1,2}0*)?", token):
                raise ValueError(f"Unexpected rate format in {field}")
            values.append(float(token))
        rows.append(validated({"date": day, "values": values}, today))
    rows.sort(key=lambda r: r["date"])
    if len(set(r["date"] for r in rows)) != len(rows):
        raise ValueError("Duplicate date")
    return rows


def table(rows: list[dict]) -> dict:
    year = rows[-1]["date"][:4]
    return {"url": f"{BASE}TextView?field_tdr_date_value={year}&type={SERIES}",
            "asOf": rows[-1]["date"], "tenors": TENORS, "rows": rows}


def read_snapshot(path: Path, today: date) -> list[dict]:
    text = path.read_text(encoding="utf-8").strip()
    if not (text.startswith(PREFIX) and text.endswith(";")):
        raise ValueError("Invalid snapshot wrapper")
    doc = json.loads(text[len(PREFIX):-1])
    rows = [validated(row, today) for row in doc["rows"]]
    days = [row["date"] for row in rows]
    if (sha(canonical(rows[:246])) != BASE_DIGEST or days != sorted(set(days))
            or doc != table(rows)):
        raise ValueError("Unexpected snapshot. Restore or review manually")
    return rows


def merge(old: list[dict], incoming: list[dict]) -> list[dict]:
    """Refuse backfills, omitted history and changed vintages. Require month order."""
    last = old[-1]["date"]
    target = incoming[0]["date"][:7]
    a, b = (date.fromisoformat(s) for s in (last, incoming[0]["date"]))
    if (b.year - a.year) * 12 + b.month - a.month not in (0, 1):
        raise ValueError("Choose the latest installed month or its successor")
    known = [r for r in old if r["date"].startswith(target)]
    if known != [r for r in incoming if r["date"] <= last]:
        raise ValueError("History changed or missing. Retain both versions for review")
    return old + [r for r in incoming if r["date"] > last]


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Unexpected redirect from Treasury")


def fetch(month: str, today: date) -> bytes:
    url = feed_url(month, today)
    query = request.Request(url, headers={"Accept": "application/atom+xml, application/xml",
                                          "User-Agent": "OracleLocalResearch/1.0"})
    with request.build_opener(NoRedirect()).open(query, timeout=20) as response:
        if response.status != 200 or response.geturl() != url:
            raise ValueError("Unexpected Treasury response")
        return response.read(MAX_BYTES + 1)


def install(path: Path, rows: list[dict], today: date) -> int:
    """Run only with the local app stopped. Keep prior snapshot if validation fails."""
    before = path.read_bytes()
    old = read_snapshot(path, today)
    combined = merge(old, rows)
    if combined == old:
        return 0
    body = PREFIX + json.dumps(table(combined), separators=(",", ":"), allow_nan=False) + ";\n"
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        candidate = Path(tmp) / "staged.js"
        candidate.write_text(body, encoding="utf-8")
        if read_snapshot(candidate, today) != combined or path.read_bytes() != before:
            raise ValueError("Concurrent update or failed validation")
        os.replace(candidate, path)
    return len(combined) - len(old)


def ingest(month: str, archive: Path, local: Path | None = None,
           publish: bool = False, app: Path = APP) -> dict:
    if local is not None and publish:
        raise ValueError("Local XML has unverified origin. Archive only")
    start = datetime.now(timezone.utc)
    url = feed_url(month, start.date())
    if local is None:
        raw = fetch(month, start.date())
    else:
        with local.open("rb") as reader:
            raw = reader.read(MAX_BYTES + 1)
    now = datetime.now(timezone.utc)
    rows = parse_month(raw, month, now.date())
    normalized = canonical(table(rows))
    receipt = {"schema": 1, "provider": "U.S. Treasury" if local is None else "unverified local XML",
               "requestUrl": url if local is None else None, "retrievedAt": now.isoformat(),
               "month": month, "first": rows[0]["date"], "last": rows[-1]["date"],
               "rowCount": len(rows), "unit": "percent", "rawSha256": sha(raw),
               "normalizedSha256": sha(normalized), "originalReleaseTimes": None}
    archive.mkdir(parents=True, exist_ok=True)
    root = archive / f"{month}-{now.strftime('%Y%m%dT%H%M%S%fZ')}-{sha(raw)[:12]}"
    root.mkdir(mode=0o700)
    (root / "raw.xml").write_bytes(raw)
    (root / "normalized.json").write_bytes(normalized)
    (root / "receipt.json").write_bytes(canonical(receipt))
    added = install(app, rows, now.date()) if publish else 0
    return {"archive": str(root), "rowsAddedToDashboard": added, **receipt}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("month", help="YYYYMM, from 202503 onward")
    parser.add_argument("--archive", type=Path, required=True, help="Private location outside app folder")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--from-xml", type=Path, help="Validate local XML offline and archive only")
    group.add_argument("--install", action="store_true", help="Append new observations to local dashboard")
    args = parser.parse_args()
    try:
        result = ingest(args.month, args.archive, args.from_xml, args.install)
    except (OSError, ValueError, ET.ParseError, KeyError, TypeError) as exc:
        parser.error(f"{exc}. Dashboard unchanged.")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
