"""How often each kind of fund gained over 21 trading days, up to December 2015.

    python3 -I scripts/usual_rates.py <folder>

Prints the summary behind LONG_RUN in stock_evidence.py. The folder must hold files you downloaded:

- F-F_Research_Data_Factors_daily_CSV.zip and Developed_ex_US_3_Factors_Daily_CSV.zip from the Kenneth R.
  French Data Library. Its terms allow summary statistics and forbid passing on the data, so never commit them.
- t1990.csv to t2015.csv, the Treasury's yearly files of daily par yields.

US large companies are stood in for by the whole US market, companies outside the US by developed markets,
and US bonds by a seven-year Treasury note, priced from its yield. The real funds differ a little.
"""
import csv
from datetime import datetime
import io
from pathlib import Path
import sys
import zipfile

SPAN, LAST = 21, "20151231"


def french(folder, name):
    """Daily total returns: the market's excess return plus the bill rate."""
    with zipfile.ZipFile(folder / f"{name}.zip") as packed:
        lines = packed.read(packed.namelist()[0]).decode("latin1").splitlines()
    rows = [[part.strip() for part in line.split(",")] for line in lines]
    return [(r[0], (float(r[1]) + float(r[-1])) / 100) for r in rows if len(r) > 4 and len(r[0]) == 8 and r[0].isdigit() and r[0] <= LAST]


def note(yield_, coupon, halves=14):
    """The price of a seven-year note that pays twice a year."""
    v = 1 / (1 + yield_ / 2)
    return sum(coupon / 2 * v ** k for k in range(1, halves + 1)) + v ** halves


def treasury(folder):
    rows = []
    for year in range(1990, 2016):
        for r in csv.DictReader(io.StringIO((folder / f"t{year}.csv").read_text())):
            if r["7 Yr"]:
                rows.append((datetime.strptime(r["Date"], "%m/%d/%Y"), float(r["7 Yr"]) / 100))
    rows.sort()
    return [(b[0].strftime("%Y%m%d"), note(b[1], a[1]) - 1 + a[1] * (b[0] - a[0]).days / 365) for a, b in zip(rows, rows[1:])]


def main():
    folder = Path(sys.argv[1])
    for name, rows in (("us", french(folder, "F-F_Research_Data_Factors_daily_CSV")),
                       ("world", french(folder, "Developed_ex_US_3_Factors_Daily_CSV")), ("bonds", treasury(folder))):
        line = [1.0]
        for _, change in rows:
            line.append(line[-1] * (1 + change))
        gains = [b > a for a, b in zip(line, line[SPAN:])]
        print(f"{name}: {100 * sum(gains) / len(gains):.1f}% of {len(gains):,} windows, {rows[0][0]} to {rows[-1][0]}")


if __name__ == "__main__":
    main()
