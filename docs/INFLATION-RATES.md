# Phase 30C-2B · inflation and interest rates

[Measurement protocol](INFLATION-RATES-PROTOCOL.md) committed separately before counting. This release covers database generalization, CPI and rate history. Research only. No forecasts, market outcomes, trading or model approval.

## Run locally

Python 3.12+ with SQLite 3.37+. No network access required. Choose a new destination on data storage.

```sh
python macro.py
python macro.py --create history-v2.sqlite
python macro.py --previous history-v1.sqlite --create migrated-v2.sqlite
python build_preview.py oracle.html
```

Open Inflation & rates. The first two views step between admitted CPI releases. Each month in the original view comes from its own report. The as-published view uses a single Table A edition. The two retrospective views contain rate curves and a hypothetical national purchasing-power comparison. All exports are scoped to the selected view. The full offline bundle is accessible locally. Keep it away from blinded models.

The migration checks the old snapshot against the logical dump of the pinned payroll v1, rebuilds it in a new file and adds series. It refuses unrecognized modifications and existing destinations. Roll back by reopening the preserved v1 file. Use SQLite backup, verify integrity_check and foreign_key_check and compare restored logical contents before relying on a copy. The data files are public research facts. Do not store personal account data in them.

```python
from datetime import datetime
import sqlite3
import macro

db = sqlite3.connect("file:history-v2.sqlite?mode=ro", uri=True)
t = datetime.fromisoformat("2015-02-26T08:30:00-05:00")
for mode in ("original", "known"):
    print(macro.query(db, "CPI-ALL-M", t, mode)[-2:])
db.close()
```

The optional recorded argument limits acquisition time separately. SQL values are scaled integers. Divide by measurement.scale as a decimal for display. The new measurement table declares frequency, scale and evidence timing. Daily and monthly series are populated. The other accepted frequencies are metadata only. Date-only observations live in dated and cannot enter macro.query. The source table records retrieval times and SHA-256. In vintage, the same source and corroboration key indicates a single publication. Archive dates are evidence boundaries, not guaranteed delivery times.

## Scope and evidence

- [BLS CPI archives](https://www.bls.gov/bls/news-release/cpi.htm), [public domain guidance](https://www.bls.gov/opub/copyright-information.htm). CPI-U US city average, all items and all items less food and energy. CPI-ALL-M and CPI-CORE-M are published seasonally adjusted changes. Stage 1 is the initial print. Stages 2–7 are later displays in the next six observation months, including unchanged figures. Gaps are allowed. CPI-ALL-Y and CPI-CORE-Y are the unadjusted 12-month changes in each new report. Preserve tenths of a percentage point. Do not infer a full revision ledger or annualize rounded changes. [Seasonal revisions](https://www.bls.gov/cpi/seasonal-adjustment/) can extend beyond this window.
- 258 of 263 reports admitted for January 1994–November 2015, including 95 of 95 in the target. Four spring/summer 1995 clocks printed EST during daylight time. The December 1996 release printed an inconsistent year. All five stay excluded, including from first-print calculations. A subsequent verified table may show those historical months. February 1, 1996 covers December 1995. February 24, 1998 uses the printed date. August 16, 2005 lacks a January column label. Both six-month overlaps agree with adjacent editions, a retrospective integrity check only. Eleven 2010–2012 notices concern other tables. A revised value flagged in October 2000 is admitted at that edition, without backdating a correction. Historical methods and expenditure weights vary. No expenditure component inference.
- [US Treasury par curves](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives), [US government works](https://www.law.cornell.edu/uscode/text/17/105). 66,731 nominal rates across 11 tenors, January 1990–December 2015. Missing quotes and suspended maturities stay absent. No synthetic yield fills.
- Federal Reserve Board H.15 via FRED, [FEDFUNDS](https://fred.stlouisfed.org/series/FEDFUNDS) from July 1954, and inflation-indexed [DFII5](https://fred.stlouisfed.org/series/DFII5), [DFII7](https://fred.stlouisfed.org/series/DFII7), [DFII10](https://fred.stlouisfed.org/series/DFII10), [DFII20](https://fred.stlouisfed.org/series/DFII20), [DFII30](https://fred.stlouisfed.org/series/DFII30) with varying coverage from 2003. BLS [CPIAUCNS](https://fred.stlouisfed.org/series/CPIAUCNS) via FRED from January 1913. Public domain series, attribution requested. Rates stored in basis points, CPI index in thousandths. Effective funds is a full-month average, never an FOMC event. Nominal minus real yields include liquidity and risk premia. No quoted yield is a realized bond return. All date-only series end December 2015. No original release clocks assumed.
- Mixed-date raw downloads include later observations. Ingestion excludes them before calculations. No January 2016 onward strategy evaluation. Source data are not live. Other Oracle workspaces retain their own scopes.

## The five missing releases · January 1, 2027

All five were found at their original addresses. The archive leaves them out because of how each printed its own release time. The archive stays as it is, so every frozen study keeps its inputs. Seasonally adjusted monthly changes, as first printed:

| Month | Released | Headline | Core | Printed time |
|---|---|---:|---:|---|
| [March 1995](https://www.bls.gov/news.release/history/cpi_041295.txt) | April 12, 1995 | 0.2% | 0.3% | 8:30 a.m. EST, during daylight time |
| [April 1995](https://www.bls.gov/news.release/history/cpi_051295.txt) | May 12, 1995 | 0.4% | 0.4% | 8:30 a.m. EST, during daylight time |
| [May 1995](https://fraser.stlouisfed.org/files/docs/publications/bls/newsreleases/cpi/cpi_19950613.pdf) | June 13, 1995 | 0.3% | 0.2% | 8:30 a.m. EST, during daylight time |
| [June 1995](https://www.bls.gov/news.release/history/cpi_071495.txt) | July 14, 1995 | 0.1% | 0.2% | 8:30 a.m. EST, during daylight time |
| [December 1996](https://www.bls.gov/news.release/history/cpi_011497.txt) | January 14, 1997 | 0.3% | 0.1% | Dated January 14, 1996 |

The 1995 figures match the same months in the next archived release. December 1996 headline matches too. Its core figure reads 0.2% a month later, when the yearly seasonal update came in. The day is clear in every case. The exact hour is an hour uncertain for the four 1995 releases. The pages were read through a web reader, without the original bytes, so these [values](../evidence/cpi-recovered.json) carry no fingerprint and feed nothing.

## Reproduction

The pinned evidence/macro.json wraps canonical ASCII JSON in zlib and base64. macro.release() validates and decodes it. Keep private original inputs on data storage named by the source keys in that object, including the eight-digit BLS filenames without extensions. Run python macro.py --verify DIRECTORY. For a secondary parser and clock check use python macro_check.py DIRECTORY on a system with an IANA time zone database. Later downloads may differ. Changed receipts require a new review. No automatic refresh or publication.

## Descriptive findings

60 of 257 comparable headline months and 20 of 257 core months changed between first and last available monthly display. These are rounded published figures. December 2014 headline moved from −0.4% to −0.3%. Across complete daily pairs, the 10-year yield was below the 2-year on 508 of 6,506 dates and below the 3-month on 384 of 6,503 dates. These are overlapping days, not independent episodes. No recession, return or capital-protection inference. Next research should reconstruct announcement and effective clocks before evaluating economic timing.
