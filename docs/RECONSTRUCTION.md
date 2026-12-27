# Quarter bridge · 30C-2B-10

**ABSTAIN** on strategy use. See the [locked design](RECONSTRUCTION-PROTOCOL.md), [v7](XRAY.md) and [findings](RECONSTRUCTION-RESULTS.md). The 2016+ holdout is closed. The database is retrospective. The replay masks later values within a selected case. Cohort membership, status filters, exports of studies and the full file contain future information. Never treat the screen as a live predictor.

## Local reproduction

Use Python 3.12+ and SQLite with JSON support. Start with a verified v7 database. Put complete EDGAR submission files in a separate data directory named by accession with .txt extension. Use filings.csv from the evidence package for exact URLs and SHA-256 hashes, or export the manifest from v8. Store raw data and backups on designated large volumes. No runtime network, credentials, cloud model or GPU required.

```
python xray_check.py v7.sqlite
python reconstruct.py v7.sqlite --sources FILINGS --create NEW.sqlite
python reconstruct.py NEW.sqlite
python -W error -m unittest discover -s tests
node --test tests/*.cjs
python build_preview.py preview.html
```

The target must be new. Copy the closed database to separate backup storage, restore under another name, compare file hashes and run the checker on that copy. Keep v7 as rollback. Local testing does not verify a physical backup device.

## Source register and boundaries

[SEC archive access](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) and [financial statement data sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets). Use official access policies, contact identification and rate limits for independent acquisition. Public accessibility does not establish an unrestricted license to redistribute filings or exhibits. Use numeric observations, citations and original document receipts. Do not publish cached documents. No paid feeds. Parser reads stored XML without executing instructions or resolving external references.

All identity and duration checks use the EX-101.INS instance and original SEC header. The v7 rounded period only acts as a guard. Reject nonprimary identifiers, segments, scenarios, non-USD units, ambiguous precision, amended records and incompatible fiscal calendars. Require exact taxonomy namespace equality. This conservative rule can exclude equivalent tags from successive taxonomies. Review such changes separately. The original acceptance time is EDGAR local time. The rounded v7 timestamp remains on the original signal.

## Data dictionary

- original_instance stores accession-keyed JSON. Includes source, receipt, parsed dates or error, and selected facts as arrays of start date, whole USD, decimals, context ID and taxonomy namespace. Instant facts have null starts.
- reconstruction_review stores every frozen signal, outcome eligibility, reason, exact periods where available, and per-line arithmetic. Incompatible metadata can be quarantined without proving a true accounting contradiction.
- flow_candidates contains arithmetic diagnostics, including rejected, conflicting and directly comparable lines. Join the review ledger for eligibility. For eligible CFO, Q2 = six-month YTD minus Q1. Sum the two half-unit rounding radii. For direct agreement add the direct half-unit too. An interval containing zero cannot establish a sign. No subtraction for shares, ratios or per-share facts.
- filing_revisions lists possible later amendments by CIK and rounded period. It cannot rule out undisclosed changes of scope. quarterly_trajectory separates reported and provisional changes. outcome_history separates E, F and G. economic_value_gate abstains for every case pending security and executable-price evidence.
- reconstruction_study stores the complete deterministic ledger, confusion matrices, Wilson intervals, missing extremes, grouped coverage, line-item comparisons and accounting reviews. policy_receipt links the design and compressed preview. The checker verifies both hashes and independently repeats the subtractions in SQLite. This shares the source extraction and cannot independently establish accounting equivalence.

```sql
SELECT accession,json_extract(doc,'$.url'),json_extract(doc,'$.sha256') FROM original_instance;
SELECT status,count(*) FROM reconstruction_review GROUP BY status;
SELECT concept,count(*),sum(consistent) FROM flow_candidates WHERE direct IS NOT NULL GROUP BY concept;
```

The primary engine is limited to the frozen Q1 → Q2 cohort. Additional line items are diagnostic, without semantic clearance. Q3 and fiscal Q4 expansion, broader trajectory models, issuer-level restatement and perimeter review, fresh local AI benchmarking, and executable shareholder returns remain open. No model approval, trading or automated background tasks.
