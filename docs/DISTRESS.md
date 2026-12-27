# Lender distress study · ABSTAIN

Physical economy → Can lender filings warn of bankruptcy? The export includes the inputs, filing URLs, dates, accession numbers, control tags, warning decisions and source hashes.

## Question and decision

For each annual filing, compare financing volume, year-end borrowings excluding deposits, and signed net operating cash flow with the preceding fiscal year. Warn only when the first falls, the second rises and the third falls. Equality is neutral. Measure Chapter 11 in days 1 through 365 after the SEC filing date using the event date on the bankruptcy 8-K. A completed acquisition inside that window ends observation and removes that row from scoring. The study has no execution path.

| Rule | Detected of 3 | False alerts of 31 |
| --- | ---: | ---: |
| All three | 0 | 0 |
| At least two | 2 | 16 |
| Financing down | 1 | 12 |
| Borrowings up | 2 | 19 |
| Operating cash down | 2 | 14 |
| Never warn | 0 | 0 |

The strict rule gave the same answers as never warning. Two warnings picked up CIT and DVI but also both censored acquisition rows. FINOVA had rising borrowings alone. The event occurred exactly 365 days after its annual filing. Counting 8-K filing dates moves FINOVA outside the window. No bankruptcy falls inside 180 days, so sensitivity at that horizon is undefined.

## What the data measure

The five selected exits each contribute two historical annual reports and a separate SEC event filing. The two surviving captive finance companies contribute 13 annual reports each for fiscal 2012–24. These are repeated, outcome-selected observations across different eras. The study cannot estimate population default probabilities, causality, out-of-sample skill or investment returns. Distress here is limited to Chapter 11. The comparison does not test UCC counts.

- CIT uses total new business. The 2008 long-term debt note shows $63,750.7m versus $63,723.1m. Add commercial paper of zero versus $2,822.3m to see a decline. The narrower definition produces one hit, which disappears with a 1% growth threshold.
- DVI reports growth in equipment financing contracts. The later definition includes placements. Add warehouse facilities to long-term debt. Compare signed operating cash even when both values are negative.
- FINOVA uses funded new business. Like CIT, its activities extend beyond equipment. Financial Federal uses the magnitude of receivable originations. Marlin uses lease and loan volume and then equipment cost, with long-term borrowings excluding deposits.
- Cat Financial and PACCAR Financial use payments to acquire finance receivables from the pinned credit experiment. Cat debt sums short-term borrowings and both long-term portions. PACCAR uses borrowed funds and then combined debt, referencing the preceding annual accession for opening debt from FY2014 onward. Its FY2014–17 cash tag covers continuing operations. The control screen checks for SEC Item 1.03 in the submissions window. Missing notices cannot prove financial health.
- Annual comparisons use the information printed at that filing, including recast comparative figures. Earlier reported values may differ. Filings are evidence of what management reported, with no assurance of accuracy. A decline could reflect disciplined underwriting, a change in funding mix or shrinking demand.

## Reproduction

Run `python distress.py` for offline scoring and `python -m unittest discover -s tests` for regression checks. Run `python distress.py PATH_TO_ARCHIVE` to rebuild and compare canonical bytes. The archive uses each key in the sources object of evidence/distress.json as a filename. Preserve original bytes, including the two legacy FINOVA submissions. SEC submissions and Companyfacts change over time. A fresh download may fail exact replay. Use [SEC fair access](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) for new reviews. Only factual extracts and provenance are committed. The manual pair checks verify printed strings, so accounting scope and event interpretation still require review.

Next validation requires a point-in-time roster of comparable lenders including non-failures from the same years, consistent funding definitions, manual event checks and an untouched later cohort. Keep this rule out of investment decisions.

## Asset quality extension · ABSTAIN

Do increases in net credit loss rates or problem asset rates precede Chapter 11? Compare the two figures in the same annual filing, in integer basis points. Look forward from the filing date under the same 365-day rule. Use the existing 36 observations plus 13 John Deere Capital annual reports filed in 2012–24. The Deere follow-up screen checks SEC submissions for Item 1.03, subject to the same limits as the other surviving lenders. The original three-warning study remains unchanged.

| Rule | Detected | False alerts among available comparisons | Unavailable | False alerts on the same 22 comparisons |
| --- | ---: | ---: | ---: | ---: |
| Loss rate rises | 2/3 | 19/31 | 13 | 14 |
| Problem rate rises | 3/3 | 18/35 | 9 | 13 |
| Both rise | 2/3 | 10/22 | 22 | 10 |
| Both rise at least 10 bp | 2/3 | 5/22 | 22 | 5 |

Two acquisitions remain excluded from all scores. For the last column restrict to reports with both comparisons available. Treat the 10 bp threshold as a sensitivity check chosen after inspecting the sample. It has no independent validation. FINOVA's loss rate fell while its nonaccrual measure rose. A flag is a reason to inspect the accounts. No result establishes earlier warning than another predictor, a trading advantage or a reliable estimate of default risk.

### Comparability audit

- CIT uses net credit losses and the nonperforming asset percentage in its financial statement notes. The 2007 note shows 2.20% while management's table shows 2.17%. The 2008 filing recasts the prior comparison to 0.90%. Neither prior-year figure is carried across filings.
- DVI uses on-book loss rates and managed delinquency rates. The 2002 comparative delinquency figure changes from the 5.2% originally reported to 5.6%. FINOVA uses managed write-offs and nonaccruals.
- Financial Federal uses its loss ratio and delinquent finance receivables. Marlin uses net charge-offs and delinquencies over 60 days.
- Cat Financial uses year-end past dues and the full-year retail write-off percentage through 2014. Later dollar losses are excluded. PACCAR uses portfolio net charge-offs and retail balances over 30 days past due. Missing or dashed loss comparisons in 2013, 2014 and 2021 remain unavailable. Signed recoveries are retained.
- John Deere Capital uses net write-off magnitudes relative to average balances. Only the 2021–24 reports contribute the extracted 30-day delinquency percentage. Earlier dollar totals are excluded. Payment relief and changes in portfolio scope can shift ratios.

Run `python asset_quality.py` to rescore or `python asset_quality.py PATH_TO_ARCHIVE` to verify an exact rebuild. In evidence/asset-quality.json each row gives a report URL, accession, SHA-256 and archive key. Store original annual document bytes in raw/KEY and the Deere submissions snapshot in jd under that archive. The original study supplies the other event labels. Release data store current and prior rates in that order. A missing pair is null. The dashboard reverses the order for reading. Review any changed hashes, text layouts and definitions before considering a new release. Next test liquidity and short-term refinancing pressure with contemporaneous comparison lenders and an untouched evaluation period.
