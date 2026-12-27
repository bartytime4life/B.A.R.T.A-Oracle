# Financial ghost registry · Phase 30C-2B-15

**ABSTAIN** on investments. [Protocol](GHOST-DESIGN.md) and [v12 population](CHRONOLOGY.md). Operating recovery here means positive directly reported operating cash flow in the next fiscal Q1. A nonpositive result is not bankruptcy. All study inputs end before 2016. No order, brokerage, credential, Kalshi or model promotion path is used. The larger application contains separate datasets and unchanged optional provider functionality.

## What changed

| Measure | v12 | v13 |
|---|---:|---:|
| First signals, distinct CIKs | 1,574 | 1,574 |
| Positive | 235 | 241 |
| Nonpositive | 878 | 900 |
| Unknown | 461 | 433 |
| Complete training | 613 | 628 |
| Complete evaluation | 377 | 386 |
| Industry interval, model minus frequency | −0.01102 to +0.00211 | −0.01083 to +0.00298 |

26 confirmations came from missing quarter matches and two from unresolved cash flow. The 28 recovered targets include 19 training and nine evaluation labels. Four new training labels still lack a cash input. The signal population, protocol and original labels remain unchanged. The four lead groups yield 1/94 Form 15 or 25 cases, 9/169 late notices, 18/191 periodic leads and 0/7 with no selected entry.

### Source and classification policy

Original [SEC filings](https://www.sec.gov/Archives/) are inspected locally, with [SEC access rules](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) and [statement extract limitations](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets). This change includes hashes, numerical facts, citations and derived annotations only. No raw filings or private account information. No blanket license for text, exhibits, prices or unrelated third-party feeds is assumed.

The registry includes all 461 unknowns. 313 had at least one candidate quarterly or event filing under the search rules. 148 had none. Inspect 133 existing unresolved follow-ups plus 141 further 10-Q leads found 306–448 days after signal acceptance. For 94 previous Form 15/25 leads, inspect up to two recent 8-K filings in the preceding 24 days including the index day. These are search windows only. Of 96 event documents one was excluded by timestamp. The 370 documents are not independent cases. Absence within these windows is inconclusive.

Only original 10-Q reports with an eligible consolidated USD US GAAP CFO context and a separately reviewed displayed amount qualify. Check CIK, accession, acceptance cutoff, next fiscal year, period gap, 77–105 day duration and printed amount including signs and scale. The statement ledger uses one-based HTML table, row and numeric column ordinals. The header and scale review is manual. The parser independently rechecks the number against XBRL. These are two representations in one filing, not independent sources. Alternate tags, missing consolidated contexts and incompatible fiscal periods stay unresolved. A second candidate blocks resolution unless clearly a different quarter. Unique means unique among screened submissions. Revisions outside the search window and prior extract corrections remain limitations.

For [0001491487-13-000010](https://www.sec.gov/Archives/edgar/data/1491487/0001491487-13-000010.txt) the displayed and structured amounts differ by one dollar. [0001017110-15-000016](https://www.sec.gov/Archives/edgar/data/1017110/0001017110-15-000016.txt) has opposite signs. Both stay unknown. The literal instance-count category includes missing and multiple instance documents. The fiscal-change bucket includes non-Q1 candidates.

### Corporate events and shareholder terms

Curated 8-K readings linked to source hashes document 27 completed mergers or acquisitions and seven reported Chapter 11 cases. Six petitions followed the signal. Dynegy Holdings had already filed in 2011. Its parent's later petition must not be assigned to it. Disclosures can report earlier events. Missing dates are explicit. These observations are retrospective, neither failure-rate estimates nor proof of why an issuer disappeared. No automatic classification of effective deregistration, completed exchange removal or actual shareholder settlement from a notice.

The calculator multiplies eligible whole shares by four documented gross cash terms using integer cents. No estimation of eligibility, taxes, costs, replacement shares, realized settlement or net return. No historical starting-dollar conversion without a verified price and security chain. Blank evidence stays unknown.

### Scientific review

| Sample | Frozen model | Frozen frequency | Refit model | Refit frequency |
|---|---:|---:|---:|---:|
| Original 377 | 0.160005 | 0.164366 | 0.159923 | 0.164255 |
| Expanded 386 | 0.162048 | 0.165996 | 0.161979 | 0.165908 |

Lower Brier loss is better. On 386 pairs, skill versus refit frequency is 2.37%, ROC AUC 0.606, average precision 0.277, calibration intercept −0.376 and slope 0.766. The issuer interval is −0.00997 to +0.00235. Neither bootstrap includes training uncertainty. Of 81 positives the 50% rule missed all. The original training prevalence threshold yielded 60 true positives, 184 false positives, 21 misses and 121 true negatives. Remaining unknown forecastable cases admit paired differences from −0.02613 to +0.03021. No reliable improvement. The reused 2014 evaluation cannot validate a strategy across time regimes.

An exploratory independent SciPy refit gives Brier 0.161800 for cash/assets alone, 0.165959 for CFO/assets and 0.161979 together. No clear incremental benefit. Evaluation missingness was 83/261 below 10% cash/assets and 110/318 at or above, with 29/82 missing among issuers without cash values. This split cannot establish selection on financial weakness or justify weighting. No claims about causal missingness, bankruptcy prediction, investment returns, hardware speed or AI accuracy.

## Run and verify

With Python 3.12 from the project directory, run the following commands with actual paths on approved local storage. Use a separate volume for closed backups. No GPU is required.

```sh
python ghost.py Oracle-Ghosts.sqlite
python ghost.py Oracle-Chronology.sqlite --create new.sqlite
python ghost.py Oracle-Chronology.sqlite --inventory
python ghost.py Oracle-Chronology.sqlite --originals /data/filings --indexes /data/indexes --create reviewed.sqlite
python ghost_check.py reviewed.sqlite
python -W error -m unittest discover -s tests
node --test tests/*.cjs
python build_preview.py preview.html
```

The plain build verifies v12 and refits from pinned derived evidence. Original review additionally requires all 370 named SEC submissions and the 24 indexes from v12. The optional --download DIRECTORY flag uses the existing SEC downloader, which transmits an identifying SEC_CONTACT supplied locally. Network is off by default. Only use approved directories and authorized SEC access. Existing verified files are skipped. Changed files are quarantined. No confidential contact details belong in Git. The optional numerical check requires NumPy and SciPy. Exact floating point reconstruction may depend on Python version. For restoration compare whole-file hashes and run the verifier on the copy.

New SQLite tables ghost_case and ghost_study store CIK-keyed investigations and aggregate statistics. ghost_documents lists accession receipts. ghost_targets joins the original y with confirmed additions without overwriting known labels. This entire layer is retrospective. Use the v12 feature-only export for blind work. The database and dashboard are not secrets stores. The static preview works offline except external source links.

Optional public-repository pre-commit checks use git config core.hooksPath .githooks after reviewing the script. They require the project owner's no-reply commit identity and inspect staged file paths and patterns. Manually review patches, binary or encoded artifacts and commit metadata. Automated checks alone cannot guarantee privacy.
