"""Offline review of licensed closing prints for the 76 original 2025 exceptions."""
import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re

import settlements
import terminal

# This review is intentionally confined to the original dates. All are full days.
LIMIT = 256_000
FIELDS = {"symbol", "day", "price", "size", "condition", "venue", "printed_at"}
VENUES = {"Nasdaq": ("XNAS", "Q", "NASDAQ"), "NYSE": ("XNYS", "N", "NYSE")}


def unique(pairs):
    result = {}
    for key, val in pairs:
        if key in result:
            raise ValueError("Duplicate field")
        result[key] = val
    return result


def read_record(line):
    row = json.loads(line.decode("utf-8"), object_pairs_hook=unique, parse_float=Decimal)
    if not isinstance(row, dict) or set(row) != FIELDS:
        raise ValueError("Unexpected print columns")
    if not all(isinstance(row[k], str) for k in FIELDS - {"price", "size"}):
        raise ValueError("Invalid market metadata")
    if type(row["size"]) is not int or row["size"] <= 0:
        raise ValueError("Positive matched quantity required")
    if row["condition"] != "closing_print":
        raise ValueError("A closing mark or correction is not an auction trade")
    if type(row["price"]) not in (str, int, Decimal) or not re.fullmatch(
            r"[0-9]{1,7}(?:\.[0-9]{1,9})?", str(row["price"])) or Decimal(row["price"]) <= 0:
        raise ValueError("Expected a positive USD price")
    return row


def check_time(day, stamp):
    if not day.startswith("2025-") or day in {"2025-07-03", "2025-11-28", "2025-12-24"}:
        raise ValueError("Session outside full-day review")
    if not re.fullmatch(r"2025-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?(Z|\+00:00)", stamp):
        raise ValueError("UTC print timestamp required")
    # US daylight saving in 2025, independent of the workstation timezone database.
    hour = 20 if "2025-03-09" <= day < "2025-11-02" else 21
    close = datetime.fromisoformat(day).replace(hour=hour, tzinfo=timezone.utc)
    if not close <= datetime.fromisoformat(stamp) < close + timedelta(minutes=15):
        raise ValueError("Wrong trade date or outside closing print window")


def audit(raw=None):
    targets = settlements.reference_targets()
    if raw is not None and (not raw.strip() or len(raw) > LIMIT):
        raise ValueError("Empty or oversized auction input")
    results = {}
    for line in raw.splitlines() if raw is not None else []:
        row = read_record(line)
        symbol, day = row["symbol"], row["day"]
        key = symbol, day
        if key not in targets or key in results:
            raise ValueError("Use each original symbol and exception date at most once")
        if row["venue"] not in VENUES[terminal.CASES[symbol]["venue"]]:
            raise ValueError("Wrong listing market")
        check_time(day, row["printed_at"])
        diff = abs(Decimal(row["price"]) * 100 - targets[key])
        results[key] = "exact" if diff == 0 else "within_half_cent" if diff < Decimal("0.5") else "review"
    sessions = [dict(symbol=s, day=d, venue=VENUES[terminal.CASES[s]["venue"]][0],
                     comparison=results.get((s,d), "missing")) for s,d in sorted(targets)]
    return dict(schema="oracle-auction-review-1", sourceSha256=sha256(raw).hexdigest() if raw else None,
                supplied=len(results), missing=len(targets)-len(results), verified=0,
                requiresSourceReview=True, sessions=sessions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path, help="Private normalized JSON Lines, one trade per exception")
    args = parser.parse_args()
    evidence = None
    if args.file:
        with args.file.open("rb") as src:
            evidence = src.read(LIMIT+1)
    print(json.dumps(audit(evidence), sort_keys=True, indent=2))
