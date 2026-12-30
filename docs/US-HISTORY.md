# U.S. stock history for private research

## Run locally

Use the source tree with Python 3.12+ and a new private folder. Check free space first. Run only for your own non-commercial research, subject to current provider terms. This command makes 13 HTTPS requests to public provider examples. It uses no brokerage, paid trial, customer key or background process.

```sh
python3 us_history.py "${ORACLE_ARCHIVE:?set a private archive directory}/us/2026-12-26"
```

On Windows use `py -3 us_history.py "X:\Oracle\us\2026-12-26"` with your chosen archive path. Open Equity history in the local app or standalone preview. Use **Validate and load** with the generated `oracle-us-YYYY-MM-DD.json` in that folder. Choose a company, entry and quantity. Use **Open in strategy lab** to test just that instrument. The full holding chart can reveal the final period, so treat all research as exploratory. Never publish the downloaded files, exports, screenshots or private results.

A later refresh uses a **new** folder. Pass `--previous /path/to/previous/oracle-us-YYYY-MM-DD.json` to refuse changes to historical normalized records, identities or the delisting archive. Review raw hashes separately for changes below cent precision and revisions outside the modeled range. No process overwrites a previous pack. Restore by loading the previous file. To replay an earlier cutoff from an existing raw directory, use `--offline --through 2024-12-31`. Never pass an already used output filename. If a provider changes access, returns an incomplete payload or revises history, preserve the earlier archive and investigate the difference. No alternate feed is silently substituted.

## Evidence and permissions checked December 26, 2026

- [EODHD examples](https://eodhd.com/financial-apis/quick-start-with-our-financial-data-apis), [personal use](https://eodhd.com/help/personal-use), [price and volume basis](https://eodhd.com/help/methodology). The public example token worked for AAPL, MSFT, AMZN and TSLA prices, dividends and splits. These examples do not establish a free full-universe entitlement. The personal license does not cover a customer-facing service or data redistribution. Only the adapter and synthetic tests ship.
- [Alpha Vantage documentation](https://www.alphavantage.co/documentation/#listing-status) and [terms](https://www.alphavantage.co/terms_of_service/). The historical example for 2014-07-10 returned 434 delisted records including 428 stocks and six ETFs. The audit retains stock rows only. These dates are vendor fields. They do not prove the final trading session, recovery value or date the facts first became known.
- [NYSE Form 25 exhibit for Twitter](https://www.sec.gov/Archives/edgar/data/876661/000087666122000890/ruleprovisionnotice.htm) and [filing index](https://www.sec.gov/Archives/edgar/data/876661/000087666122000890/0000876661-22-000890-index.html). The October 27, 2022 cash merger converted eligible common shares to a $54.20 gross claim per share. The stock was suspended before trading October 28. November 8 was the stated removal date. The application uses October 28 as the first end-of-day evidence date. A claim does not prove settlement.

## Scope and safeguards

The December 24 cutoff yielded 3,013 sessions per security beginning January 2, 2015. A second download matched the first on all 13 SHA-256 digests. The software checks a U.S. trading calendar through 2026 including special closures on December 5, 2018 and January 9, 2025. It rejects missing, duplicate or extra sessions, malformed prices, missing payment rows and unexpected split factors. It checks quarterly payout counts for completed historical years. Future changes, market closures and distributions require review. A period ending between ex-date and payment can fail validation. Choose a completed payment window. Files are current-vintage histories, not unrevised point-in-time records.

Use raw OHLC, never adjusted close. Original provider files retain precision. Simulation approximates sub-cent quotes to the nearest cent half up. Source volume is split-normalized, so prior trading units are reconstructed by dividing out all later splits and flooring fractions. This is an estimate. The example had 1,665 Tesla volume floors. Cash dividends use unadjusted per-share amounts in half-cent increments. The ledger rounds half up once per position. Earnings accrue on the ex-date and become cash on the payment date. The four reviewed splits were AAPL 4:1 and TSLA 5:1 on 2020-08-31, AMZN 20:1 on 2022-06-06, and TSLA 3:1 on 2022-08-25.

**No universe backtest is authorized by these data.** Four current survivors and an earlier delisted-only snapshot cannot form a historical investment universe. They are never merged by ticker. The archive audit uses exchange, ticker and reported IPO date as a provisional identifier, preserves exited records, and checks half-open intervals [IPO, delisting). A same-day listing and delisting produces an empty interval. Membership here is retrospective and conditioned on eventual exit. Do not feed it into a selector. A historical ranking requires a complete contemporaneous roster, permanent issue identities, tradable observations, evidence timestamps and all terminal outcomes. Missing histories are not zero returns.

## Terminal holding histories

A separately authorized single-stock JSON history can include `issue` and an `exit` object. Match the issue ID and symbol, supply the last observed trading session, first non-trading date, date terms were known, confirmed cash consideration in integer cents per eligible share, and source. Example fields for an operator-provided Twitter tape ending October 27, 2022 follow.

```json
{
  "issue": "0001418091-common",
  "exit": {
    "id": "0001418091-common", "symbol": "TWTR",
    "lastSession": "2022-10-27", "end": "2022-10-28", "known": "2022-10-28",
    "recovery": 5420,
    "source": "https://www.sec.gov/Archives/edgar/data/876661/000087666122000890/ruleprovisionnotice.htm"
  }
}
```

An evidenced zero can produce a complete loss. Missing or late evidence blocks scoring. Exit replaces shares with a receivable, never an invented sale or buying power. Terminal histories are limited to holding replay. Stock-for-stock compensation, uncertain bankruptcy distributions, OTC transitions and successor chains remain unsupported. No order routing exists.
