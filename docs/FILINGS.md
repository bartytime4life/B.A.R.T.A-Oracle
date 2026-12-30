# SEC filing evidence index

This optional command reads one issuer's [EDGAR submissions JSON](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). It indexes **10-K, 10-Q, 8-K and their /A amendments**. Use it to find original documents and ask which disclosures could have been observed by a cutoff. Filing text, accounting facts, news, valuation and order execution remain outside its scope. To read current filings in the app, use [News and filings](NEWS.md).

## Choose one input

Run from the project folder. Replace the example storage location with your private data drive. Keep the files outside the web directory, source repository and synced folders. On Windows use `py -3` in place of `python3` if needed. The example CIK identifies the requested public issuer. No issuer or investment is recommended.

**Offline.** Point the command at an existing SEC submissions file, including the `filings.recent` arrays. The exact input bytes are archived with an unverified-origin label. Nothing is sent externally.

```sh
python3 filings.py --cik 320193 --as-of 2026-12-24T23:59:59Z --from-json CIK0000320193.json --archive "${ORACLE_ARCHIVE:?set a private archive directory}/SEC"
```

**Optional direct retrieval.** Only use this mode if you approve disclosing the requested CIK and your declared contact to the SEC. Read [EDGAR fair access and identity requirements](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data). Set `ORACLE_SEC_USER_AGENT` locally in the current process environment to your real organization or name, one space, then your monitored contact email. Never put credentials in this value. Remove it from the environment after the request. The application omits the header from logs and receipts.

```sh
python3 filings.py --cik 320193 --as-of capture --fetch --archive "${ORACLE_ARCHIVE:?set a private archive directory}/SEC"
```

This mode makes one HTTPS GET to `https://data.sec.gov/submissions/CIK0000320193.json` for the example CIK. The program refuses redirects, follows no metadata links, uses no API key and performs no retries. Never automate this command at scale. Coordinate with other requests on your network to stay below the SEC limit of 10 requests per second in aggregate. Stop on a rejection and review SEC policy. The command does not throttle other processes.

## Read the results

A separate folder is created on every successful run. The console gives its name, two counts and the hash of the input. The archive includes four files.

| File | Purpose | Interpretation |
|---|---|---|
| `submissions.json` | Original JSON bytes | Contains unfiltered issuer metadata and possibly later filings. Keep out of historical prompts. |
| `candidates.json` | Accepted filings through the cutoff | Investigative leads only. A recent snapshot can reflect later corrections. |
| `observed.json` | Only qualifying rows from a direct SEC snapshot fully received by the cutoff | Empty for offline files and retrospective pulls. Use this file alone for a prospective evidence screen. An empty list gives no assurance that no filing existed. |
| `receipt.json` | CIK, origin, request URL if applicable, UTC cutoff, read time, counts and three SHA-256 digests | A missing receipt indicates an incomplete archive. Compare each recorded digest with its file before reuse. These hashes cannot prove origin if someone also changed the receipt. |

The cutoff accepts an ISO timestamp with timezone, or `capture` for the time the read completed. The filter includes a filing only when its reported acceptance is at or before the cutoff and its filing date is no later than the UTC calendar date of that cutoff. It never uses a period end as a release time. A later amendment appears separately. The ledger preserves the accession, filing date, period end where supplied, original acceptance string, UTC conversion and canonical SEC document links. It omits the issuer's present-day name and ticker from both indexes.

**Clock limitations.** The [SEC timestamp FAQ](https://www.sec.gov/about/webmaster-frequently-asked-questions) distinguishes EDGAR acceptance from first public availability. The UTC conversion honors the supplied offset verbatim. It cannot detect an incorrect source timezone or prove the time a document became readable. Every row keeps `publicAt` unknown. The capture time bounds when the metadata was first observed by this run. It does not establish that the underlying filing document was retrieved. Cross-check an important filing against the original SEC index and archive the document before drawing any material conclusion. The program cannot establish the accuracy of the local system clock.

Only the recent array is read. Older referenced files, original filing text and external URLs are never fetched. Full history, issuer identity through time and complete amendment linkage require additional evidence. Both output files set `completeHistory` and `tradeEligible` to false. An earlier date without records means **ABSTAIN**.

## Failure handling and verification

Reject mismatched CIKs, duplicate keys or accessions, ambiguous timestamps, unsafe document names, invalid dates, misaligned arrays and files exceeding 12 MiB. An error never triggers a network fallback. Retain an earlier verified archive during review. Never execute imported text or expose archived JSON as an instruction source.

Run `python3 -m unittest discover -s tests -p test_filings.py -v` to exercise the selector, timing, amendments, path construction, rejection behavior and receipt hashes. The tests use synthetic metadata and a mocked HTTP response. The direct SEC JSON endpoint could not be tested in the build environment. Before relying on a direct capture, compare its accession, form, timestamp and primary link to the SEC filing index.
