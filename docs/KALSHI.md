# Kalshi markets in Oracle

The viewer lets a Kalshi member inspect public event contracts for their own trading. Review the [Kalshi Developer Agreement](https://kalshi.com/developer-agreement), especially sections 3 and 4, before using it. The public endpoints work without a key. Keep data private. Public market queries never access private files. The optional private balance view is separate. Neither path supports real orders or transfers. [Paper orders](KALSHI-PAPER.md) use the same public prices and pretend money.

[Compare all three modes](guide/Contracts.md). Refreshing the viewer and writing a paper order are separate actions. The latter saves evidence in its own local file.

## Open a market

1. Run the usual Python launcher, or run `py -3 oracle.py` on Windows or `python3 oracle.py` on macOS or Linux. Use Python 3.12 or newer. The standalone HTML has no network access.
2. Open **Kalshi markets**. Pick monthly CPI (`KXCPI`), the federal funds rate (`KXFED`), or the New York City high (`KXHIGHNY`). **Other series** accepts a public series ticker. Never paste a key, account number, URL or private information.
3. Choose **Load markets**. Select an event and then a contract. Read **Contract rules** and the scheduled close. For CPI, check the reference month and the exact comparison. A strict “above” threshold excludes an equal reading.
4. Choose **Load bids** for up to five price levels per side. Refresh the listing and book separately. A listing refresh clears the book and keeps the selected contract if it remains available. Leaving the view discards its display state.

The [contract lab](PREDICTION-LAB.md) adds hypothetical costs and a two-minute age limit to calculations. Contract details show scheduled close and the estimated resolution time separately when supplied.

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
| Write or approve a paper order | `GET /markets/{ticker}`, `GET /series/{series}` and the order book | One of each per click |
| Apply the New York high rule | The open markets of `KXHIGHNY` and its fees. With an order, also the reads of writing one. | Once per click, or once an evening with the switch on |
| Ask Kalshi now, on [Market odds](MARKET-ODDS.md) | The open markets of six series, and `GET /markets/candlesticks` for 45 days | Once per click, at most every ten minutes |
| Compare the recession chance with a stock | `GET /markets/candlesticks` for 300 days of one contract | Once per click, at most every ten minutes |
| Check results | `GET /markets/{ticker}` | One per open paper position |

The public reader rejects redirects, limits responses to 2 MiB per page, or 8 MiB for past prices, and uses an eight-second socket timeout. One request runs at a time. After rate limits, network errors or HTTP 5xx errors, wait before retrying manually. The cooldown starts at two seconds and doubles up to one minute. There is no background retry or polling. One switch, off at first, lets the desktop app [apply the New York high rule once each evening](NYC-HIGH-PROTOCOL.md#the-rule), with the same requests as one press of its button and no second try. Kalshi's [Developer Agreement](https://kalshi.com/developer-agreement), version 1.1, read on December 31, 2026, limits the API to your own trading on Kalshi and asks for efficient use. It does not forbid a scheduled read. Read it again before you rely on this.

The application stores no Kalshi quotes on disk. It excludes the view from report exports, the decision journal, forecasts, model inputs, stock replays, paper fills and SQLite backups. Do not commit captures or real response fixtures.

## Private balance on Linux

The normal launcher and offline HTML leave this feature off. On a trusted desktop you can enable **one manual read at a time** for a funded production account. Never paste keys into Oracle's page, a browser form, a chat, a shell command, a Git working tree or a support report.

1. Create a key in [Kalshi settings](https://kalshi.com/account/profile). Prefer a dedicated key with only `read::portfolio_balance`. Exclude all write permissions. Omitting scopes can grant full access by default. The balance endpoint alone cannot prove that a key lacks other permissions. If unsure, resolve that before using the key. See [Kalshi key scopes](https://docs.kalshi.com/getting_started/api_keys#scopes). Kalshi shows the private key once, so keep the file it downloads.
2. On Ubuntu, install the packages for the key window and the password store with `sudo apt install python3-cryptography python3-gi gir1.2-gtk-4.0 gir1.2-secret-1`. Many desktops already have them. Open a terminal in the checkout and run `/usr/bin/python3 -I -B install_desktop.py` once. It creates an owner-only **B.A.R.T.A Oracle** shortcut for this copy. Choose **Allow Launching** if your desktop requires it. Use `--folder` to select a different existing shortcut folder or `--home` to point at an existing private ledger directory.
3. Open **B.A.R.T.A Oracle** or run `sh Start-Kalshi.sh` in the checkout. Oracle checks any saved key offline. Without a usable key it still opens, with the private balance off. A second activation reopens the current server for that Linux user. Use **Shut down Oracle** before changing the ledger, Python environment or checkout. Closing a tab only hides that view.
4. Open **Connections** and choose **Add key**. A separate window opens outside the browser. Enter the key ID, pick the file from Kalshi and choose where to save. Oracle does not change or delete the file you picked. Delete it yourself if you no longer need it.
5. Confirm the read-only checkbox only after checking the key in Kalshi. It starts unchecked. The local files cannot prove a key's permissions. **Check connection** makes one production read and returns only success or a sanitized failure. It does not grant any permissions. A successful read cannot rule out write access.
6. **Show balance** and **Refresh balance** each request a new snapshot. Available cash and portfolio value appear separately in USD. **Hide**, clearing the checkbox, switching views or tabs, and the 60-second timer remove the amounts. A failed request clears previous values. Browser developer tools can retain responses. Never share network logs, launch links or recordings.
7. Use **Shut down Oracle** and confirm to close this server for all its tabs. Reopen the shortcut for a fresh session. If the shortcut moves or the application directory changes, review the old shortcut before replacing it. The installer leaves different existing launchers intact.

### Where the key is kept

| Place | How it is protected |
|---|---|
| Desktop password store | Encrypted by your desktop, for example GNOME Keyring. This is the recommended choice. |
| Private folder | Two plain files in `~/.barta-oracle-kalshi/`. Only file permissions protect them. |

On Windows and Mac the key can go only in Windows Credential Manager or the macOS Keychain. See [Windows and Mac](WINDOWS-MAC.md#saved-keys).

**Limits.** The password store protects a saved key while it is locked. While it is unlocked, usually for as long as you are signed in, other programs running as the same user may be able to read the key. Oracle cannot prove that a key is read-only.

- **Status.** *Saved* means the key passed local checks, not that Kalshi accepted it. Use **Check connection** for that.
- **No silent switching.** If the password store is missing or locked, the window says so and offers the private folder. If Oracle finds keys in both places, it uses neither until you choose one.
- **Existing two-file setup.** It keeps working. **Move to password store** copies the key, checks the copy and then deletes the two files. This happens only when you choose it.
- **Replace key** checks the new key fully before touching the old one. If saving fails, the old key stays.
- **Remove key** deletes only the copy Oracle uses. It does not cancel the key at Kalshi. Delete it in [Kalshi settings](https://kalshi.com/account/profile) too if you no longer need it.

You can still create the two files by hand. Put the original unencrypted private PEM in `kalshi.key` (Ed25519 or RSA-2048) and only the matching UUID in `kalshi.key-id.txt`. If the ID file is absent, the earlier filename `key-id.txt` is also accepted. For Ed25519, the reader also accepts the complete single-line Base64 body of a PKCS#8 file without the PEM labels. It leaves the file unchanged. Avoid linked files, cloud sync and editor backup copies. Protect the directory with mode 700 and each file with mode 600 or 400. The reader checks ownership and permissions.

The Connections page also holds the [SEC contact](NEWS.md#sec-contact) and the [Alpaca paper key](MANAGED.md#real-prices), which are separate from this key.

### Diagnostics

Run `/usr/bin/python3 -I -B kalshi_balance.py` in the checkout to check the saved key without a network request. For a single production check, **only after confirming read-only permissions**, use the dashboard or run this command once.

```sh
/usr/bin/python3 -I -B kalshi_balance.py --verify --read-only-confirmed
```

The command prints only a status. If access is denied, check that the key ID and private key belong together, confirm its balance permission and check the clock. For rate limiting, wait at least one minute. For a stopped server, reopen the shortcut. Never send these files for troubleshooting.

### Check or stop the Linux desktop from a terminal

Closing a browser tab leaves the desktop server running. From the same checkout use either command as the same Linux user. If you started Oracle with a custom `--home`, use that same directory here.

```sh
sh Start-Kalshi.sh --status
sh Start-Kalshi.sh --stop
```

These commands do not open a dashboard, start a server, read API keys or contact Kalshi. The stop request closes the desktop server for all its tabs. The server acknowledges after its listeners and ledger are closed. Stopping twice is safe. A different ledger, a timeout or an older server returns an unconfirmed result. For an older session, reopen the shortcut and choose **Shut down Oracle**. Start the updated desktop once before using the new controls. A standard terminal-only research server still uses Ctrl+C in its own terminal.

### Boundaries

The opt-in launcher uses `oracle.py --kalshi-balance`. The Linux launcher uses a per-user abstract socket to prevent duplicate private servers. It checks peer ownership and sends only an acknowledgment to the second launcher. The session link goes to the local browser. In private mode `--no-browser` starts the server silently with respect to the link. Activate the shortcut again to open it.

The session-protected actions `kalshiVerify` and `kalshiBalance` both require exactly `optIn: true` and `readOnlyConfirmed: true`. They share a rate limit. Each starts an isolated helper for a single signed [balance GET](https://docs.kalshi.com/api-reference/portfolio/get-balance) on the [production read host](https://docs.kalshi.com/getting_started/api_environments). It uses the key's default account without selecting a subaccount. There are no redirects, alternate hosts, background requests or automatic retries.

The Connections page uses five more session-protected actions: `connections`, `connectionAdd`, `connectionMove`, `connectionRemove` and `connectionChoose`. They accept only fixed words and refuse any other field, so no part of a key can be sent through the browser. The server never holds a key. Isolated helpers (`key_store.py` and `key_window.py`) read and save it and return only fixed codes. The saved item's label and attributes are not encrypted, so they contain no key ID. None of these actions contacts Kalshi.

Verification discards amounts in the helper. Only the balance display receives available cash, portfolio value and timestamps. The app does not persist private results, assign them to a strategy, include them in exports, send them to a model or use them in the paper desk. The operating system and browser remain part of the trust boundary. Use a private, encrypted local volume.

## Verify without contacting Kalshi

Run the following from the project directory. The browser test uses the optional Playwright setup in the [README](../README.md#rebuild-and-test).

```sh
python3 -W error -m unittest discover -s tests -p 'test_kalshi*.py'
python3 -W error -m unittest discover -s tests -p test_server.py
python3 -W error -m unittest discover -s tests -p test_linux_desktop.py
node --check web/kalshi.js
node --check web/connections.js
python3 tests/ui_smoke.py
```

The tests substitute synthetic payloads, cover empty and crossed books, malformed data, throttling, pagination and stale responses, and check that the paper ledger stays unchanged. For a manual check, use the steps above. There is no fixed expected market count or price.

[Public market data](https://docs.kalshi.com/getting_started/quick_start_market_data) · [Market filters and pagination](https://docs.kalshi.com/api-reference/market/get-markets) · [Bid levels and empty books](https://docs.kalshi.com/api-reference/market/get-market-orderbook)
