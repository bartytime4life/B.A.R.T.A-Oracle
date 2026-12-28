# Investment and revenue protocol · 28 December 2026

Frozen before any outcome was computed and before any SEC data file was opened for this study. A change after data is opened needs a new dated protocol and a new result. This file is not edited.

## Question

Among US public companies, does unusually high capital spending in one fiscal year improve a forecast of the next year's revenue growth? This is not a test of stock returns.

## Data

- SEC financial statement data sets, the 28 quarterly packages from 2009q1 to 2015q4. No other package is accepted.
- Every record accepted on or after 1 January 2016 is refused. That includes any later filing that restates an earlier year.
- Hash all 28 files into a receipt before linking any outcome. The run refuses files that differ from the receipt.
- Use `sub.txt` and `num.txt` only. Ignore the `prevrpt` field, because it reveals later amendments.

## Companies and filings

- Form 10-K only, with a US business address. Leave out amendments and transition reports.
- Leave out SIC 6000 to 6999 (finance and real estate) and filings with no valid SIC code.
- If a company has several 10-Ks for one period, keep the first accepted. Ties go to the lower accession number.
- Use consolidated US dollar values under `us-gaap` tags, with no segment or co-registrant.

## Figures

All inputs to a forecast come from one 10-K, which is the signal filing for fiscal year t. Prior-year values are the comparatives printed in that same filing. Flows cover four quarters. Period ends must match the filing's period and the same month one year earlier.

| Measure | Accepted tags, in order |
|---|---|
| Revenue | `Revenues`, `SalesRevenueNet` |
| Capital spending | `PaymentsToAcquirePropertyPlantAndEquipment`, `PaymentsToAcquireProductiveAssets` |
| Depreciation | `Depreciation`, `DepreciationDepletionAndAmortization`, `DepreciationAndAmortization`, `DepreciationAmortizationAndAccretionNet` |
| Assets | `Assets` |

Use the first tag that supplies every year the formula needs. If that tag has conflicting values for a needed date, the measure is missing. A missing figure is never zero. Negative capital spending, and depreciation or assets at or below zero, are missing.

- **Signal 1:** capital spending ÷ depreciation, both for year t.
- **Signal 2:** capital spending ÷ assets for year t, less the same ratio for year t−1.
- **Last year's growth:** ln(revenue t ÷ revenue t−1).
- **Entry rule:** revenue of at least $10 million in both years.
- **Outcome:** ln(revenue t+1 ÷ revenue t). Both values come from the first 10-K for the period exactly one year later. It must be accepted after the signal filing.
- Limit growth and outcomes to −1 through 1. If revenue in t+1 is zero or negative, the outcome is −1. If revenue in t is zero or negative in the outcome filing, the outcome is missing.

## Dates

- The forecast date is the acceptance time of the signal filing.
- **Training:** signal filings accepted before 1 January 2014 whose outcome was also accepted before that date.
- **Scoring:** signal filings accepted from 1 January to 31 December 2014. Outcomes must be accepted before 1 January 2016.
- No model is refitted during scoring.

## Forecasts

Run each signal on its own complete cases. All forecasts for that signal use the same rows.

| Forecast | Rule |
|---|---|
| No growth | 0 |
| Last year | Last year's growth |
| Training median | Median training outcome |
| Growth groups | Median training outcome within five groups of last year's growth |
| Signal | Median training outcome within five groups of last year's growth and three groups of the signal |

Cut points come only from training rows, at sorted position ⌈n·k÷groups⌉. A value equal to a cut point goes in the lower group. A signal cell with fewer than 20 training rows uses its growth group instead. The growth groups forecast shows whether the signal adds anything beyond last year's growth.

## Scoring

The score is mean absolute error. For each signal, compare the signal forecast with the other four. That makes eight comparisons, and all are reported.

Resample two-digit SIC groups with replacement 10,000 times, seed 20261228. Fitted cells stay fixed. Two signals are tested, so each interval covers 97.5% (1.25% in each tail).

**Missing outcomes.** Count every signal row with no usable outcome and give the reason: no later 10-K in these files, a changed fiscal year, or a later 10-K without usable revenue. A company whose report arrived after 2015 looks the same as one that vanished. Then rescore with every missing outcome set to −1, then to 1, and then to the values that most hurt and most help the signal.

## What counts as failure

A signal passes only if all of these hold:

1. At least 300 training rows, 200 scored rows and 20 industry groups in scoring.
2. Its error is lower than each of the other four, and each interval lies above zero.
3. Its error is at least 2% lower than the best of the three simple baselines.
4. It still has the lowest error when all missing outcomes are −1 and when all are 1.

If rule 1 fails, the result is **insufficient data**. If any other rule fails, the signal **failed**. Either way the decision is **ABSTAIN**. A pass is also ABSTAIN and only supports a new study on unused data.

## Earlier use

Oracle's coverage study already read US filings in SIC 1000 to 5999 accepted from 2011 to 2015, including revenue and capital spending. Other studies name some companies directly. Report the share of scored rows inside that archive and the share whose company appears in committed evidence. The result is exploratory. Scores for rows outside both groups are described only and cannot change the decision.

## Known limits

Structured filings began with the largest companies in 2009 and reached the rest from 2011, so training leans toward large companies. Scoring covers one calendar year of forecasts. Revenue growth includes acquisitions and inflation. Several depreciation tags include amortization.
