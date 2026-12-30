# Financing growth and subsequent stock returns

**Reject the two-stock rule.** The apparent advantage over the broad market disappears when compared with holding both eligible names. This is a retrospective test on two selected surviving issuers. The failed borrower cases below do not correct that selection bias. Live trading remains disabled.

Open Physical economy → Does financing growth predict returns? The study has fixed dates independent of the carrier selection. Expand the annual comparison and jurisdictions or export the study JSON for exact inputs and source hashes.

## Historical filing coverage

Two corporate loan agreement schedules add eight jurisdictions to the existing CO, CT and OR samples. Dates below are the dates on which the exhibits appeared in EDGAR. A previous filing date cannot establish when the record became publicly accessible in bulk.

| Schedule | Disclosed | Filing years | Included |
| --- | --- | --- | ---: |
| [YRC Worldwide](https://www.sec.gov/Archives/edgar/data/716006/000071600614000006/yrcw-20131231xex1010.htm) | 2014-03-10 | 2000–2013 | 56 |
| [Casella Waste Systems](https://www.sec.gov/Archives/edgar/data/911177/000119312516739872/d69336dex101.htm) | 2016-10-17 | 2007–2016 | 70 |

| Jurisdiction | YRC | Casella |
| --- | ---: | ---: |
| Delaware | 24 | 16 |
| Illinois | 2 | — |
| Kansas | 13 | — |
| Maine | — | 10 |
| Massachusetts | — | 7 |
| New York | — | 29 |
| Oregon | 8 | — |
| Pennsylvania | 9 | 2 |
| Vermont | — | 6 |

YRC includes only rows labeled UCC. Omit follow-up assignments, amendments, continuations, terminations and tax liens. Hold Delaware 20135162830 because its printed 2014-12-30 date exceeds both search and disclosure dates. Casella includes 54 Caterpillar Financial and 16 Deere Credit name matches. Take only the first date and filing number in each selected entry. Deduplicate by state and number per schedule. Historical entities in these schedules may be affiliates or predecessors. No current lien or purchase is inferred. These are selected references in SEC exhibits, without independent state-registry confirmation. Dashes indicate missing coverage. No state frequency, prevalence, lead time or historical predictor can be derived from two disclosures.

## Matched comparison

Use [the original financing panel](CREDIT-STUDY.md). Rank CAT and PCAR by year-over-year growth of finance subsidiary PaymentsToAcquireFinanceReceivables, using each report's comparative figure. The measure is broader than equipment originations. For calendar year Y, require both Y−2 annual disclosures before December 1 of Y−1. Choose the higher growth issuer, hold for Y, and repeat. One unleveraged stock at a time. This deliberately concentrated research test has no order route. No UCC counts, future results or model fitting enter the ranking.

Extract each year's total return as the ratio of consecutive dividend-reinvested levels in issuer 10-K performance tables. Use the target year report for 2015–25 and the 2015 report for 2014. Later reports are outcome data only. These rounded levels are not tradable prices. Use the CAT filing's S&P 500 comparison and reject a disagreement over 20 bp with PCAR. The broad benchmark models index exposure with costs, without tracking error or fund expenses.

Begin with one dollar. For each rebalance solve for the investable amount after charges on absolute purchases plus sales. A full switch costs both sides. Charge entry and final sale even if unchanged. The equal-weight comparison restores 50/50 each year. The hold comparison starts 50/50 and drifts. Model combined commissions, spread and slippage with a flat assumption. Exclude taxes, liquidity constraints and partial fills. Dividends compound inside reported returns.

| Assumed cost each side | Higher growth | Annual 50/50 | Hold 50/50 | Broad proxy |
| --- | ---: | ---: | ---: | ---: |
| 0 bp | 15.72% | 16.80% | 16.80% | 13.54% |
| 10 bp | 15.65% | 16.78% | 16.78% | 13.52% |
| 25 bp | 15.53% | 16.74% | 16.75% | 13.49% |
| 50 bp | 15.34% | 16.67% | 16.70% | 13.44% |

Annualized, 2014–25. Four correct rankings in twelve, three switches. At 10 bp, 2,263 of 4,096 possible annual choice sequences matched or beat the rule under the same costs. This enumeration describes the realized sample. It is not a significance test. The two-name universe was selected retrospectively. There is no untouched holdout. The comparison does not establish that all equipment financing measures lack predictive value.

## Failed-company checks

Keep [Yellow / YRC](https://www.sec.gov/Archives/edgar/data/716006/000119312523204370/d483482d8k.htm) and [Hertz](https://www.sec.gov/Archives/edgar/data/1657853/000110465920065674/tm2020858d1_8k.htm) in a separate panel. They filed Chapter 11 in 2023 and 2020 respectively. No automatic zero or final recovery is assumed. These issuers report borrower-side CapitalLeaseObligationsIncurred, which cannot substitute for lender cash outflows. Match calendar-year amounts to original accessions and apply the same Y−2 lag. Leave the 2011 YRC comparative unavailable because its XBRL duration starts on December 31, 2010.

Use executive compensation disclosures for year-end closing marks. The five price changes reflect 10 bp entry and exit, without distribution or rights adjustments. They cannot be pooled with total returns. Among the two rising-lease observations, YRC declined 6.53% in 2016 and Hertz rose 15.15% in 2019. Hertz's 2020 price change of −91.89% spans bankruptcy and uses the old equity's December close. No assumption of executable OTC liquidity. Yellow's final bankruptcy year is outside the available lease comparison. A future broader test needs comparable failed financing providers, complete point-in-time eligibility and verified terminal proceeds.

## Reproduction

Python 3.12+ with standard library. Use the bundled inputs for offline arithmetic. The tests also verify costs via rational closed-form calculations. The full historical replay takes 39 external files in addition to the earlier credit panel. Download only with an authorized SEC contact and a fresh directory on verified large storage.

```sh
python3 return_study.py
python3 -W error -m unittest discover -s tests -p test_returns.py
python3 return_study.py "${ORACLE_ARCHIVE:?set a private archive directory}/return-new" --contact "${SEC_CONTACT:?set locally}"
python3 return_study.py "${ORACLE_ARCHIVE:?set a private archive directory}/return-original"
```

The source manifest records the exact URLs and SHA-256 digests. Only reviewed EDGAR hosts are allowed. Changed files including evolving submissions and Companyfacts stop replay for review. Store raw materials privately, outside Git. Retain limited factual observations from free [SEC public filings](https://www.sec.gov/submit-filings/about-edgar). No full exhibits, licensed market feed, addresses or personal borrower records are redistributed.
