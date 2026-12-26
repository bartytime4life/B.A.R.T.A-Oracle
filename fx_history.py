"""Build or verify the offline ECB reference-rate panel. No automated installation."""
import argparse
import csv
from datetime import date, timedelta, datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from urllib.request import urlopen
from zipfile import ZipFile

URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
CODES = ["USD", "GBP", "JPY"]
APP = Path(__file__).resolve().parent / "web" / "ecb.js"
PREFIX = "globalThis.EcbHistory="
LIMIT = 8 * 1024 * 1024


def easter(year):
    # Gregorian computus, Meeus/Jones/Butcher.
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, zero = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, zero + 1)


def calendar(end):
    day = date(1999, 1, 4)
    while day <= end:
        closed = (day.month, day.day) in {(1, 1), (12, 25)}
        if day.year >= 2000:
            closed |= (day.month, day.day) in {(5, 1), (12, 26)}
            closed |= (day - easter(day.year)).days in {-2, 1}
        if day.weekday() < 5 and not closed and day.isoformat() not in {"1999-12-31", "2001-12-31"}:
            yield day.isoformat()
        day += timedelta(days=1)


def digest(rows):
    return sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def verify(panel):
    rows = panel["rows"]
    end = date.fromisoformat(rows[-1][0])
    captured = datetime.fromisoformat(panel["captured"])
    if (panel["url"] != URL or panel["codes"] != CODES or panel["sha256"] != digest(rows)
            or not re.fullmatch("[a-f0-9]{64}", panel["archiveSha256"])
            or end > captured.date() or captured > datetime.now(timezone.utc)
            or [r[0] for r in rows] != list(calendar(end))):
        raise ValueError("Invalid provenance, coverage, chronology or digest")
    for row in rows:
        if len(row) != 4 or not all(re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,8})?", x)
                                    and float(x) > 0 for x in row[1:]):
            raise ValueError("Missing or malformed ECB rate")
    return panel


def extract(raw, captured):
    if len(raw) > LIMIT:
        raise ValueError("Oversized archive")
    with ZipFile(io.BytesIO(raw)) as z:
        if z.namelist() != ["eurofxref-hist.csv"] or z.infolist()[0].file_size > LIMIT:
            raise ValueError("Unexpected archive")
        reader = csv.reader(io.StringIO(z.read(z.infolist()[0]).decode("ascii")), strict=True)
        header = next(reader)
        keys = ["Date", *CODES]
        if any(header.count(key) != 1 for key in keys):
            raise ValueError("Unexpected columns")
        columns = [header.index(key) for key in keys]
        rows = []
        for r in reader:
            if len(r) != len(header):
                raise ValueError("Incomplete row")
            rows.append([r[j] for j in columns])
    rows.reverse()
    return verify(dict(url=URL, codes=CODES, captured=captured, archiveSha256=sha256(raw).hexdigest(),
                       rows=rows, sha256=digest(rows)))


def read(path=APP):
    text = path.read_text("ascii").strip()
    if not text.startswith(PREFIX) or not text.endswith(";"):
        raise ValueError("Invalid snapshot wrapper")
    panel = verify(json.loads(text[len(PREFIX):-1]))
    if (len(panel["rows"]) < 7165 or digest(panel["rows"][:7165]) !=
            "9435fa72bdf2b4a3ecf26bcc32fffee01522d87b3f972ee631eccd8dc0fb123a"
            or not re.fullmatch("[a-f0-9]{64}", panel.get("xmlSha256", ""))):
        raise ValueError("Pinned history or XML receipt missing")
    return panel


def compare_xml(panel, raw):
    from decimal import Decimal
    from xml.etree import ElementTree
    if len(raw) > 16 * 1024 * 1024 or b"<!" in raw:
        raise ValueError("Unexpected XML")
    root = ElementTree.fromstring(raw)
    days = root.findall(".//{*}Cube[@time]")
    if len(days) != len(panel["rows"]):
        raise ValueError("XML vintage differs")
    for row, day in zip(panel["rows"], reversed(days)):
        fields = {c.attrib["currency"]: c.attrib["rate"] for c in day}
        if (len(fields) != len(day) or row[0] != day.attrib["time"]
                or any(Decimal(fields[k]) != Decimal(v) for k, v in zip(CODES, row[1:]))):
            raise ValueError("ECB publications differ at " + row[0])
    return sha256(raw).hexdigest()


def fetch(url, size):
    with urlopen(url, timeout=45) as response:
        if response.geturl() != url:
            raise ValueError("Unexpected redirect")
        raw = response.read(size + 1)
        if len(raw) > size:
            raise ValueError("Oversized download")
        return raw



def stage(panel, directory, previous):
    verify(panel)
    if previous and panel["rows"][:len(previous["rows"])] != previous["rows"]:
        raise ValueError("Revision or truncation detected. Preserve both vintages for review.")
    path = directory / "ecb.js"
    with path.open("x", encoding="ascii", newline="\n") as stream:
        stream.write(PREFIX + json.dumps(panel, separators=(",", ":")) + ";\n")
    print(path, len(panel["rows"]), panel["rows"][-1][0], panel["sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", type=Path, help="New archive folder on the data drive")
    args = parser.parse_args()
    if args.refresh:
        previous = read()
        raw = fetch(URL, LIMIT)
        xml = fetch(URL.replace(".zip", ".xml"), 2 * LIMIT)
        args.refresh.mkdir(parents=True, exist_ok=False)
        (args.refresh / "ecb.zip").write_bytes(raw)
        (args.refresh / "ecb.xml").write_bytes(xml)
        panel = extract(raw, datetime.now(timezone.utc).isoformat())
        panel["xmlSha256"] = compare_xml(panel, xml)
        stage(panel, args.refresh, previous)
    else:
        data = read()
        print(len(data["rows"]), data["rows"][-1][0], data["sha256"])
