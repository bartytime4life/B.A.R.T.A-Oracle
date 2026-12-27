# Distress warnings and subsequent capital

Open **Disclosure lab** in the local app or offline preview. Source links in the first table open the annual performance report and the earlier signal report. Export includes the preserved input values, links, hashes, identifiers, six-company calculations and classifications.

## Decision

ABSTAIN. Both screens underperformed across all five tested cost assumptions. The result does not establish a general effect. No change to live operations.

| Rule | Estimated 2024 return at 25 bp per side | Difference from passive |
|---|---:|---:|
| Buy and hold | −20.16% | — |
| Skip declining cash | −25.45% | −5.30 pp |
| Skip if both cash and operating flow fell | −26.71% | −6.55 pp |

Differences use unrounded calculations. Neither screen avoided Spirit or Avis Budget. Both missed JetBlue's gain. Omitting JetBlue reverses the first difference to +1.51 pp and reduces the second to zero. For the cash screen the range is −6.35 to −4.27 pp under independent half-unit rounding of the reported levels, holding costs fixed. This is not a confidence interval.

## Design and limits

Use the existing 11-issuer FY22 panel and the signs of changes versus prior-year cash and operating cash flow as filed in 2023. Freeze the rules before the hypothetical year-end 2023 allocation. Use six equal initial slots with no rebalancing and no reinvestment across companies. Value them at year-end 2024 using the ratio of printed issuer total-return index levels including dividends. These are later outcome disclosures, never inputs to either warning. Cost assumptions are 0, 10, 25, 50 and 100 bp per side. For a slot with initial capital 1 the invested terminal wealth is end / start × (1 − cost) / (1 + cost). Skipped slots hold non-interest-bearing cash. No leverage, taxes, or separate dividends. Costs approximate execution friction. No executable quote, actual fill, official auction, liquidation or continuous drawdown is inferred.

This is a delayed annual comparison conditional on outcome data. It cannot test immediate exits at filing time. Yellow and Proterra petitioned before entry. Delta and United had graph-only observations in the inspected performance sections. American lacked comparable signal data. No zero substitution. Exclusions can bias performance. The sample was selected retrospectively, with shared industry shocks and one holding period. Do not infer significance or promote a model. A later Spirit restructuring does not change the December 2024 valuation.

## Additional cases

Separate from that comparison, six additional issuers have petition and original prepetition annual filing receipts. The last annual filing before a known petition is selected with hindsight. These are descriptive case histories, unsuitable for estimating precision, recall or prospective lead time. SEC company facts are restricted to the report accession and annual dates. Rite Aid's missing flow comparison remains unknown. The retailer and transportation cases are not pooled into a single model.

Uber, Expedia and Booking Holdings moved from loss to profit on the operating line. DoorDash narrowed losses through FY24. The financial statements reflect the linked vintage. No conclusion about investor recovery follows from operating profit.

## Review scope and replay

The original 148 pending primary filings each have a dominant event disposition. The review ledger is keyed to the locked accession order. Every primary hash must match. The 226 local same-directory HTML exhibit links captured by the parser have individual receipts and automated topic screens. These checks do not certify credit terms, assign legal materiality, cover every external incorporation by reference or replace a line-by-line review of all exhibits. Governance and ordinary earnings reports can still contain significant information. Classifications do not enter trading rules.

    python quarterly.py --as-of 2026-12-27 --submissions /archive/quarterly
    python preservation.py
    python preservation.py /archive/annual /archive/quarterly /archive/capital

The first command reconciles unchanged accession, document URL, form and timestamp metadata into classified rather than pending on or after the review day. New or altered records stay pending. The quarterly hold remains. Replaying older cutoffs preserves the earlier backlog. The pinned metadata match alone cannot detect changed document bytes. Use the archive replay for content verification.

The annual directory uses SYMBOLsub for signal-panel SEC indexes. The quarterly directory contains the prior disclosure archive. In the capital directory use SYMBOLsub and SYMBOLfacts for additional issuers, SYMBOLevent for petitions, SYMBOLYYYY for original annual documents, SYMBOL24 for the six performance filings and ACCESSION_filename for local HTML exhibits. The extra submissions and company facts are from SEC data APIs. Follow [SEC access rules](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data). Keep source files on external storage outside Git. No original exhibit text or account information is distributed.
