# Kalshi markets in Oracle

The viewer lets a Kalshi member inspect public event contracts for their own trading. Review the [Kalshi Developer Agreement](https://kalshi.com/developer-agreement), especially sections 3 and 4, before using it. The public endpoints work without a key. Keep data private. This integration provides no account access or execution.

## Open a market

1. Run the usual Python launcher, or run `py -3 oracle.py` on Windows or `python3 oracle.py` on macOS or Linux. Use Python 3.11 or newer. The standalone HTML has no network access.
2. Open **Kalshi markets**. Pick monthly CPI (`KXCPI`), the federal funds rate (`KXFED`), or the New York City high (`KXHIGHNY`). **Other series** accepts a public series ticker. Never paste a key, account number, URL or private information.
3. Choose **Load markets**. Select an event and then a contract. Read **Contract rules** and the scheduled close. For CPI, check the reference month and the exact comparison. A strict “above” threshold excludes an equal reading.
4. Choose **Load bids** for up to five price levels per side. Refresh the listing and book separately. A listing refresh clears the book and keeps the selected contract if it remains available. Leaving the view discards its display state.

## Interpret a snapshot

- **Times** use America/Chicago with the daylight or standard time abbreviation. The local server stamps receipt after downloading. The list may combine several pages. Both requests can return cached data, so a receipt cannot establish when a quote last changed. A contract can close early.
- **Prices** are cents per contract. Oracle keeps USD prices in integer units of $0.0001 and preserves fractional quantities. The Yes spread is the ask minus the bid before fees. A dash means no usable quote for that side. A displayed price guarantees neither a fill nor an outcome.
- **Depth** lists bids from highest to lowest. Under the $1 binary convention, a No bid of 40¢ corresponds to a Yes ask of 60¢. Bars compare quantities across the displayed levels. An empty book can also mean no matching market.
- **Scope** is limited to active $1 binary contracts. A listing excludes those past scheduled close at receipt. A partial listing carries a warning. Missing, mismatched or inconsistent data can invalidate an entire request. A failed refresh clears the affected results.

## Data flow and limits

Only the local app's session-protected `POST /api` accepts the `kalshi` action. It requires `optIn: true` and exactly one public identifier. The Python reader sends HTTPS GETs to `https://external-api-read.kalshi.com/trade-api/v2`. The browser retains its same-origin policy. No Oracle session headers, notes, balances or forecasts go to Kalshi.

| UI control | Provider request | Limit |
|---|---|---|
| Load markets | `GET /markets?series_ticker=…&status=open&limit=500` | Up to three pages using the returned cursor |
| Load bids | `GET /markets/{ticker}/orderbook?depth=5` | One book for the selected contract |

The reader rejects redirects, limits responses to 2 MiB per page and uses an eight-second socket timeout. One request runs at a time. After rate limits, network errors or HTTP 5xx errors, wait before retrying manually. The cooldown starts at two seconds and doubles up to one minute. There is no background retry or polling.

The application stores no Kalshi quotes on disk. It excludes the view from report exports, the decision journal, forecasts, model inputs, stock replays, paper fills and SQLite backups. Do not commit captures or real response fixtures.

## Verify without contacting Kalshi

Run the following from the project directory. The browser test uses the optional Playwright setup in the [README](../README.md#rebuild-and-test).

```sh
python3 -W error -m unittest discover -s tests -p test_kalshi.py
python3 -W error -m unittest discover -s tests -p test_server.py
node --check web/kalshi.js
python3 tests/ui_smoke.py
```

The tests substitute synthetic payloads, cover empty and crossed books, malformed data, throttling, pagination and stale responses, and check that the paper ledger stays unchanged. For a manual check, use the steps above. There is no fixed expected market count or price.

[Public market data](https://docs.kalshi.com/getting_started/quick_start_market_data) · [Market filters and pagination](https://docs.kalshi.com/api-reference/market/get-markets) · [Bid levels and empty books](https://docs.kalshi.com/api-reference/market/get-market-orderbook)
