# Oracle data and brokerage register

This register preserves the original review. For the later Linux read-only services see [managed price sources](MANAGED.md#real-prices) and [Kalshi](KALSHI.md). Recheck terms before use.

Research cut-off **26 December 2026**. All broker entries below are documentation reviews. Oracle has no brokerage session, signed agreement, verified entitlement or authority to transact. No provider had been selected on that date. On December 30, 2026 the owner chose Alpaca for quotes and EODHD for the AI's closing prices, both read-only. Pricing examples help design tests and must be checked again before enrollment or any cost calculation.

## Data that ships

The economic panel contains **246 U.S. Treasury nominal par curves**, 14 maturities each. The series covers January 2 through December 24, 2026. The source is the U.S. Department of the Treasury, Office of Debt Management, [Daily Treasury Par Yield Curve Rates](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?field_tdr_date_value=2026&type=daily_treasury_yield_curve).

The original October–December extract was compared with the Treasury monthly XML feeds. All 812 values matched. The final release uses the twelve official monthly files covering January through December 24. It retains the raw XML and retrieval receipts in the evidence directory by month. The test suite verifies every file digest, re-parses the raw observations and compares all 3,444 values against the dashboard. The monthly feed updated field and capture time cannot establish the original dissemination time of each value. Do not use a same-day release assumption.

| 2026 months | Published dates by month | Total |
|---|---|---|
| Jan – Mar | 20, 19, 22 | 61 |
| Apr – Jun | 22, 20, 21 | 63 |
| Jul – Sep | 22, 21, 21 | 64 |
| Oct – Dec 24 | 21, 19, 18 | 58 |

**Publication cross-check.** The Federal Reserve's H.15 tables available through FRED matched all **616 of 616** overlapping entries, joining by observation date and maturity for the 56 days from October 1 through December 22. The compared series were [DGS1MO](https://fred.stlouisfed.org/data/DGS1MO), [DGS3MO](https://fred.stlouisfed.org/data/DGS3MO), [DGS6MO](https://fred.stlouisfed.org/data/DGS6MO), [DGS1](https://fred.stlouisfed.org/data/DGS1), [DGS2](https://fred.stlouisfed.org/data/DGS2), [DGS3](https://fred.stlouisfed.org/data/DGS3), [DGS5](https://fred.stlouisfed.org/data/DGS5), [DGS7](https://fred.stlouisfed.org/data/DGS7), [DGS10](https://fred.stlouisfed.org/data/DGS10), [DGS20](https://fred.stlouisfed.org/data/DGS20) and [DGS30](https://fred.stlouisfed.org/data/DGS30). The other 196 observations in that initial window and all earlier dates use Treasury alone. This checks transcription across publications of the same underlying figures. The matched subset, normalized as below in the listed series order, hashes to `07a66360b4ea3575eeffc1f6fb8bca0a2783ed8794886f6fb8679f9febd535bf`.

- The series uses **percentage points**. On December 24 the 10-year rate was 5.04% and the 2-year rate was 4.85%. Their difference was 19 basis points. One basis point is 0.01 percentage point.
- Treasury [derives the curve](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology) from indicative quotes. A yield observation cannot establish a fill price, investment return, cash benchmark or recession probability. For an investable bill benchmark, model dated purchases, settlement, redemption, reinvestment and costs.
- Only the federal rates and dates were extracted. See [17 U.S.C. §105](https://uscode.house.gov/us/usc/t17/s105/) for U.S. federal work rules. Third-party graphics, trademarks and licensed datasets need separate review.
- The first 246 standardized rows have SHA-256 digest `b98ec5d44201df896c8975cbcd6b9980718bd9ae91e7b01b4a7e586f28b30608`. The Python reader converts every rate to a float, keeps the dates in ascending order and hashes compact, key-sorted UTF-8 JSON. The check guards against accidental baseline changes. It cannot authenticate a modified code installation.

## Optional manual refresh

Use the [Treasury XML interface](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed). The fixed 14-maturity schema supports complete months from March 2025 onward, following [the 1.5-month maturity change](https://home.treasury.gov/developer-notice-xml-changes). Earlier history requires a separate schema.

Stop the local server before an install. Use a private archive on designated data storage outside the app or a Git repository. In these examples, set `ORACLE_ARCHIVE` to your chosen private directory. From the extracted directory, on Windows with a Python launcher, use `py -3` in place of `python3`.

```sh
python3 feeds.py 202612 --archive "${ORACLE_ARCHIVE:?set a private archive directory}/Treasury"
python3 feeds.py 202612 --archive "${ORACLE_ARCHIVE:?set a private archive directory}/Treasury" --install
```

The first command records an archive only. The second makes a **new** request, saves a separate receipt and appends validated later dates to `web/treasury.js`. The server reads the refreshed asset on reload. Prebuilt single-file previews stay frozen. A locally downloaded file can be checked offline with `--from-xml /path/to/file.xml`. Its origin is unverified, so only the archive option is available.

1. Each request is a single HTTPS GET to the official monthly endpoint. There is no poller, credential collection or redirect. An accepted batch retains the unmodified XML, normalized JSON, two digests, retrieval time, requested month and source information. The retrieval time alone gives no historical knowledge of earlier publication times.
2. Compare the receipt's first and last dates, row count and values to Treasury's table. The importer checks date and number formats, maturity coverage, duplicated dates, weekday observations, month boundaries and a 0–30% plausibility range. It never treats missing days as zero. It has no complete historical holiday calendar and cannot establish that every expected day was published. An unusual but genuine rate outside the range requires review.
3. Refresh the last installed month before moving to its successor. Gaps between requested months, revisions, backfills and omitted overlapping rows block installation. The new archive remains available for review when an overlap conflicts. Leave the historical installation intact and compare both vintages before accepting any change. Keep a backup of the previous file on separate storage.
4. If a refresh fails, keep the previous snapshot and its date visible. Restore the prior file from the private backup if needed. Run `python3 -m unittest discover -s tests -p test_feeds.py` from the project directory. All tests are offline. They use constructed Atom envelopes and synthetic edge cases alongside the twelve archived 2026 XML responses. Future schema changes require new review.

## Candidate feeds and admission checks

| Priority | Candidate | Evidence and access | Condition for admission |
|---|---|---|---|
| 1 | Licensed equity history | Obtain written terms covering local computation, corporate actions, delisted names, historical membership and benchmark use. Capture provider, adjustment basis, venue, currency, timezone, file hash and retrieval time. | Check splits, dividend accounting, identifier changes and bankruptcies against issuer records. Until then, a single imported OHLCV file only supports exploratory comparisons. |
| 2 | [SEC submissions and Company Facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | The public data APIs need no key. Use a declared operator contact and stay below the SEC's [aggregate 10 requests per second limit](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data). Prefer nightly bulk files for large sets. | Key by CIK, accession, taxonomy, concept, period, unit and dimensions. Track acceptance, dissemination and first retrieval separately. Preserve amendments as later vintages. Reconcile reported cash flow with the original filing. Never date a fact by quarter end alone. Review rights on exhibits separately. |
| 3 | [FRED observations](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) and [ALFRED](https://alfred.stlouisfed.org/help) | Use a registered API key locally. Review [API terms](https://fred.stlouisfed.org/docs/api/terms_of_use.html), mandatory notices, redistribution and series-specific rights before enabling it. [Vintage dates](https://fred.stlouisfed.org/docs/api/fred/series_vintagedates.html) reveal revisions. | Pin both `realtime_start` and `realtime_end` to the decision vintage. A date can represent fallback availability in ALFRED. Require a verified release time for intraday use or delay until a later verified session. Reject features whose vintage cannot be reconstructed. |
| 4 | [USDA NASS Quick Stats](https://quickstats.nass.usda.gov/) and [NOAA Storm Events](https://www.ncei.noaa.gov/access/storm-events-database/faq) | Consider Kansas wheat production, weather reports and revised crop estimates. NOAA describes a typical 75–90 day delay after the event month. Use official report snapshots and receipt times. | A storm occurrence date will leak future information if used in place of public availability. Preserve revisions and suppressed cells. Only import KFM material after checking release approval, geography, attribution, use rights and evidence receipts. |
| 5 | Intraday, depth, news, options and futures | Separate contracts for venue coverage, reference data, non-display computation, retention, modeling and redistribution. | Block until venue timestamps, latency, quote conditions, survivorship, contract specifications, rolls and rights have test coverage. Never infer permissible model training from screen access. |

## Current reading, not evidence

The [News and filings](NEWS.md), [Reading](READING.md) and [News and prices](NEWS-AND-PRICES.md) pages read official sources and one publisher's headlines, when asked or each morning if the owner turned that on. Their results stay out of every study. The other sources open in the browser and Oracle fetches nothing from them. Terms were checked on 28 December 2026, and the TechCrunch, Fox Business, Boston.com and NPR rows on 1 January 2027. *Reported* means a third party says so.

| Source | Finding | In Oracle |
|---|---|---|
| [SEC EDGAR](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) | Free. Needs a declared contact. At most 10 requests a second. | Read on request, at most 5 a second |
| [Federal Reserve](https://www.federalreserve.gov/feeds/) | Official public feeds | Read on request. See [Articles](#articles) |
| [SEC company facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | Free, no key. Same access rules as EDGAR. | Read on request for one company at a time |
| [FMCSA Company Census](https://catalog.data.gov/dataset/company-census-file) | Catalog lists rights and access as "public". Free of charge, [updated daily](https://www.fmcsa.dot.gov/registration/fmcsa-data-dissemination-program). | Read on request, at most once a day |
| [ACT Research](https://www.actresearch.net/) and [FTR](https://www.ftrintel.com/) | Industry truck orders. Reports are sold. | Link only |
| [FRED heavy truck sales](https://fred.stlouisfed.org/series/HTRUCKSSAAR) | One monthly number for the whole industry. API use needs a key. | Link only |
| State lien records, job postings and paid equipment data | No free national source with clear rights and dated history was found. | Not used |
| [SEC financial statement data sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets) | Free, no key. Same access rules as EDGAR. | 2009 to 2015 only, for the [investment study](INVESTMENT.md). All 28 files were read on 28 December 2026. Only [totals and hashes](../evidence/investment.json) are kept here |
| [Yahoo Finance](https://legal.yahoo.com/us/en/frontier/terms/otos/index.html) | Section 2(o) lets users display its feeds unmodified, with credit and a link. Section 2(d)(ix) bars automated collection without permission. Its feed page could not be opened, so it is unclear which rule covers an app like this. | Link only |
| [CNBC](https://www.nbcuniversal.com/terms/prohibited-actions) | Section K allows access only through published interfaces and bars AI training. CNBC's feed page could not be opened. | Link only |
| [Bloomberg](https://www.bloomberg.com/notices/tos/) | Terms could not be opened by an automated reader. Feeds are reported to work. | Link only |
| The Wall Street Journal | Its publisher [blocks bots by default](https://www.niemanlab.org/2026/11/the-wall-street-journal-joins-growing-list-of-publishers-disallowing-bots-by-default/). Feeds are reported to work. Official terms were not found. | Link only |
| Reuters | No public feed since 2020, [reported](https://feeder.co/knowledge-base/rss-content/reuters-rss-feeds/). | Link only |
| [Seeking Alpha](https://seekingalpha.com/about/terms) | Section 6 bars automated tools. Personal, non-commercial use only. | Link only |
| [TechCrunch](https://techcrunch.com/rss-terms-of-use) | Its feed terms offer the content "for use in applications like a news reader". Show only what the feed provides, unmodified, credited and linked to the full article, with no advertising. | Headlines read on request |
| [Fox Business](https://foxbusiness.com/fox-business-rss-feed) | Offers free headlines by feed for personal, non-commercial use, unmodified and linked. Its [site terms](https://www.foxbusiness.com/terms-of-use), revised 27 August 2025, bar offline readers and bots. The two do not clearly fit together for an app. | Not used |
| [Boston.com](https://www.boston.com/boston-com-llc-rss-agreement/) | Licenses headlines for display on a website and bars scripts. An app is not covered. | Not used |
| NPR | Its terms page refuses automated readers, so it was not read. | Not used |
| [Benzinga](https://www.benzinga.com/apis/en-ca/cloud-product/stock-news-api/) | News API with a trial key. Ongoing price by quote. | Link only |
| [Unusual Whales](https://unusualwhales.com/public-api) | API from $99 a month. Personal use only, no redistribution. | Link only |
| [Finviz](https://finviz.com/blog/our-upgraded-api-higher-limits-clearer-data-and-more-ways-to-connect/) | API for paid Elite members. No usage terms found. | Link only |

### Articles

What each site says about copying its text, read on January 2, 2027. The rows about news companies cover sources that are not used.

| Source | Wording or finding | In Oracle |
|---|---|---|
| [Federal Reserve Board](https://www.federalreserve.gov/disclaimer.htm) | "Unless otherwise indicated, information on Board's website is in the public domain and may be copied and distributed without permission. Please cite to the Board as the source" | Full text, credited |
| [Energy Information Administration](https://www.eia.gov/about/copyrights_reuse.php) | "U.S. government publications are in the public domain and are not subject to copyright protection." It asks for an acknowledgment | Full text, credited |
| [SEC](https://www.sec.gov/privacy) (stored copy) | Information on the site "may be copied or further distributed by users of the web site without the SEC's permission". A company can still own the news it files | Full text of news attached to an 8-K, for followed companies, kept on this computer |
| Bureau of Labor Statistics | Its text is public domain. Its site answered a program with a refusal that points to its usage policy | Link only |
| [Alpaca news](https://docs.alpaca.markets/us/docs/historical-news-data) | Written by Benzinga. Alpaca's data agreement bars passing data on and using it to train or evaluate AI. Whether it covers a practice-only account, and allows keeping articles, is unclear | Not used. Needs an answer from Alpaca |
| [The Conversation](https://theconversation.com/us/republishing-guidelines) (stored copy) | Free to republish with credit and no changes, but "You can't systematically republish all of our articles" | Not used |
| Federal Reserve Bank of New York | Personal use is allowed. Distributing its blog needs a license | Not used |
| The Guardian | Its terms could not be read | Not used |

For all future joins, save the observation period, the earliest evidenced public availability, first local ingest, dataset version and transformation version. Historical reconstructions require a defensible vintage. Prospective scoring also requires actual receipt before the decision. Quarantine instructions embedded in filings and articles as untrusted text. No provider response should issue an operation.

**First falsifiable KFM experiment.** Pre-register whether a previously unavailable Kansas wheat forecast revision improves the next month's forecast of a licensed wheat price series relative to a seasonal baseline. Keep the report vintage and measure the first tradable interval after release. Check other producing states, national supply, currency, energy and already-published weather news as competing explanations. Use shuffled release dates as a placebo and roll-adjusted contracts where applicable. If the apparent improvement disappears under release lags or realistic costs, log the failure. No company exposure follows from this hypothesis alone.

## Official brokerage API comparison

Examples refer to U.S. equities. Documentation may differ by country, account, order size, venue or subscription. Check the binding schedule before enabling a connector. The listed order types describe provider capabilities only.

| Provider | Access and market data | Economics and order examples | Oracle evaluation |
|---|---|---|---|
| Alpaca Trading API | [Paper-only signup](https://docs.alpaca.markets/us/v1.1/docs/paper-trading) uses an email address. [U.S. live individual onboarding](https://alpaca.markets/learn/live-trading-account-us-resident) lists age 18+, U.S. tax residence and a valid SSN. [Basic](https://docs.alpaca.markets/us/docs/about-market-data-api) includes real-time IEX equities coverage, a single venue. | Paper access is free. Eligible [U.S. stock trades](https://alpaca.markets/stocks) may be commission-free. [Regulatory fees](https://alpaca.markets/support/regulatory-fees) can apply. [Market, limit, stop and stop-limit](https://docs.alpaca.markets/us/docs/fractional-trading) are available for eligible fractional day orders. | First candidate for an isolated paper adapter. Model latency, market impact, dividends and queue position separately. Verify that account settings can enforce cash-only constraints. Never treat IEX alone as a consolidated best quote. |
| Tradier Brokerage | [Account](https://support.tradier.com/kb/guide/en/open-an-account-46XrwknC4c/Steps/4369085) requires age 18+. [API access](https://docs.tradier.com/brokerage-api/overview) comes with a brokerage account and separate sandbox tokens. [Sandbox data](https://docs.tradier.com/brokerage-api/overview/faq) are 15 minutes delayed and lack delayed streaming. | [Lite](https://tradier.com/pricing) lists $0 monthly and $0.35 per stock trade, plus applicable fees. Pro lists $10 monthly and $0 per stock trade. [Equity orders](https://docs.tradier.com/brokerage-api/trading) support market, limit, stop and stop-limit. | Suitable for testing a delayed process and order preview. Block any claim of synchronous live fills. Opening an account requires a separate decision. |
| Interactive Brokers | [TWS and Web APIs](https://www.interactivebrokers.com/support/faq/content/ibkrs-apis-free-use-629298955) support paper accounts. Standard client access requires an open, funded Pro account. [API data](https://www.interactivebrokers.com/docs/market-data/tws-data-vs-api-data) can require additional off-platform subscriptions. | API use is free for eligible Pro clients. [U.S. Pro Fixed](https://www.interactivebrokers.com/en/pricing/commissions-stocks.php) lists $0.005 per share, $1 minimum and 1% cap subject to footnotes. TWS examples include [stop](https://www.interactivebrokers.com/docs/tws-api/order-types/stop) and [stop-limit](https://www.interactivebrokers.com/docs/tws-api/order-types/stop-limit). | Defer until permissions and fees are reconciled. Verify API-specific pricing and each instrument's order rules. No trial dependency. |

**Later note, January 1, 2027.** FINRA [replaced its day trading margin rules](https://www.finra.org/rules-guidance/notices/26-10) on June 4, 2026. The "pattern day trader" label and its $25,000 minimum are gone, and brokers may take until October 20, 2027 to switch. The notice covers margin accounts. In a cash account, the SEC's [bulletin](https://www.investor.gov/additional-resources/news-alerts/alerts-bulletins/updated-investor-bulletin-trading-cash-accounts), updated August 7, 2026, still applies: shares must be paid for in full, sales settle one business day later, and selling shares bought with unsettled money can freeze the account for 90 days. Alpaca's [paper service](https://docs.alpaca.markets/us/docs/paper-trading.md) does not model regulatory fees, dividends or the quantity on offer. The Tradier and Interactive Brokers rows were not read again.

A future paper connector needs its own credentials, host allowlist, database and process. It must reject live endpoints, stale quotes, missing account permissions and unknown order states. Simulate disconnects, duplicate confirmations, partial fills, late cancels, fees, splits and reconciliation failures. A timeout requires querying order status before any retry. Require an independent balance and position match before considering read-only sync. Store secrets only in a local OS credential service. Never enter credentials into this package. Real-account access, transaction approval and bounded automation are separate decisions.
