# Outside facts Oracle depends on

Oracle relies on fees, limits, terms and rules that other organizations set and can change. This page lists each one with its source, the day it was last read and the day to read it again. Other guides explain what Oracle does with a fact. This page says only what the fact is and when it was checked.

Nothing re-reads these pages automatically. When a fact changes, correct this page and the guide that uses it in the same change. Pages marked "stored copy" were read through a reader that can serve a copy some days old.

## Fees and limits

| Fact | Used in | Source | Last read | Read again |
|---|---|---|---|---|
| SEC sale fee: $20.60 per million dollars since April 4, 2026. It lasts until 60 days after Congress passes the SEC's budget for fiscal year 2027 | [Managed account](MANAGED.md), `holdings.py` | [SEC advisory 2026-2](https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2). New rates appear in the [list of advisories](https://www.sec.gov/rules-regulations/fee-rate-advisories) | January 1, 2027 (stored copy of December 20, 2026) | February 1, 2027, then monthly until the new rate is announced |
| FINRA sale fee: $0.000195 a share, at most $9.79, through 2028. Then $0.000232 and $11.61 in 2029, $0.000240 and $12.05 in 2030, $0.000249 and $12.50 in 2031, each from January 1 | [Managed account](MANAGED.md), `holdings.py` | [FINRA fee schedule](https://www.finra.org/rules-guidance/rule-filings/sr-finra-2024-019/fee-adjustment-schedule) | January 1, 2027 | December 1, 2028 |
| EODHD free plan: 20 calls a day | [Managed account](MANAGED.md) | [EODHD limits](https://eodhd.com/financial-apis/api-limits) | January 1, 2027 | April 1, 2027 |
| Alpaca: 200 requests a minute for each account | [Managed account](MANAGED.md) | [Alpaca support](https://alpaca.markets/support/usage-limit-api-calls) | January 1, 2027 | April 1, 2027 |
| Kalshi balance: one request a second on the Basic and Advanced tiers | [Kalshi markets](KALSHI.md) | [Kalshi balance page](https://docs.kalshi.com/api-reference/portfolio/get-balance) | January 1, 2027 (stored copy of October 26, 2026) | February 1, 2027 |
| New York Stock Exchange holidays in 2027: January 1 and 18, February 15, March 26, May 31, June 18, July 5, September 6, November 25, December 24. Early close at 1:00 PM on November 26 | Weekly work in the [managed account](MANAGED.md) | [NYSE hours](https://www.nyse.com/trade/hours-calendars) | January 1, 2027 | December 1, 2027 |

## Terms

| Fact | Used in | Source | Last read | Read again |
|---|---|---|---|---|
| EODHD: an individual may store and analyze its data for private, non-commercial use. Passing data on, showing it to others and sharing an account are barred. Terms updated December 30, 2026 | [Managed account](MANAGED.md) | [EODHD terms](https://eodhd.com/financial-apis/terms-conditions) | January 1, 2027 | February 1, 2027 |
| EODHD: a scheduled job is allowed for your own private use, within the plan's limits. AI tools may be used for your own analysis. Keys, downloaded data and anything that contains the data stay out of public places. Scoring an AI model is not mentioned | [Managed account](MANAGED.md) | [EODHD help page on AI tools](https://eodhd.com/help/ai-tools), undated | January 1, 2027 | February 1, 2027 |
| Alpaca data agreement, October 19, 2026: personal, non-commercial use. Passing data on is barred. Using it to train or evaluate an AI tool is barred. Data that comes through a brokerage account on the Basic plan stays under the customer agreement | [Managed account](MANAGED.md) | [Alpaca data agreement](https://files.alpaca.markets/disclosures/library/Alpaca+-+Market+Data+-+Master+Services+Agreement.pdf) | January 1, 2027 | April 1, 2027 |
| Alpaca customer agreement, version V26.2026.07: market data may not be reproduced, passed on, sold or used commercially. No AI rule in the pages that could be read | [Managed account](MANAGED.md) | [Alpaca customer agreement](https://files.alpaca.markets/disclosures/library/AcctAppMarginAndCustAgmt.pdf) | January 1, 2027 | April 1, 2027 |
| FINRA website terms, November 9, 2023: reading by a program, building a database and AI use are barred. Short interest would need FINRA's own data service and credentials | [Sources](SOURCES.md) | [FINRA terms of use](https://www.finra.org/terms-of-use) | January 1, 2027 | Before any FINRA reader is built |
| FINRA data service: public credentials cost $0 a month. Individual accounts are for personal or non-commercial use. Equity data terms last updated December 20, 2022 | [Sources](SOURCES.md) | [Fees](https://developer.finra.org/fees), [equity data terms](https://developer.finra.org/specific-terms-equity-data) | January 1, 2027 | Before any FINRA reader is built |
| TechCrunch feed: show items as provided, with the source named and a link to the full article | [Reading](READING.md) | [TechCrunch feed terms](https://techcrunch.com/rss-terms-of-use) | January 1, 2027 | July 1, 2027 |
| Federal Reserve Board and Energy Information Administration: text is in the public domain unless marked otherwise. Both ask for credit | [Reading](READING.md), `reading_sources.py` | [Board](https://www.federalreserve.gov/disclaimer.htm), [EIA](https://www.eia.gov/about/copyrights_reuse.php) | January 2, 2027 | January 2, 2028 |
| SEC: information on its site may be copied, and it asks to be cited | [Reading](READING.md) | [SEC site information](https://www.sec.gov/privacy) | January 2, 2027 (stored copy) | January 2, 2028 |

## Rules and services

| Fact | Used in | Source | Last read | Read again |
|---|---|---|---|---|
| Kalshi: on January 14, 2027 at 3:00 AM New York time the main trading address stops answering read requests. Reads must use `external-api-read.kalshi.com`, which Oracle already uses | [Kalshi markets](KALSHI.md), `kalshi.py`, `kalshi_balance.py` | [Kalshi changelog](https://docs.kalshi.com/changelog) | January 1, 2027 | January 15, 2027 |
| Kalshi: settled markets, trades and fills stay on the ordinary addresses for 35 days instead of 60, changing gradually from December 17, 2026. Older ones move to the historical addresses, which Oracle does not read | [Kalshi paper orders](KALSHI-PAPER.md) | [Kalshi changelog](https://docs.kalshi.com/changelog) | January 1, 2027 | February 1, 2027 |
| Kalshi: `expiration_time` was removed from markets on November 19, 2026. Oracle reads `expected_expiration_time`, which remains | `kalshi.py` | [Kalshi changelog](https://docs.kalshi.com/changelog) | January 1, 2027 | February 1, 2027 |
| Kalshi: one request for past prices covers at most 100 contracts and 10,000 periods | [Market odds](MARKET-ODDS.md), `kalshi.py` | [Batch candlesticks](https://docs.kalshi.com/api-reference/market/batch-get-market-candlesticks) | January 2, 2027 (stored copy of October 22, 2026) | February 1, 2027 |
| Kalshi: the agreement allows its data for a member's own trading there, and not for collecting, storing or sharing | [Market odds](MARKET-ODDS.md) | [Developer Agreement](https://assets.kalshi.com/Kalshi-Developer-Agreement.pdf) | January 2, 2027 (stored copy) | February 1, 2027 |
| New York Fed: its recession formula uses −0.5333 and −0.6330 | [Market odds](MARKET-ODDS.md), `web/odds.js` | [New York Fed](https://www.newyorkfed.org/medialibrary/media/research/capital_markets/Prob_Rec.pdf) | January 2, 2027 (stored copy of October 27, 2026) | February 1, 2027 |
| FINRA replaced its day trading margin rules on June 4, 2026. Brokers may take until October 20, 2027 to switch | [Sources](SOURCES.md) | [FINRA notice 26-10](https://www.finra.org/rules-guidance/notices/26-10) | January 1, 2027 | October 20, 2027 |
| Treasury publishes no yield file for a new month until that month's first yields are out | [Managed account](MANAGED.md), `stock_public.py` | [Treasury interest rate statistics](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics) | January 1, 2027 | When a month's first check fails |
| Ollama runs only on the computer when `OLLAMA_NO_CLOUD=1` is set | [Managed account](MANAGED.md) | [Ollama questions](https://docs.ollama.com/faq) | January 1, 2027 | April 1, 2027 |
| Ubuntu 26.04: sources disagree on whether a double-click installs a `.deb` file. Not tried on a real desktop | [Start](guide/Start.md) | [Ubuntu's notes](https://documentation.ubuntu.com/release-notes/26.04/summary-for-lts-users/), [one guide](https://linuxconfig.org/ubuntu-26-04-no-app-deb-files) | January 1, 2027 | When it is tried on a real desktop |
| iPhone: Safari no longer opens a saved web page from Files, and the preview does not run scripts, by one answer in Apple's user forum from July 2025. Not tried on a real phone | [Windows and Mac](WINDOWS-MAC.md) | [Apple forum thread](https://discussions-jp-prz.apple.com/thread/256102223) | January 1, 2027 | When it is tried on a real phone |

## Not yet confirmed

- Whether a practice-only Alpaca account counts as a brokerage account under Alpaca's data agreement. Only Alpaca can say.
- What the old Kalshi address answers after January 14, 2027. The changelog does not say.
- Whether the government revises weekly fuel prices after it publishes them. Its method page and its questions page do not say.
- Terms of use for the weekly unemployment claims page. None were found on it.
- Whether the Energy Information Administration lets Oracle read its articles. It refused a test computer on January 2, 2027.
- How Android's browser treats an 8 MB saved page with scripts. Guides say a single file "usually shows up fine". Not tried.
