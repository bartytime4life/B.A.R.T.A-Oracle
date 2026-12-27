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

- [FMCSA Company Census](https://data.transportation.gov/d/az4n-8mr2) publishes registration data. The opt-in reader checks the public access designation and publication time before requesting six fields for USDOT 80806 and 90849. It sends the two DOT numbers to the federal portal. No account, key or tracking service. Never request personal data.
- API success schedules another check after 24 hours. Failures preserve the last snapshot, record a reason and delay retry at least six hours or longer when Retry-After requires it. A persisted pending attempt prevents immediate duplicate calls after interruption. A one-shot failure returns nonzero. A due timestamp indicates eligibility only. A running watcher or scheduler is required.
- The local SQLite journal is separate from the paper ledger. Back it up separately with the watcher stopped. Source receipts include observation day and digest. API receipts add query and release timestamp. Source ages over two days are flagged. Releases older than seven days, missing companies, identity conflicts, authority changes, date regressions and changed values under the same release require review. The provider may be unavailable. Never interpret a missed update as fleet contraction.
- The read-only fleetReport API requires the existing local session and an empty payload. The view reconstructs the last 40 changes from up to 366 observations. It compares reported power units between successive observations, records driver deltas and flags zero counts, unchanged-form revisions and forms over 365 days old at observation. Age cutoffs are research choices. Changes in reported capacity cannot distinguish purchases, leases, outsourcing or reporting corrections. J.B. Hunt's reviewed operating subsidiary and intermodal tractor series cover different populations.

### Offline delivery

When the API is unavailable, use a separate home or stop its watcher first. Place authorized CSVs on the verified DATA14TB mount in a private inbox, outside Git. Publish completed files atomically in increasing order as YYYY-MM-DD.csv with the actual observation date. See [column requirements](PHYSICAL-ECONOMY.md). Only new days are scanned every 15 minutes. Older files and same-day replacements are ignored. Use a fresh review directory to reconcile revisions. Invalid new files stop the import before that day is committed. Correct or quarantine the input and restart. The monitor leaves the originals untouched.

```sh
python3 fleet_watch.py "$HOME/.barta-oracle" --inbox "${DATA14TB:?verify mount}/oracle/incoming" --watch
```

## Financing evidence

- Colorado Department of State [filings](https://data.colorado.gov/d/wffy-3uut) and [collateral](https://data.colorado.gov/d/4am6-w6u4) both designate Public Domain. Recheck metadata before fetching. The two unordered 50,000-row samples are independent slices. No debtor or secured-party tables are requested. Collateral text can contain sensitive information. Keep the raw archive private. Git contains aggregate counts, exact source URLs and content hashes only.
- Restrict to unique filing file IDs, initial UCC financing statements, matching transaction and master IDs, no continuation or termination flag. Match active additions by file ID, ignoring repeated collateral IDs. Count each linked filing once per term and once overall. The 23,482 eligible initial rows yielded 1,218 linked filings and 98 containing at least one tracked term. Counts can overlap. This sample cannot measure prevalence, lien validity, loan amounts, recent trends or named-company transactions. It does not reconcile subsequent amendments.
- [Caterpillar Financial Services 2025 10-K](https://www.sec.gov/Archives/edgar/data/764764/000076476426000007/R10.htm) provides 2024 and 2025 year-end retail loans and finance leases in USD millions. Only factual balance figures and provenance are bundled. The earlier comparison is the 2025 report vintage. Keep the issuer document private. No common identifier connects this series to either carrier or the UCC sample.
- All outputs remain descriptive and excluded from trading, scores and forecasting. No live execution or background financing downloads.

### Review or replay

Run the first command only with an authorized local SEC contact and a fresh archive directory on verified large storage. The contact goes only to SEC hosts. The second command replays the six original local files (fmeta, cmeta, f50, c50, sub, sec) without network access.

```sh
python3 financing.py "${DATA14TB:?verify mount}/oracle/new-sample" --contact "${SEC_CONTACT:?set locally}"
python3 financing.py "${DATA14TB:?verify mount}/oracle/original-sample"
```

A new valid pull writes candidate.json before comparison. Changed bytes, dates or aggregates require review and a new pinned release. Unordered slices may change with every pull. Retain originals for exact replay. The SEC adapter targets one accession. Extending the years requires a reviewed new accession and parsing tests.
