# Fleet monitoring and equipment finance

Open **Intelligence → Physical economy**. Select ODFL or JBHT. The annual tractor table follows the selected year. Local observations and financing cards show their own dates. Changing the year does not backdate them. Export study includes the local report and source receipts. Treat exported studies as private.

## Start a continuous local monitor

Python 3.12+ with SQLite. Choose one writer per private home. Use the same home in two terminals. For example on Windows, after confirming the directory is on a private volume, run the following from the repo.

```powershell
python oracle.py --home "$HOME/.barta-oracle"
```

```powershell
python fleet_watch.py "$HOME/.barta-oracle" --public-api --watch
```

Use python3 on Linux. Ctrl+C stops the watcher. Omit --watch for a single due check. A private scheduler may invoke that one-shot command hourly instead. No service is installed automatically. Use **Refresh local history** in the dashboard or run the following command to inspect results without contacting the provider.

```powershell
python fleet_watch.py "$HOME/.barta-oracle" --report
```

- [FMCSA Company Census](https://data.transportation.gov/d/az4n-8mr2) publishes registration data. The opt-in reader checks the public access designation and publication time before requesting six fields for [ten carriers](#carriers). It sends their DOT numbers to the federal portal. No account, key or tracking service. Never request personal data.
- API success schedules another check after 24 hours. Failures preserve the last snapshot, record a reason and delay retry at least six hours or longer when Retry-After requires it. A persisted pending attempt prevents immediate duplicate calls after interruption. A one-shot failure returns nonzero. A due timestamp indicates eligibility only. A running watcher or scheduler is required.
- The local SQLite journal is separate from the paper ledger. Back it up separately with the watcher stopped. Source receipts include observation day and digest. API receipts add query and release timestamp. Source ages over two days are flagged. Releases older than seven days, missing companies, identity conflicts, authority changes, date regressions and changed values under the same release require review. The provider may be unavailable. Never interpret a missed update as fleet contraction.
- The read-only fleetReport API requires the existing local session and an empty payload. The view reconstructs the last 40 changes per carrier from up to 366 observations. It compares reported power units between successive observations, records driver deltas and flags zero counts, unchanged-form revisions and forms over 365 days old at observation. Age cutoffs are research choices. Changes in reported capacity cannot distinguish purchases, leases, outsourcing or reporting corrections. J.B. Hunt's reviewed operating subsidiary and intermodal tractor series cover different populations.

### Carriers

Registry records and company sources were compared on 28 December 2026. The company source names the legal entity. The DOT number comes from the registry.

| Ticker | USDOT | Registry record | Covers | Company source |
|---|---|---|---|---|
| ODFL | 90849 | Old Dominion Freight Line | Whole company | [Pinned study](PHYSICAL-ECONOMY.md) |
| JBHT | 80806 | J B Hunt Transport | Main subsidiary | [Pinned study](PHYSICAL-ECONOMY.md) |
| WERN | [53467](https://ai.fmcsa.dot.gov/SMS/Carrier/53467/Overview.aspx) | Werner Enterprises | Parent's own number. Acquired carriers can have others | [Annual report](https://s1.q4cdn.com/812671447/files/Annual_Report/2025/2025-Werner-Annual-Report.pdf) |
| SNDR | [264184](https://ai.fmcsa.dot.gov/SMS/Carrier/264184/Overview.aspx) | Schneider National Carriers | Main carrier only | [Exhibit 21](https://www.sec.gov/Archives/edgar/data/1692063/000169206326000013/a2025q34x21110k.htm) |
| SAIA | [29124](https://ai.fmcsa.dot.gov/SMS/Carrier/29124/Overview.aspx) | Saia Motor Freight Line | Main subsidiary | [10-K](https://www.sec.gov/Archives/edgar/data/1177702/000095017025025702/saia-20241231.htm) |
| ARCB | [82866](https://ai.fmcsa.dot.gov/SMS/Carrier/82866/Overview.aspx) | ABF Freight System | Without Panther | [Exhibit 21](https://www.sec.gov/Archives/edgar/data/894405/000155837024001622/arcb-20231231xex21.htm) |
| MRTN | [74432](https://ai.fmcsa.dot.gov/SMS/Carrier/74432/Overview.aspx) | Marten Transport | Parent's own number | [10-K](https://www.marten.com/wp-content/uploads/2026/02/2025-Form-10-K.pdf) |
| XPO | [241829](https://ai.fmcsa.dot.gov/SMS/Carrier/241829/Overview.aspx) | XPO Logistics Freight | North American freight only | [10-K](https://www.sec.gov/Archives/edgar/data/1166003/0001166003-26-000016-index.html) |
| HTLD | [134697](https://ai.fmcsa.dot.gov/SMS/Carrier/134697/Overview.aspx) | Heartland Express of Iowa | Without Millis, Smith or CFI | [Exhibit 21](https://www.sec.gov/Archives/edgar/data/799233/000079923325000008/exhibit212024.htm) |
| KNX | [54283](https://ai.fmcsa.dot.gov/SMS/Carrier/54283/Overview.aspx) | Swift Transportation of Arizona | Swift only, without Knight, U.S. Xpress or AAA Cooper | [Exhibit 21](https://www.sec.gov/Archives/edgar/data/1492691/000149269124000015/knx-ex21112312023.htm) |

If a carrier is missing, listed twice, has an unreadable field, fails its identity check or shows an older form date than before, Oracle holds that carrier for the day, names the reason and saves the rest. This now includes ODFL and JBHT, which used to block every carrier. A reply with no valid carrier is rejected. An Oracle version from before this change cannot open a journal where ODFL or JBHT was held. Journals with two carriers still open. A new carrier starts with no history. After a gap, a carrier is compared with its own last record.

**Counts can be old.** The registry [suspended enforcement of its two-year update](https://www.fmcsa.dot.gov/registration/temporary-suspension-biennial-update-requirement) while it moves to a new system. The notice was last updated September 10, 2026 and gives no end date. An unchanged count means little.

The **News & filings** page can also run one check when you press **Check truck registry**. It shares the watcher's daily limit. If Oracle rejects the reply, the page names the check that failed. The reason is saved with the attempt and never quotes the reply. For an unreadable form date it gives only the shape, with 9 for a digit and A for a letter.

Form dates are read year first, as `20250707`, `20250707 1200` or `2025-07-07`, with or without a time. Other orders are refused, because month and day could be swapped. On December 31, 2026 a live check loaded no counts, because Oracle then accepted only `20250707 1200` and none of the ten dates matched.

Later that day one check with this fix saved the first counts for all ten carriers. Trucks, drivers and form dates for ODFL, JBHT, SAIA and XPO matched their federal pages. The other six were not compared. This is a single reading, so it shows no growth or shrinkage yet. The forms of ARCB, JBHT, KNX and WERN were more than a year old, and a change from such a form is marked **Stale form**.

### Offline delivery

When the API is unavailable, use a separate home or stop its watcher first. Place authorized CSVs in a private inbox under the selected archive directory, outside Git. Publish completed files atomically in increasing order as YYYY-MM-DD.csv with the actual observation date. See [column requirements](PHYSICAL-ECONOMY.md). Only new days are scanned every 15 minutes. Older files and same-day replacements are ignored. Use a fresh review directory to reconcile revisions. Invalid new files stop the import before that day is committed. Correct or quarantine the input and restart. The monitor leaves the originals untouched.

```sh
python3 fleet_watch.py "$HOME/.barta-oracle" --inbox "${ORACLE_ARCHIVE:?set a private archive directory}/incoming" --watch
```

## Financing evidence

- Colorado Department of State [filings](https://data.colorado.gov/d/wffy-3uut) and [collateral](https://data.colorado.gov/d/4am6-w6u4) both designate Public Domain. Recheck metadata before fetching. The two unordered 50,000-row samples are independent slices. No debtor or secured-party tables are requested. Collateral text can contain sensitive information. Keep the raw archive private. Git contains aggregate counts, exact source URLs and content hashes only.
- Restrict to unique filing file IDs, initial UCC financing statements, matching transaction and master IDs, no continuation or termination flag. Match active additions by file ID, ignoring repeated collateral IDs. Count each linked filing once per term and once overall. The 23,482 eligible initial rows yielded 1,218 linked filings and 98 containing at least one tracked term. Counts can overlap. This sample cannot measure prevalence, lien validity, loan amounts, recent trends or named-company transactions. It does not reconcile subsequent amendments.
- [Caterpillar Financial Services 2025 10-K](https://www.sec.gov/Archives/edgar/data/764764/000076476426000007/R10.htm) provides 2024 and 2025 year-end retail loans and finance leases in USD millions. Only factual balance figures and provenance are bundled. The earlier comparison is the 2025 report vintage. Keep the issuer document private. No common identifier connects this series to either carrier or the UCC sample.
- All outputs remain descriptive and excluded from trading, scores and forecasting. No live execution or background financing downloads.

### Review or replay

Run the first command only with an authorized local SEC contact and a fresh archive directory on verified large storage. The contact goes only to SEC hosts. The second command replays the six original local files (fmeta, cmeta, f50, c50, sub, sec) without network access.

```sh
python3 financing.py "${ORACLE_ARCHIVE:?set a private archive directory}/new-sample" --contact "${SEC_CONTACT:?set locally}"
python3 financing.py "${ORACLE_ARCHIVE:?set a private archive directory}/original-sample"
```

A new valid pull writes candidate.json before comparison. Changed bytes, dates or aggregates require review and a new pinned release. Unordered slices may change with every pull. Retain originals for exact replay. The SEC adapter targets one accession. Extending the years requires a reviewed new accession and parsing tests.
