"""Join authorized local raw OHLCV with a separate historical action file."""
import argparse
import csv
import hashlib
import io
import json
from datetime import date
from pathlib import Path

from core import _bars, _day


def convert(symbol, source, prices, actions):
    import re
    if not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,11}", symbol) or not 0 < len(source.strip()) <= 400:
        raise ValueError("Provide a symbol and source with usage rights.")
    bars = _bars(prices.decode("utf-8-sig"))
    rows = {b["date"]: [b["date"], round(100*b["close"])] for b in bars}
    if max(rows) > date.today().isoformat():
        raise ValueError("Future prices refused.")
    reader = csv.reader(io.StringIO(actions.decode("utf-8-sig")), strict=True)
    if next(reader, []) != ["date", "dividend_cents", "payment_date", "new_shares", "old_shares"]:
        raise ValueError("Expected action columns from docs/EQUITIES.md")
    for day, div, pay, new, old in reader:
        if _day(day) not in rows or len(rows[day]) != 2:
            raise ValueError("Duplicate or unmatched action date.")
        if not all(re.fullmatch(r"[0-9]{1,9}", v) for v in (div, new, old)):
            raise ValueError("Integer cents and ratio required.")
        value, n, d = map(int, (div, new, old))
        if not n or not d or (value and (n != d or pay not in rows or pay < day)) or (
                not value and (pay or n == d)):
            raise ValueError("Invalid dividend, split or payment date.")
        rows[day].extend([value, pay or None, n, d])
    return dict(symbol=symbol, basis="raw USD cents", source=source,
                inputSha256=[hashlib.sha256(x).hexdigest() for x in (prices, actions)],
                bars=bars, rows=list(rows.values()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("symbol")
    p.add_argument("prices", type=Path)
    p.add_argument("actions", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--source", required=True)
    p.add_argument("--raw-usd", action="store_true", required=True)
    a = p.parse_args()
    try:
        if max(f.stat().st_size for f in (a.prices, a.actions)) > 4194304:
            raise ValueError("Maximum 4 MiB per input.")
        data = convert(a.symbol, a.source, a.prices.read_bytes(), a.actions.read_bytes())
        with a.output.open("x", encoding="utf-8") as out:
            json.dump(data, out, separators=(",", ":"))
    except (OSError, ValueError, csv.Error) as exc:
        p.error(str(exc))
