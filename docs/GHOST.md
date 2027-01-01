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

## Last review of open scopes and shareholder terms

On January 1, 2027, the open box in [#47](https://github.com/bartytime4life/B.A.R.T.A-Oracle/issues/47) was turned into a list of 51 filings. An AI read the ones that the SEC's data did not already answer, once each. **No label, total or pinned file changes: 405 outcomes stay unknown.**

### 21 filings with an unclear scope

| Result | Cases |
|---|---|
| **The SEC's data gives one company-wide amount** (14). It is not used, because changing a label now would change a finished study. | Cellceutix −$710,314, Centenary −$14,614, Global Food Technologies −$445,248, HPIL −$122,328, Immobiliare −$9,320, Lithium Corp −$71,816, Nate's Food −$10,512, Neonode −$1,585,000, Non Invasive −$5,000, Retrophin −$7,333,433, Sichuan Leaders −$27,526, TX Holdings −$201,810 (continuing operations only), U.S. Rare Earth Minerals +$6,109, Xodtec −$69,236 |
| **The data and the page disagree** (2) | Cardigant by $1. GeneThera prints −111 where the data has +111. |
| **The page prints a dash** (2). No zero is assumed. | Inspired Builders, Technovative (formerly Horizon Energy) |
| **Joint filing with a parent** (2) | Laclede Gas itself shows −$15.6 million and its group −$34.1 million. For Summit Materials the page shows only the parent, −$61.5 million. The subsidiary's statement is in an exhibit that was not read. |
| **Wrong period** (1) | Quantum Materials gives nine months only |

### 30 events without shareholder terms

22 of the 23 mergers state what one common share received. Parts paid in shares depend on the buyer's price, so no dollar value is assumed.

| Company | Completed | For each common share |
|---|---|---|
| [Advanced Photonix](https://www.sec.gov/Archives/edgar/data/869986/0001437749-15-009726.txt) | 2015-05-08 | 0.31782 Luna share |
| [Allos](https://www.sec.gov/Archives/edgar/data/1097264/0001193125-12-381132.txt) | 2012-09-05 | $1.82. The extra right in the offer was declared worthless. |
| [ArthroCare](https://www.sec.gov/Archives/edgar/data/1005010/0000950103-14-003960.txt) | 2014-05-29 | $48.25 |
| [Avanir](https://www.sec.gov/Archives/edgar/data/858803/0001193125-15-008886.txt) | 2015-01-13 | $17.00 |
| [Bullion Monarch](https://www.sec.gov/Archives/edgar/data/1497246/0001548123-12-000278.txt) | 2012-08-17 | $0.11 and 0.45 Eurasian share |
| [CIG Wireless](https://www.sec.gov/Archives/edgar/data/1432754/0001144204-15-031707.txt) | 2015-05-15 | Nothing from the merger. Holders could ask for part of a separate fund. |
| [Coast Distribution](https://www.sec.gov/Archives/edgar/data/728303/0001193125-15-296289.txt) | 2015-08-19 | $5.50 |
| [Coca-Cola Enterprises](https://www.sec.gov/Archives/edgar/data/804055/0001341004-10-001684.txt) | 2010-10-02 | $10.00 and one share of the new company |
| [Entropic](https://www.sec.gov/Archives/edgar/data/1227930/0001193125-15-162607.txt) | 2015-04-30 | $1.20 and 0.2200 MaxLinear share |
| [Global Industries](https://www.sec.gov/Archives/edgar/data/895663/0001193125-11-327509.txt) | 2011-12-01 | $8.00 |
| [Goodrich](https://www.sec.gov/Archives/edgar/data/42542/0001193125-12-328867.txt) | 2012-07-26 | $127.50 |
| [ISTA](https://www.sec.gov/Archives/edgar/data/930553/0001193125-12-261683.txt) | 2012-06-06 | $9.10 |
| [MAP](https://www.sec.gov/Archives/edgar/data/1401923/0001193125-13-088005.txt) | 2013-03-01 | $25.00, given as the offer price |
| [Metals USA](https://www.sec.gov/Archives/edgar/data/1362491/0001193125-13-154150.txt) | 2013-04-12 | $20.65 |
| [Peregrine Semiconductor](https://www.sec.gov/Archives/edgar/data/880177/0000880177-14-000171.txt) | 2014-12-12 | $12.50 |
| [RF Monolithics](https://www.sec.gov/Archives/edgar/data/922204/0001193125-12-290959.txt) | 2012-07-01 | $1.78 |
| [Schawk](https://www.sec.gov/Archives/edgar/data/719164/0000913849-14-000246.txt) | 2014-07-29 | $11.80 and 0.20582 Matthews share |
| [Silicon Image](https://www.sec.gov/Archives/edgar/data/1003214/0001193125-15-087452.txt) | 2015-03-10 | $7.30 |
| [Sport Chalet](https://www.sec.gov/Archives/edgar/data/892907/0001193125-14-314781.txt) | 2014-08-19 | $1.20 |
| [Timberland](https://www.sec.gov/Archives/edgar/data/814361/0001104659-11-051470.txt) | 2011-09-13 | $43.00 |
| [Volcano](https://www.sec.gov/Archives/edgar/data/1354217/0000950123-15-003061.txt) | 2015-02-17 | $18.00 |
| [World Heart](https://www.sec.gov/Archives/edgar/data/1024520/0001193125-12-332358.txt) | 2012-08-02 | 0.003 HeartWare share |

**GSI Commerce** is the exception: its filing points to the merger agreement without giving the amount.

None of the seven Chapter 11 filings states a payout. **Dendreon** warns that shareholders will likely receive nothing. **Cal Dive, Dynegy Holdings, Energy Conversion Devices, GMX, KiOR and K-V** do not say.

The terms are before tax and say nothing about when or whether a holder was paid. They are not added to the calculator above.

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
