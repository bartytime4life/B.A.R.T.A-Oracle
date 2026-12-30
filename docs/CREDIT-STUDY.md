# Secured parties and finance receivables

Open Physical economy and scroll to **Secured parties by state** and **Does equipment financing help?** These sections have fixed study dates, independent of carrier controls. Expand any outcome for annual forecasts or any issuer for source filings. Export study includes the inputs, acceptance times, filing accessions, comparisons, URLs and source hashes under creditStudy.

## Three independent filing samples

The state metadata declared PUBLIC_DOMAIN at review on 2026-12-26. The importer checks all four metadata records before downloading state records. Keep each sample separate. Filing dates do not establish when a filing was first available in an open data feed.

| State | Input and scope | Eligible distinct filings | Matched |
| --- | --- | ---: | ---: |
| Colorado | [Initial statements](https://data.colorado.gov/d/wffy-3uut) joined on file ID to [secured parties](https://data.colorado.gov/d/ap62-sav4). Two independent 50,000-row slices. Keep unique initial UCC rows and active, non-assignor organization additions. | 1,169 | 22 |
| Connecticut | [Lien filings](https://data.ct.gov/d/xfev-8smz). 50,000 rows. Original financing statements with OFS classification and matching original/filing IDs. Older lapsed records are omitted by source policy. | 15,189 | 320 |
| Oregon | [Previous month](https://data.oregon.gov/d/snfi-f79b). 4,533 rows for November 2026. Select original UCC filings with an organization in the secured-party role. | 1,633 | 60 |

Count distinct filing IDs in each jurisdiction. A multi-party filing could appear under multiple names. The previous Colorado collateral sample uses another join. Never add its totals to this sample. The queries are capped and unordered. No statewide rates, national extrapolation or trend inference.

## Corporate evidence

Compare the entire organization name after normalizing case, whitespace, periods and commas. Allow only explicit aliases for Corporation and Corp. Reject spelling variations, agent suffixes and combined names. The 402 matching filings are candidates for manual review. A name alone cannot identify a specific borrower, asset, balance or loan date. No personal debtor or address fields are retained in the release.

| Secured party | Listed parent | FY2025 evidence |
| --- | --- | --- |
| Caterpillar Financial Services Corporation | CAT · Caterpillar Inc. | [10-K](https://www.sec.gov/Archives/edgar/data/764764/000076476426000007/cfsc-20251231.htm) |
| PACCAR Financial Corp | PCAR · PACCAR Inc | [10-K](https://www.sec.gov/Archives/edgar/data/731288/000119312526057047/pcar-20251231.htm) |
| Deere Credit, Inc. and John Deere Construction & Forestry Company | DE · Deere & Company | [Exhibit 21](https://www.sec.gov/Archives/edgar/data/315189/000110465925122321/de-20251102xex21.htm) |

The mapping describes ownership at disclosure. Do not project it across all filing dates. For the quantitative study, verify the ownership language in every included subsidiary annual filing. Deere is excluded from the study because this implementation requires aligned calendar years and an identical subsidiary financing tag.

## What the experiment tests

The state extracts do not provide usable historical vintages. The experiment instead tests a related SEC measure. Use 2011–2025 original 10-Ks for each parent and finance arm, with [Companyfacts and submissions](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) matched by CIK, accession and full annual USD duration. Growth in PaymentsToAcquireFinanceReceivables measures additional finance activity, including business beyond new equipment. Parent revenue uses Revenues. Earnings use ProfitLoss at CAT and NetIncomeLoss at PCAR. Interpret within issuer.

Use prior-year comparatives from the same accession. [Cat Financial changed presentation](https://www.sec.gov/Archives/edgar/data/764764/000076476413000005/cfsc-12312012x10k.htm) in 2012. Its original 2011 flow was $49.126 billion and the comparable 2011 figure was $17.058 billion. Mixing vintages reverses the apparent direction of growth to 2012. Preserve the exploratory cross-vintage gain in the export as a sensitivity check. This correction followed initial inspection, so there is no untouched holdout.

At the later SEC acceptance for year t, estimate the change from t+1 to t+2. This targets the first full calendar year after both filings. The future revenue denominator is used only for scoring the observed outcome. Each expanding ordinary least squares fit includes an intercept and one feature, financing growth. Require at least four training pairs with outcomes already filed. Fit each issuer and outcome separately. Flat predicts zero, repeat carries forward the latest disclosed annual rate and mean uses the same training outcomes as the fitted model. Score seven years per issuer, 2019–2025.

Mean absolute errors in percentage points follow. Revenue uses annual percentage growth. Earnings use the dollar change divided by previous-year revenue, which avoids dividing by near-zero or negative profits.

| Outcome | Flat | Repeat | Mean | Financing | Wins vs mean |
| --- | ---: | ---: | ---: | ---: | ---: |
| CAT revenue | 11.89 | 23.28 | 12.23 | 11.95 | 5/7 |
| CAT earnings | 3.48 | 6.57 | 3.72 | 3.79 | 3/7 |
| PCAR revenue | 17.92 | 26.67 | 18.51 | 17.26 | 3/7 |
| PCAR earnings | 3.57 | 6.23 | 3.71 | 3.36 | 3/7 |

**ABSTAIN.** Flat beats financing on both CAT outcomes. For PCAR, omitting one scored year at a time gives gains over the mean of 0.07 to 2.29 points for revenue and −0.09 to 0.57 for earnings. These are sensitivity ranges, not confidence intervals. The two selected survivors share shocks and the four comparisons have very few independent observations. No evidence of tradable returns or causality. Freeze the rule and collect future outcomes before reconsideration.

## Reproduction

Run from the repo with Python 3.12+. The bundled evidence allows offline re-estimation. The unit tests also independently derive all 28 forecasts using exact rational sums and perturb future outcomes to check leakage.

```sh
python3 -W error -m unittest discover -s tests -p test_credit.py
python3 credit_study.py "${ORACLE_ARCHIVE:?set a private archive directory}/credit-original"
python3 credit_study.py "${ORACLE_ARCHIVE:?set a private archive directory}/credit-new" --contact "${SEC_CONTACT:?set locally}"
```

The second command requires the 51 original files keyed by evidence/credit.json sources. The third requests a new private sample using a fresh directory and sends the declared contact only to SEC. Check available space in the selected directory and protect raw archives before downloading. State records may include personal information. Never commit the raw files. A changed release remains on hold for human review, even when the aggregates agree. No automatic promotion, model training service or broker route.
