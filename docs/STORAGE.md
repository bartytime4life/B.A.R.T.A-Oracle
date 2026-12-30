# Running and recovering the local ledger

This is a single-operator research workspace. It stores synthetic LAB fills, notes, experiment records and imported research files. The optional [Linux balance reader](KALSHI.md#private-balance-on-linux) runs separately and writes nothing to this ledger. [Kalshi paper orders](KALSHI-PAPER.md#records-and-backups) use their own file in the same folder. No live order route exists.

The [recovery map](guide/Recovery.md) distinguishes the main database, both managed account files, Kalshi paper orders and the station journal. A successful backup of one covers only that store.

## Start and stop

From the Oracle directory, run `python oracle.py` on Windows or `python3 oracle.py` on Linux or macOS. Add `--no-browser` to print a private, one-session launch link. Open it locally. Treat that link as a secret. Closing a browser tab leaves the server running. Press Ctrl+C in its terminal to stop it.

The terminal and desktop installer share one selection rule. An explicit `--home` wins, followed by `ORACLE_HOME`. Without either override, Linux also checks for an existing private `.oracle-local/oracle.sqlite3` beside the checkout. A single existing workspace ledger is reused. If both it and the normal `~/.barta-oracle/oracle.sqlite3` exist, startup requires an explicit choice. No automatic merging, copying or deletion occurs. New installations default to `~/.barta-oracle`. A generated desktop shortcut keeps the directory chosen at installation. Linux servers hold an exclusive directory lock until the session closes. Stop the first server before switching directories or launch modes.

Oracle requires no specific drive, disk label or capacity. Use the default home or choose a private local directory with enough space. The Linux desktop health check inspects the selected ledger folder without creating it. Archive examples use `ORACLE_ARCHIVE` as a shell variable for an absolute private path outside Git. Set it before running those examples. It does not change the ledger home.

```sh
python3 oracle.py --home "$HOME/.barta-oracle" --no-browser
```

For an existing ledger, supply its actual path. If you choose removable storage, confirm it is connected before launch to avoid creating a different ledger. Run one process per ledger. Use a separate local database on each workstation and transfer verified, closed backups when changing machines. Do not share the live SQLite file over a network or a sync service. Missing paths start a new ledger. Existing empty, inconsistent or differently priced ledgers fail verification.

The SQLite file, raw inputs, journal, backup copies and exports are **unencrypted**. Use a private, access-controlled, encrypted volume and a separate encrypted backup volume. On POSIX, Oracle requests mode 0700 for new storage directories and 0600 for new database files. Existing ACLs and Windows permissions remain the operator’s responsibility. Keep personal account records, credentials and sensitive financial information out of this release. The access token protects a local app session only. It does not isolate mutually untrusted users of one machine.

## Evidence and import

The server accepts one UTF-8 daily OHLCV series per import. Supply the original source, permission or license, name and as-of date. Metadata records your declaration. The app cannot verify the license or the truth of a claim. External text stays inert. Imported data cannot change the LAB execution price.

Example with invented prices for testing

```csv
date,open,high,low,close,volume
2021-01-04,10.12,11,10.00,10.13,500
2021-01-05,10.13,11,9.99,10.04,0
```

- Submit 2–25,000 rows and up to 4 MiB per CSV, subject to the 8 MiB limit for the entire JSON request. The six column names are case-insensitive and their order is fixed.
- Dates must be valid, strictly increasing YYYY-MM-DD calendar dates. The final row must be on or before the declared as-of date. The as-of date cannot exceed the UTC date of import.
- Use positive USD prices through $10 million with at most two decimal places. The high and low must encompass the open and close. Volume must be an integer between zero and 9,007,199,254,740,991.
- A zero volume row can represent a session without trades. Oracle cannot infer holidays, vendor corrections, distributions, index membership, trading availability, publication times, adjustment conventions or delisting proceeds. Document these separately. A single as-of field cannot establish point-in-time validity. Use imported series for exploratory work until those requirements have been checked.
- The database stores the exact CSV text received by the server, including any line endings and byte-order mark received. The UTF-8 digest covers that text. A browser or exporter could have transformed the original before submission. Keep the source file for independent verification.

An import writes raw text and a linked event in one transaction. A version ID is the SHA-256 of the canonical metadata including the raw SHA-256, first and last dates, row count, name, source, license and as-of date. Reimporting the same text with the same normalized metadata reuses the ID. Revisions receive distinct IDs. Source files stay available through the dataset API. Incoming URLs are labels, and the database never follows them.

## Order rehearsal

Every process starts with the same **synthetic** LAB reference from `Quant.demo(42)`, dated June 13, 2025, at a fixed $131.35 per share. The server supplies this price and pins it at ledger creation. The preview time is the time of the rehearsal. It carries no assertion of fresh market data. Only transactions and costs change the account.

| Rule | Behavior |
| --- | --- |
| Starting cash | $10,000 of simulated capital |
| Instrument and side | LAB only, whole shares, 1–1,000 per ticket, buy or sell, cash only, no short positions |
| Concentration | A purchase must leave the position at or below 20% of post-cost equity. This is the sole holding. |
| Turnover | Buys must leave enough of the $10,000 UTC-day gross-notional budget for a full exit. Sales release exposure. |
| Loss | New purchases lock once proposed equity would fall below 90% of original capital. With the fixed mark, all losses come from friction. |
| Cost | Ten basis points of gross value per fill, rounded **up** to the next whole cent when fractional. For one LAB share that is $0.14. The strategy lab uses configurable half-up rounding and a different execution model. |
| Approval | A thesis and exit condition are required. Only the latest preview is eligible. A matching token and JSON boolean true are required within 60 seconds. Confirmation rechecks the terms inside the write transaction. |
| Stop | Persisted stop blocks both buys and sells. Changes to stop state, new preview attempts, restart and successful confirmation invalidate old approvals. |
| Identity | The account uses integer cents. Realized P&L includes fees. Partial sales consume pro rata average basis rounded half up. Final sale consumes the remainder. Equity equals cash plus mark value and also equals starting cash less cumulative friction. |

Rejections from the preview and confirmation guards create denial records. Approval tokens are absent from the automatic journal. Do not paste tokens into notes. A failed response can follow a committed write. Inspect the journal and account before starting a new preview. Replaying one confirmation cannot create a second fill. A separately previewed and approved identical trade counts as a new decision.

This rehearsal has no evolving market, feedback on slippage, realistic fills, settlement, tax lots, daily or weekly loss modeling, cross-holding correlation, live liquidity checks or reconciliation with a broker. Gains are impossible at the fixed mark. Use this workspace to test controls and accounting. These results cannot support a profitability claim or live readiness decision.

## Local API

The server binds only to 127.0.0.1 and selects a free port unless `--port` is set. The URL fragment carries a 256-bit random session token into the app. A restart changes it. The static file allowlist contains only the interface assets. Every state request is a POST to `/api` with matching loopback Host and Origin, `Content-Type: application/json` and `X-Oracle-Session` set by the app. The app returns a JSON object or a non-success status and an error message. The application does not log HTTP request bodies or URLs.

Request example

```json
{"action":"status","payload":{}}
```

| Action | Payload fields | Result |
| --- | --- | --- |
| status | None | Simulated balance, shares, exposure, basis, costs, realized and unrealized P&L, stop state, dataset list and ledger head |
| events | None | Newest 200 events, including receipt hashes. Complete history remains in SQLite. |
| trials | dataset | Counts experiments, failures, stress checks and final reveals over the full ledger. Metadata-only aliases of identical CSV bytes share the counts. |
| verify | None | Deep integrity result, event count and head |
| backup | None | New local backup name, file SHA-256 and head |
| record | kind and data | Receipt for a note, experiment, decision or prediction. Data must be a nonempty object of at most 64 KiB in canonical JSON. |
| import | name, source, license, asOf, raw | Dataset version metadata |
| dataset | id | Original text, metadata and normalized bars |
| preview | side, qty, thesis, exit | Proposed order and costs, exposures, post-trade cash, timestamp, expiry and one-use token |
| confirm | token and approved | Updated status |
| stop | stopped | Updated status |
| interpret | Local council request | Separate optional interpretation route. Its output has no dispatch or accounting privileges. |

## Recovery drill

1. Use the app’s backup action. It verifies the source and the resulting copy. The copy appears in `backups` beside the ledger. Keep the returned SHA-256 and ledger head separately from the database. The SHA-256 identifies the exact backup file. The head identifies the journal contents.
2. Copy the backup to your separate storage device. A copy in the primary drive’s backup subdirectory does not protect against drive failure.
3. Stop the server. Preserve any damaged file and its sidecars. Run the offline verification command on the saved copy. Compare against the earlier, independent receipt. Substitute your own paths, hash and head below.
4. Restore into an unused destination in a new directory. Existing files will be refused. Verify the restored ledger against the saved head. A new SQLite file can have a different file-level hash. Compare the head, event count, stop state, balances, latest fills and dataset IDs before resuming.
5. Launch Oracle using the restored directory as `--home`. Any event after the backup is absent. Keep both histories while reviewing a discrepancy. No automatic replay of pending approvals or automatic database merge is provided.

```sh
python3 core.py verify /backup/Oracle-copy.sqlite3 --sha256 SAVED_HASH --head SAVED_HEAD
python3 core.py restore /backup/Oracle-copy.sqlite3 /new-location/oracle.sqlite3 --sha256 SAVED_HASH --head SAVED_HEAD
python3 core.py verify /new-location/oracle.sqlite3 --head SAVED_HEAD
python3 oracle.py --home /new-location
```

Use `python` on Windows. The CLI requires a matching file hash on restore. The lower-level `Core.restore(source, destination, sha256=..., head=...)` also supports controlled tests without an external hash. File paths are never accepted through the recovery HTTP surface. Recovery runs offline.

## Receipt semantics and capacity

The database has an append-only `events` table and a versioned `datasets` table. Triggers reject updates and deletes. For each receipt, encode the event data object with Python `json.dumps` using sorted keys, UTF-8, compact separators and finite numbers. Encode the list `[sequence, UTC timestamp, kind, encoded body string, previous hash]` the same way and hash its UTF-8 bytes with SHA-256. The first previous hash is 64 zeros. The sequence begins at one. Timestamps and random preview IDs are recorded inputs. Replaying a ledger should reproduce the balances and head. New rehearsals have their own IDs and timestamps.

Each request replays the chain, recomputes the accounting and checks stored text digests. Startup, explicit verify, backup and offline validation also run SQLite quick_check and reparse each dataset. These checks detect many accidental changes. They cannot independently detect replacement of the entire database by a different internally consistent history or truncation at a valid checkpoint. Keep external receipts. An error or failed verification blocks normal access pending recovery.

The implementation favors small research sets, with read cost increasing with journal length and total raw bytes. A disposable run on Linux, Python 3.12.16 and SQLite 3.55.0 used 25,000 constant synthetic rows, 1,075,032 CSV bytes and 100 journal notes. Median in-process status took 2.84 ms across 50 calls. Median deep verification took 405 ms across five calls. Median backup took 602 ms across three calls. One restore took 816 ms and retained the same chain head. These timings describe one development environment. Repeat on the target storage prior to scaling. No background polling is required by the ledger.

## Isolated release slots

Run `ORACLE_PYTHON=/usr/bin/python3 bash scripts/manage-oracle.sh "$HOME/oracle-review"`
from a trusted checkout with Git and Python 3.12+. Use a private, local filesystem.
The menu performs one action per invocation. Check reads the remote main SHA without installing.
Fetch reviewed commits separately. Install accepts a full locally available commit ID.
Compare it against the approved source independently. A local digest detects drift but does
not authenticate a publisher. Diagnose shows nearby checkout revisions and the selection.

```mermaid
flowchart TD
  A[Reviewed commit] --> B[New private slot]
  B --> C{Files and temporary ledger pass?}
  C -->|Yes| D[Replace sandbox pointer]
  C -->|No| E[Keep selection]
  D --> F[Verify again]
  F --> G[Rollback checks previous slot]
  G --> C
```

Selection requires the current SHA for replacement. Review ancestry before selecting an older
commit. Run one manager at a time. Rollback exchanges the two selections after health checks.
A failed stage leaves its directory for inspection. Retry with a fresh root. For an already
staged revision use `python3 scripts/release_desk.py select --root ROOT --revision SHA --current OLD`.
Verify reruns the probe. Launch discards its temporary ledger on exit. Guide prints the selected
README. No action changes a desktop launcher, migrates data or approves a production upgrade.

### Closed-ledger recovery on Linux

1. Stop application and collector writers. Resolve any SQLite sidecars using normal shutdown.
   Never discard a journal. Select the original private ledger directory for backup.
2. Choose an unused timestamped destination outside the source. Keep the returned manifest
   digest independently. Audit checks bytes, SQLite integrity, supported schema and event replay.
   Compare the listed files in manifest.json against your inventory. The main file is required.
   The two stock books, Kalshi paper book and forward55 public station are optional.
3. Keep multiple generations. Repeat on independently identified physical media, then audit
   each copy against its saved receipt. Never use a directory label alone to identify a disk.
4. Restore to a new private location. An incomplete marker means quarantine the output.
   Verify the restored state before use. Preserve the original and its matching code revision.

This covers only the five named application files. Inventory archives, other databases,
configuration, receipts, launchers and model references separately. Keep secrets outside
reports. Require separate verified backups of all necessary material, an isolated compatibility
rehearsal and explicit operator approval before any production switch.
