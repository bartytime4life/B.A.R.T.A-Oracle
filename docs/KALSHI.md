# Kalshi markets in Oracle

The viewer lets a Kalshi member inspect public event contracts for their own trading. Review the [Kalshi Developer Agreement](https://kalshi.com/developer-agreement), especially sections 3 and 4, before using it. The public endpoints work without a key. Keep data private. Public market queries never access private files. The optional private balance view is separate. Neither path supports orders or transfers.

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

The public reader rejects redirects, limits responses to 2 MiB per page and uses an eight-second socket timeout. One request runs at a time. After rate limits, network errors or HTTP 5xx errors, wait before retrying manually. The cooldown starts at two seconds and doubles up to one minute. There is no background retry or polling.

The application stores no Kalshi quotes on disk. It excludes the view from report exports, the decision journal, forecasts, model inputs, stock replays, paper fills and SQLite backups. Do not commit captures or real response fixtures.

## Private balance on Linux

The normal launcher and offline HTML leave this feature off. On a trusted desktop you can enable **one manual read at a time** for a funded production account. Never paste keys into Oracle, a browser form, a chat, a shell command, a Git working tree or a support report.

1. Verify permissions in [Kalshi settings](https://kalshi.com/account/profile). Prefer a dedicated key with only `read::portfolio_balance`. Exclude all write permissions. Omitting scopes can grant full access by default. The balance endpoint alone cannot prove that a key lacks other permissions. If unsure, resolve that before using the key. See [Kalshi key scopes](https://docs.kalshi.com/getting_started/api_keys#scopes).
2. Put the two plain text files in `~/.barta-oracle-kalshi/` outside the checkout. Use the original unencrypted private PEM in `kalshi.key` (Ed25519 or RSA-2048) and only the matching UUID in `kalshi.key-id.txt`. If the ID file is absent, the earlier filename `key-id.txt` is also accepted. For Ed25519, the reader also accepts the complete single-line Base64 body of a PKCS#8 file without the PEM labels. It checks the encoding in memory and leaves the file unchanged. Avoid linked files, cloud sync and editor backup copies. Protect the directory with mode 700 and each file with mode 600 or 400. The reader checks ownership and permissions. It does not encrypt the files.
3. Use Python 3.11+ with the optional `cryptography` package. On Ubuntu use the distribution interpreter and package `python3-cryptography`. From the project directory run `sh Start-Kalshi.sh`. This checks both files locally and opens the dashboard on the Kalshi view. No private API call is made at launch.
4. Select **Show balance**. Available cash and portfolio value are shown separately in USD with source and retrieval times. Nothing is added together. **Hide**, switching tabs, navigating away or waiting 60 seconds clears the displayed values. Browser developer tools can retain responses. Do not share a recording, a browser profile or network logs. Stop the server with Ctrl+C and close the tab when done.

### Diagnostics

```sh
/usr/bin/python3 -I kalshi_balance.py
/usr/bin/python3 -I kalshi_balance.py --verify
```

The first command works offline and checks local format and permissions only. The second explicitly makes one signed production read and prints a status without amounts. A login error can indicate mismatched files, a demo key, insufficient permissions or clock skew. Never send the files for troubleshooting.

### Boundaries

The opt-in launcher uses `oracle.py --kalshi-balance`. A session-protected `kalshiBalance` action with only `optIn: true` starts a short-lived isolated helper. It signs a single [GET /trade-api/v2/portfolio/balance](https://docs.kalshi.com/api-reference/portfolio/get-balance) on the [production read host](https://docs.kalshi.com/getting_started/api_environments). It requests the key's default account without selecting a subaccount. There are no redirects, alternate hosts, background calls or automatic retries. A rate limit triggers a one-minute pause in this app instance.

The helper passes only available balance, portfolio value and timestamps to the server. The browser gets those fields through the local session. The app does not persist private results, assign them to a strategy, include them in exports, send them to a model or use them in the paper desk. The operating system and browser remain part of the trust boundary. Use a private, encrypted local volume.

## Verify without contacting Kalshi

Run the following from the project directory. The browser test uses the optional Playwright setup in the [README](../README.md#rebuild-and-test).

```sh
python3 -W error -m unittest discover -s tests -p 'test_kalshi*.py'
python3 -W error -m unittest discover -s tests -p test_server.py
node --check web/kalshi.js
python3 tests/ui_smoke.py
```

The tests substitute synthetic payloads, cover empty and crossed books, malformed data, throttling, pagination and stale responses, and check that the paper ledger stays unchanged. For a manual check, use the steps above. There is no fixed expected market count or price.

[Public market data](https://docs.kalshi.com/getting_started/quick_start_market_data) · [Market filters and pagination](https://docs.kalshi.com/api-reference/market/get-markets) · [Bid levels and empty books](https://docs.kalshi.com/api-reference/market/get-market-orderbook)
