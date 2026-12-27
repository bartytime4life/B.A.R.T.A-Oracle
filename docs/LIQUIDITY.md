# Distress radar · research release 25

The radar opens in the Intelligence menu. Select a company and annual filing, read the financing note, change assumptions, and expand Financial autopsy to reveal later events. Export study includes the selected settings, raw figures, source links, hashes, fold membership, predictions and metrics. The complete export contains future labels, so it is unsuitable as a blind feature matrix.

**ABSTAIN.** Results are descriptive. No approved prediction model, investment recommendation, order path or broker access. The financial outcome is the first identified Chapter 11 petition in the sampled period. Financing, technical default, cancellation of old shares and reorganization are separate event notes. They are not interchangeable labels.

## What changed

The primary rule compares each filing's reported cash with its comparative balance and the sum of contractual principal due during the next two fiscal years. An alert requires both a decline and principal above cash. A missing input forces abstention. Only annual aggregates from the balance-sheet date are used. The window for the outcome starts on the filing date, not the balance-sheet date. The gap between those dates matters.

| Operating companies · 365 days | Detected | False alerts | Excluded |
| --- | ---: | ---: | ---: |
| Falling cash | 4/4 | 24/62 | 8 |
| Operating cash outflow | 2/4 | 8/64 | 6 |
| First-year principal above cash | 1/3 | 5/33 | 33 |
| Two-year principal above cash | 3/3 | 8/34 | 37 |
| Both cash decline and two-year pressure | 3/3 | 5/34 | 37 |

On 34 reports with every comparison available, cash decline alone caught three cases with 15 false alerts among 31 comparisons. Two-year pressure alone produced seven. Requiring both produced five. Delta accounts for four of those five. Combining signals may filter some false alerts, but almost half the underlying panel lacks the required pair of maturities or cash figures. Proterra has a filing warning about default and going concern yet no complete maturity pair. If abstentions count as missed cases the joint rule covers 3/4. Lead times are 87 days for Hertz, 178 for Yellow and 283 for Spirit. They measure time since the selected annual report, not first public warning.

| Combined screen · days | Hits | Misses | False alerts | Correct negatives |
| --- | ---: | ---: | ---: | ---: |
| 30 | 0 | 0 | 8 | 29 |
| 90 | 1 | 0 | 7 | 29 |
| 180 | 2 | 0 | 6 | 29 |
| 365 | 3 | 0 | 5 | 29 |
| 730 | 3 | 2 | 5 | 27 |

Every row excludes 37 unavailable observations. Recall at 30 days is undefined. At 730 days more than one filing can precede the same petition. A filing without identified Item 1.03 through the horizon is a comparison, not proof of solvency.

For lenders the separate experiment measures cash divided by borrowings. It uses the 36 annual observations from [the original study](DISTRESS.md) and original acquisition censoring. On 21 complete, uncensored observations the old three-warning rule missed all three bankruptcies. Rising problem assets caught three with ten false alerts. Adding a declining cash/debt requirement caught just one with four false alerts. Reject that addition as a mandatory gate. Do not pool the lender and operating samples.

## Evaluation boundaries

- Twelve operating issuers, fiscal 2017–23 where available, ending before first petition. Exclude Proterra's 2020 predecessor shell. Public filings were selected retrospectively. Sector and two-year filing-period tables are sensitivity summaries, not validated regime estimates. Data filed for FY2024 onward are outside this experiment. The source snapshots include later records, so no claim of an untouched prospective holdout is made.
- Fixed financial indicators only. For each eligible held-out report, exclude its issuer and use reports more than 395 days older, requiring positive disclosures to precede testing. Skip one-class training sets. Reweight training by inverse issuer count. Logistic fits use 300 deterministic gradient steps at 0.8, unpenalized intercept, ridge coefficient 0.1 or zero. The unpenalized fixed-step estimate may not converge under separation. Model fitting is an exploratory diagnostic.
- Fifteen forward predictions, six test companies and two positive observations. Operating cash only ridge Brier 0.1199, expanded ridge 0.0979, expanded unpenalized 0.1109. Expanded ridge mean 19.4% versus observed 13.3%. Calibration is reported in aggregate only. The paired Brier change is −0.0220. A 2,000-draw percentile bootstrap resampling whole test issuers, seed 25, gives an exploratory 95% interval about −0.0642 to +0.0209. It does not account for overlapping training sets, sector shocks or selection. No performance claim.
- Altman and Ohlson scores withheld. No matched historical market equity and consistent specification for the manufacturing case, no vintage price-level normalization for Ohlson, and no validated common population across lenders, airlines and fleets. Never backfill missing fields with zero.
- Keep the 2008 cases separate. [Lehman Holdings](https://www.sec.gov/Archives/edgar/data/806085/000110465908059632/a08-22764_48k.htm) filed for Chapter 11 on September 15. [Washington Mutual Bank](https://archive.fdic.gov/view/fdic/3396/fdic_3396_DS8.pdf) entered FDIC receivership September 25. Its holding company was outside the bank receivership. Neither is scored as a comparable operating company.

## Evidence and replay

[SEC reuse guidance](https://www.sec.gov/files/about/webmaster-faq.htm) and [EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). Factual extracts only. No restricted identifiers or proprietary feeds. Annual XBRL facts require matching 10-K accession, end date, USD, and 350–378 days for annual flows. Comparatives come from the same filing. The original filing can recast prior numbers. Public API snapshot revisions are possible. Eight event filings and six 10-Ks have explicit text checks. Only selected reports have manually reviewed facility ceilings. No guarantee of access.

Run offline from the project root:

    python liquidity.py
    python -W error -m unittest discover -s tests
    node --test tests/quant.test.cjs tests/science.test.cjs
    python build_preview.py preview.html

For byte replay use python liquidity.py ARCHIVE with an archive root on designated storage. Place the response bytes from each sources entry in evidence/liquidity.json under ARCHIVE/sec25/KEY and lender raw reports under ARCHIVE/raw/KEY per evidence/asset-quality.json. Files are unmodified with no extension. Preserve original filenames and hashes. Changing SEC snapshots require separate review. Small extracts ship with Oracle. No scheduled polling, GPU or network required at runtime.

## Simulator limits

Reported cash is a starting proxy, never assumed verified unrestricted funds. Restricted figures can be current-only. Short-term investments, commercial paper and tagged borrowing capacity are shown separately. Only a reviewed amount can be included with a user-selected haircut. Annual operating cash less capital outlays approximates free cash flow. Hertz uses net fleet purchases plus gross nonvehicle capex. Asset sales, working capital timing and support payments make comparisons imperfect. The cash bridge uses whole USD and explicit scenario assumptions in the interface. Runway excludes principal. The annual gap includes principal. Neither is a dated default estimate. Missing capex, required debt balances or other scenario fields block affected calculations.

**Next validation** reconstruct historical quarterly borrowing bases, covenant headroom, exact refinancing dates and cash restrictions for the false alerts and bankruptcies. Add same-sector controls before opening a new holdout. Missing subannual maturity ladders, systematic collateral, supplier terms, facility cancellations, ratings transitions and dilution outcomes remain unresolved.
