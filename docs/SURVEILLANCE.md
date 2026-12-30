# Disclosure lab • research protocol and operation

Open Disclosure lab for the fixed historical study, recovery comparisons and searchable filing queue. Export evidence includes all rows, sources and the selected filters. The dashboard is pinned. A monitor run never promotes a filing into it.

## What the screen found

All four recent submissions snapshots matched the previous quarterly receipts on the December 26, 2026 cutoff. We screened all 148 pending primary documents (32 YELL, 27 JBHT, 59 SAVE and 30 PTRA). 84 had at least one topic hit. 64 had none. All 148 remain open for complete materiality and exhibit review. Look for negation, repeated risk language, superseded terms, links to exhibits and amended filings. Counts use normalized primary text including tables and potentially XBRL metadata. Added and removed topics compare adjacent queued documents within issuer and exact form. They do not compare identical sections or all intervening filings. A prior filing may have been on another topic.

Four evidence notes cover Spirit's conditional revolver extension, two stages of a single proposed aircraft sale and Proterra's cancellation of old common stock. The latter is accompanied by the confirmation order and effective date notice. Class 8 received no plan distribution. This is distinct from a prepetition exit price. Source URLs, acceptance times and receipts are in the release. No shareholder return or portfolio savings were estimated.

Carvana, Carnival and Royal Caribbean each crossed from an operating loss to operating profit during FY22–24 on the FY24 reporting basis. These are selected examples, excluded from predictions. Royal Caribbean's original FY22 loss of $763.976m differs from the later $766m comparative. Do not backfill the newer number. Reconciliation remains open.

## Validation limits

From the existing transport panel take exactly one Dec 31 2022 report filed during 2023 per issuer. Classify the next petition within 30, 60, 90, 180, 365 or 730 calendar days from filing. Use the prior-year comparator in that same report. Omit missing inputs or insufficient follow-up without imputing. The study reuses historical outcomes and is exploratory, with no untouched holdout. It is not an estimate for the listed universe. Short windows may have no events. False alarms are specific to the horizon.

On the same ten complete cash and cash-flow observations the 365-day cash-decline rule detected Yellow and Proterra with six false alarms. Requiring both declines detected Proterra, missed Yellow and falsely flagged JetBlue. AAL lacked usable cash input. The approximate Wilson 95% recall interval for the dual rule is 9–91%. Even the denominator for sensitivity is only two. At worst-case sensitivity 0.5 a normal-approximation planning target of ±10 percentage points at 95% needs about 97 independent events before clustering or selection adjustments. This is a precision target, not power for comparing paired models. Avoid selecting a winner across these screens. Model calibration, survival fitting, language signal lift and after-cost simulation are deferred pending independent events, date-matched controls and complete shareholder cash flows.

## Collector

Set `ORACLE_ARCHIVE` to a private directory outside the repository. Run one process per archive. Test offline with four raw SEC submissions files named SYMBOLsub.

    python monitor.py "${ORACLE_ARCHIVE:?set a private archive directory}/oracle.db" --local /path/to/indexes

To opt in, set ORACLE_SEC_USER_AGENT locally to your organization and real contact email. Invoke the following command from a local OS timer, e.g. hourly with a 24-hour success interval. No task is installed by default.

    python monitor.py "${ORACLE_ARCHIVE:?set a private archive directory}/oracle.db" --online --hours 24

Only submissions metadata is downloaded. The first scan includes all covered recent history, not just the 148. Subsequent scans de-duplicate issuer, accession and normalized metadata hash. SQLite retains separate scan records and original content-addressed snapshots. This is local storage, not tamper-proof media. Back it up while stopped. Inspect queue.payload as JSON, and join queue.sha to snapshots.sha. A repeated accession with different metadata creates a revision. Failures do not advance freshness. Delays are 1, 5, 30 seconds. A missed run catches up within the SEC recent window only. Old gaps need historical shards. Review ERROR and nonzero exit status. No polling between invocations or external notifications.

[SEC access policy](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) applies across all clients. Keep raw documents private and outside Git. The release contains factual observations, counts, links and hashes only. To replay, supply the four pinned indexes, each primary document named by accession, the two exhibits named plan and notice, plus CVNA, CCL and RCL indexes with sub suffix and 10-K files with year suffix (2024 for all, also RCL2022).

    python surveillance.py /path/to/archives

The terminal check verifies the canonical result against the pinned digest. A changed source needs review. No LLM or broker is invoked.
