"""Index a single SEC submissions snapshot locally. Explicit network opt-in only."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from urllib import request

UTC = timezone.utc
FORMS = {"10-K", "10-K/A", "10-Q", "10-Q/A", "8-K", "8-K/A"}
COLUMNS = ("form", "accessionNumber", "filingDate", "reportDate", "acceptanceDateTime", "primaryDocument")
MAX_BYTES = 12 * 1024 * 1024
AGENT = "ORACLE_SEC_USER_AGENT"
SEC = "https://data.sec.gov/submissions/"
ARCHIVE = "https://www.sec.gov/Archives/edgar/data/"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def encode(data: dict) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def decode(raw: bytes) -> dict:
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("Empty or oversized submissions file")

    def unique(pairs: list[tuple]) -> dict:
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError("Duplicate JSON key")
            result[k] = v
        return result

    def invalid(_: str):
        raise ValueError("Invalid JSON constant")

    obj = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique, parse_constant=invalid)
    if type(obj) is not dict:
        raise ValueError("Expected a submissions object")
    return obj


def cik10(value: int | str) -> str:
    if type(value) not in (str, int) or not re.fullmatch(r"[0-9]{1,10}", str(value)) or int(value) == 0:
        raise ValueError("Expected a positive CIK of at most ten digits")
    return str(value).zfill(10)


def instant(value: str) -> datetime:
    if (type(value) is not str or
            not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
                             r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:0[0-9]|1[0-4]):[0-5][0-9])", value)
            or value.endswith("-00:00")):
        raise ValueError("Timestamp must have an explicit timezone")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def stamp(moment: datetime) -> str:
    if moment.utcoffset() is None:
        raise ValueError("Naive timestamp")
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def calendar_day(text: str) -> date:
    if type(text) is not str or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        raise ValueError("Expected an ISO calendar date")
    return date.fromisoformat(text)


def endpoint(cik: str) -> str:
    return f"{SEC}CIK{cik10(cik)}.json"


class RefuseRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Unexpected SEC redirect")


def valid_contact(contact) -> bool:
    return (type(contact) is str and len(contact) <= 180 and re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9 ,.'()&_-]{1,99} [A-Za-z0-9._+%-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        contact) is not None)


def download(url: str, contact: str, *, limit: int = MAX_BYTES, accept: str = "application/json") -> bytes:
    """One GET with a declared contact. The caller must not show the raised error."""
    if not url.startswith(("https://data.sec.gov/", "https://www.sec.gov/")) or not valid_contact(contact):
        raise ValueError("Set a valid SEC user agent locally")
    query = request.Request(url, headers={"User-Agent": contact, "Accept": accept,
                                           "Accept-Encoding": "identity"})
    with request.build_opener(RefuseRedirect()).open(query, timeout=25) as response:
        if response.geturl() != url or response.status != 200:
            raise ValueError
        return response.read(limit + 1)


def fetch(cik: str) -> bytes:
    """One direct request. Do not persist the declared contact or reveal transport errors."""
    url = endpoint(cik)
    contact = os.environ.get(AGENT, "")
    if not valid_contact(contact):
        raise ValueError("Set a valid SEC user agent locally")
    try:
        return download(url, contact)
    except Exception:
        raise ValueError("SEC request failed. No retry attempted") from None


def read_limited(path: Path) -> bytes:
    with path.open("rb") as reader:
        return reader.read(MAX_BYTES + 1)


def index(raw: bytes, cik: str, as_of: str, *, captured: str | None = None, forms=FORMS) -> tuple[dict, dict]:
    """Return distinct acceptance candidates and previously observed SEC records."""
    key = cik10(cik)
    cutoff = instant(as_of)
    observation = instant(captured) if captured is not None else None
    source = decode(raw)
    if cik10(source["cik"]) != key:
        raise ValueError("Snapshot CIK differs from requested issuer")
    recent = source["filings"]["recent"]
    if type(recent) is not dict or not all(type(recent.get(k)) is list for k in COLUMNS):
        raise ValueError("Missing submissions columns")
    count = len(recent["form"])
    if count > 50_000 or any(len(recent[k]) != count for k in COLUMNS):
        raise ValueError("Misaligned or oversized submissions arrays")
    seen, eligible = set(), []
    for values in zip(*(recent[k] for k in COLUMNS)):
        form, accession, filed, report, acceptance, document = values
        if type(form) is not str or not form:
            raise ValueError("Invalid filing form")
        if form not in forms:
            continue
        if (type(accession) is not str or not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", accession)
                or accession in seen):
            raise ValueError("Invalid or duplicate accession")
        seen.add(accession)
        accepted = instant(acceptance)
        filing_day = calendar_day(filed)
        period = None if report in ("", None) else calendar_day(report)
        if period is not None and period > filing_day:
            raise ValueError("Period follows filing")
        # Only XML ownership and exchange filings can use a single SEC stylesheet directory.
        if (form.split("/")[0] in {"3","4","5","25","25-NSE"} and isinstance(document,str)
                and re.fullmatch(r"xslF(?:345|25)X[0-9]{2}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,195}\.xml",document)):
            document=document.split("/")[1]
        elif (form.split("/")[0] == "13F-HR" and isinstance(document, str)
                and re.fullmatch(r"xslForm13F_X[0-9]{2}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,195}\.xml", document)):
            document = document.split("/")[1]
        if (type(document) is not str or (document and
                (not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,199}", document) or ".." in document))):
            raise ValueError("Invalid primary document name")
        if accepted > cutoff or filing_day > cutoff.date():
            continue
        # The accession's prefix can be a filing agent's CIK. Always use the requested issuer.
        root = f"{ARCHIVE}{int(key)}/{accession.replace('-', '')}/"
        eligible.append({
            "form": form, "amendment": form.endswith("/A"), "accession": accession,
            "periodEnd": period.isoformat() if period else None, "filingDate": filed,
            "acceptedRaw": acceptance, "acceptedUTC": stamp(accepted),
            "indexUrl": f"{root}{accession}-index.html",
            "primaryUrl": root + document if document else None,
            "publicAt": None,
        })
    eligible.sort(key=lambda r: (instant(r["acceptedUTC"]), r["accession"]))
    common = {"schema": 1, "cik": key, "asOf": stamp(cutoff), "scope": "filings.recent",
              "completeHistory": False, "forms": sorted(forms), "tradeEligible": False}
    candidates = {**common, "basis": "acceptance_only_unconfirmed", "rows": eligible}
    observed = observation is not None and observation <= cutoff
    replay = {**common, "basis": "direct_snapshot_observed_by_cutoff",
              "observedAt": stamp(observation) if observed else None, "rows": eligible if observed else []}
    return candidates, replay


def ingest(cik: str, as_of: str, archive: Path, *, local: Path | None = None,
           online: bool = False) -> dict:
    """No automatic fallback to a network source."""
    if (local is None) != online:
        raise ValueError("Select exactly one source")
    key = cik10(cik)
    cutoff = None if as_of == "capture" else stamp(instant(as_of))
    raw = fetch(key) if online else read_limited(local)
    now = datetime.now(UTC)
    captured = stamp(now)
    cutoff = cutoff or captured
    candidates, replay = index(raw, key, cutoff, captured=captured if online else None)
    items = {"submissions.json": raw, "candidates.json": encode(candidates), "observed.json": encode(replay)}
    receipt = {"schema": 1, "cik": key, "asOf": cutoff, "readAt": captured,
               "origin": "sec_https" if online else "unverified_local",
               "requestUrl": endpoint(key) if online else None,
               "sha256": {name: digest(body) for name, body in items.items()},
               "candidateCount": len(candidates["rows"]), "observedCount": len(replay["rows"])}
    archive.mkdir(parents=True, exist_ok=True)
    target = archive / f"sec-{key}-{now.strftime('%Y%m%dT%H%M%S%fZ')}-{digest(raw)[:12]}"
    target.mkdir(mode=0o700)
    for name, body in items.items():
        (target / name).write_bytes(body)
    # A completed archive always has a receipt written last.
    (target / "receipt.json").write_bytes(encode(receipt))
    return {"folder": target.name, "candidateCount": receipt["candidateCount"],
            "observedCount": receipt["observedCount"], "rawSha256": digest(raw)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cik", required=True, help="Issuer CIK with or without leading zeros")
    parser.add_argument("--as-of", required=True, help="Use capture or a timestamp with timezone, e.g. 2026-12-24T23:59:59Z")
    parser.add_argument("--archive", required=True, type=Path, help="Private archive outside the project")
    pick = parser.add_mutually_exclusive_group(required=True)
    pick.add_argument("--from-json", type=Path, help="Local EDGAR submissions JSON, offline")
    pick.add_argument("--fetch", action="store_true", help=f"One SEC GET using {AGENT} from the environment")
    args = parser.parse_args()
    try:
        report = ingest(args.cik, args.as_of, args.archive, local=args.from_json, online=args.fetch)
    except (ArithmeticError, OSError, ValueError, KeyError, TypeError, RecursionError):
        # Input and request errors can contain user-provided text. Do not echo it.
        parser.error(f"Index unavailable. Check the CIK, cutoff, SEC schema, archive and, for --fetch, {AGENT}.")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
