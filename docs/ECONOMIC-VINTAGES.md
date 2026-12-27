# Economic vintages · 30C-2A

[Design lock](ECONOMIC-VINTAGE-PROTOCOL.md) · [public evidence](../evidence/economic.json) · [previous baseline](PAYROLL.md)

US Bureau of Labor Statistics, CES total nonfarm all employees, seasonally adjusted monthly changes in thousands. The [archive](https://www.bls.gov/bls/news-release/empsit.htm) supplies release-level evidence. The [revision table](https://www.bls.gov/web/empsit/cesnaicsrev.htm) supplies a separate reconciliation within the same agency. BLS [public domain guidance](https://www.bls.gov/opub/copyright-information.htm) applies to the factual data. No third-party imagery or agency marks are distributed. The review does not establish actual historical delivery latency.

## Local use

From the repository root with Python 3.12+ and SQLite 3.37+:

```sh
python economic.py
python economic.py --create history.sqlite
python economic.py --at 2009-02-06T08:30:00-05:00 --mode original
python economic.py --at 2009-02-06T08:30:00-05:00 --mode known
python economic.py --at 2009-02-06T08:30:00-05:00 --recorded 2009-02-06T08:30:00-05:00
python build_preview.py oracle.html
```

Use a new path on data storage. The CLI reconstructs the pinned snapshot in memory for queries. It never overwrites an existing database. To query a saved database use a read-only sqlite3 connection and economic.as_of(connection, aware_datetime, mode, recorded=optional_aware_datetime). Keep a separate SQLite backup and verify integrity_check, foreign_key_check and identical logical dumps after restoration. To verify the raw inputs, use python economic.py --verify DIRECTORY with files named by evidence source key. Two 1995 PDFs each have a numeric release alias and a .pdf key. There are 265 distinct URLs for 267 keys. Keep raw archives outside Git on designated storage. A changed download, even a navigation edit, requires new receipts and review. No automatic downloads, scheduled refresh or broker access.

## Two time axes

- Publication time is the stated BLS release boundary in UTC. Original uses stage 1 only. Known selects the latest verified sample stage released by that instant, within the first three estimates. Annual benchmarking, later historical revisions and unrelated series are outside this definition. Missing stages may leave an older verified value. Check its stage and release date. No inferred replacement times.
- Acquisition time records when the latest required source file was retrieved. An optional recorded cutoff filters the evidence before ranking. These inputs were gathered in 2026, so an actual 2009 acquisition cutoff yields nothing. Acquisition is distinct from the publication clock and from a database build timestamp. The design stores immutable evidence snapshots, not a continual change log of local edits.
- The series, source and vintage tables link units, seasonal adjustment, provenance, reviewed notes, SHA-256, source timestamps and integer values. The intervals view exposes subsequent verified release times for auditing only. Never join it into blinded features. Quarantine holds conflicting or missing stages. Research queries reject naive timestamps and dates from 2016 UTC onward. Source pages include more recent metadata, but extraction selects pre-2016 observations. No market outcomes used.
- In Economic vintages, choose UTC time or step between verified releases. The replay export omits later estimates. Reveal retrospective audit opens the complete table, including exceptions. The offline bundle contains the full study and cannot enforce blinding against someone inspecting its contents. The original Payroll replay remains a frozen comparison with its earlier exclusions.

## Reconciliation

The target January 2008–September 2015 has all 279 stages, including releases in November and December 2015. January 1994–September 2015 has 774 verified stages across 261 observations, 253 complete months and 262 distinct verified clocks. Summary B reports changes directly. Earlier B-1 levels are differenced within the same edition. Hand-read pinned B-1 PDF pages 15 and 17 cover January and May 1995 respectively. Seasonal methodology and industry classification changed during the extended history. No continuous level index is implied.

- [June 2008](https://www.bls.gov/news.release/archives/empsit_07032008.htm) household reissue, [December 2009](https://www.bls.gov/news.release/archives/empsit_01082010.htm) table A-13 replacement and [January 2015](https://www.bls.gov/news.release/archives/empsit_02062015.htm) table C correction did not change the target series. April 2006 also concerns a household correction.
- [November 2012 HTML](https://www.bls.gov/news.release/archives/empsit_12072012.htm) flags women employees only. Its EDT label conflicts with the [PDF](https://www.bls.gov/news.release/archives/empsit_12072012.pdf) page 1. The reviewed PDF says EST and matches New York time. Use December 7 at 13:30 UTC. This adjudication applies only to the pinned edition. Earlier uncorrected copies are not assumed to survive.
- The July 1997 and January 2000 filenames differ from their printed dates. November 5, 1998 used 1:30 pm EST. All clocks checked against America/New_York.
- Three discrepancies remain in October and November 1995 and August 1996. Preserve both numbers. [December 2002](https://www.bls.gov/news.release/history/empsit_12062002.txt) is a replacement dated December 9 without an exact publication time. Withhold three stages. The 2003 redesign leaves three missing stages across March and April. Keep the other three corroborated estimates. No zero substitution.

## Findings

252 overlapping release windows had three consecutive first prints and the matching stages 3, 2, 1 published together. Two switched between a negative and nonnegative three-month sum. March 2002 went from +35k to −53k, October 2002 from −9k to +105k. The earlier study compared first prints with all third estimates over a longer history. These are different questions. SQL self-joins replicate the count. The sums combine monthly changes, not necessarily a consistent benchmarked level series. No estimates of recession probabilities, returns, trading costs or capital protection follow from these diagnostics. Investment decision ABSTAIN.
