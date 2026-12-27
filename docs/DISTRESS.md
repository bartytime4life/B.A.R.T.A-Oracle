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
