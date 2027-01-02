# B.A.R.T.A Oracle

![Oracle research guide. Observe, test and review.](docs/guide/art/oracle.svg)

Explore a forecast before its outcome, compare it with a simple baseline and practice an order with pretend money. **HOLD · ABSTAIN.** No strategy has established an edge. Oracle cannot send a real order.

**[Open the guide](docs/guide/Home.md)** · [All documents](docs/guide/Directory.md) · [Current checks](docs/VERIFICATION.md) · [Roadmap](docs/ROADMAP.md)

- You can place [paper orders on real Kalshi contracts](docs/KALSHI-PAPER.md), one approval at a time, with limits, a stop button and a scoreboard.
- You can lock forecasts before the outcome and score them, read current company filings, and [read official articles](docs/READING.md) as clean text without ads. [News and prices](docs/NEWS-AND-PRICES.md) shows what a stock did when its news came out, and [Big picture](docs/BIG-PICTURE.md) shows your day, your money and the AI's record at a glance.
- You can replay many historical studies. Most end in ABSTAIN, and failed results stay visible.
- **[Decisions](docs/MANAGED.md#decisions)** is the first page. In the Linux desktop app Oracle can do [a week's routine work](docs/MANAGED.md#weekly-work) by itself and leave each pretend order for you to approve or reject, with every step behind it in view. It has run only with stand-in prices so far.
- You can [set up a pretend managed account](docs/MANAGED.md) with an amount, a goal and limits, get a proposed plan, approve practice orders one at a time on invented prices, or on [real ones](docs/MANAGED.md#real-prices) in the Linux desktop app, and compare the result with a plain mix and an index fund.

**What does not work yet:** the managed account has not been used with a real price key, and the AI analyst has made no real forecast. Its current model and instructions passed [a test on invented evidence](docs/MANAGED.md#ask-the-ai), which shows nothing about skill. No strategy here has shown an edge.

The default app runs without account access. Linux users can opt in to a separate, read-only Kalshi balance view.

- **Try it:** follow [Start here](#start-here), then the [five-minute evaluation](#a-five-minute-evaluation).
- **Read a study:** pick one from [Study guides](#study-guides).
- **Change the code:** run the checks in [Rebuild and test](#rebuild-and-test).

Historical data includes daily ECB exchange rates, Treasury yields and selected Apple and NVIDIA corporate-action windows. LAB is a fictional price path. The separate paper ledger uses a fixed mark to test accounting.

## Start here

**On Ubuntu, install with clicks:** open the [newest version](https://github.com/bartytime4life/B.A.R.T.A-Oracle/releases/latest), download the file that ends in `.deb`, open it, press **Install** and enter your password. Then open **B.A.R.T.A Oracle** from the app menu. Updates, going back and uninstalling are buttons in Oracle under **Settings**. [All click steps](docs/guide/Start.md#install-with-clicks) · [Windows and Mac](docs/WINDOWS-MAC.md)

**For developers, and on Windows and Mac:** extract the full checkout. With Python 3.12+ and SQLite, run `python3 oracle.py` from this folder, or `py -3 oracle.py` on Windows. Keep the private launch link on this computer. Press Ctrl+C in the terminal to stop the standard server. For a fresh practice directory, launchers and recovery see [Start](docs/guide/Start.md).

## A five-minute evaluation

Open **Paper desk** in a fresh local session. Preview one LAB share. Before confirmation nothing changes. Confirm one simulated fill and check for $9,868.51 in remaining practice cash. Choose **Emergency stop**. [Follow the full check](docs/guide/Start.md#five-minute-check).

| Workspace | What runs | Evidence boundary |
| --- | --- | --- |
| [Managed account](docs/guide/Stocks.md) | Invented prices by default. Optional Linux desktop account uses Alpaca quotes and separate EODHD closing data for the analyst. | Provider replies simulated in tests. Live feeds and local model still need operator verification. |
| [Kalshi](docs/guide/Contracts.md) | Manual public lookups, local paper orders and optional Linux read-only balance view | A paper approval affects only its own local ledger. |
| [Forecasts](docs/guide/Forecasts.md) | Lock, resolve and score a probability | Historical replays cannot establish forward performance. |
| [Offline preview](docs/guide/Start.md) | Explore bundled studies and simulations | In-memory journal. Export before reload. No access to account ledgers. |

## Kalshi markets

[Viewer and paper order walkthrough](docs/guide/Contracts.md) · [Private Linux setup](docs/KALSHI.md#private-balance-on-linux)

## Contract research and forecast validation

[Forecast center](docs/FORWARD55.md) · [Station operations](docs/STATION58.md) · [Forecast journal](docs/PREDICTION-LAB.md)

## Study guides

[Research results by question](docs/guide/Studies.md) · [Detailed walkthroughs](docs/guide/Reference.md)

## What the checks establish

[Verification and limitations](docs/VERIFICATION.md) · [Data and recovery](docs/guide/Recovery.md) · [Human authority](docs/DIRECTION.md)

## Rebuild and test

[Commands and prerequisites](docs/guide/Reference.md#rebuild-and-test) · [Contributor checklist](docs/guide/Engineering.md) · [Public repository rules](AGENTS.md)

Keep personal records, sessions, keys and exports out of Git. Run `python3 scripts/check_docs.py` and the staged privacy check before committing. Inter is bundled under the [SIL Open Font License](web/fonts/OFL.txt).

### [Final listed sessions](docs/guide/Reference.md#final-listed-sessions)

### [Earlier and OTC prices](docs/guide/Reference.md#earlier-and-otc-prices)

### [Inspect OTC continuity](docs/guide/Reference.md#inspect-otc-continuity)

### [Compare OTC histories](docs/guide/Reference.md#compare-otc-histories)

### [Quarterly watch](docs/guide/Reference.md#quarterly-watch)

### [Disclosure lab](docs/guide/Reference.md#disclosure-lab)

### [Capital preservation experiment](docs/guide/Reference.md#capital-preservation-experiment)

### [Financial distress timing](docs/guide/Reference.md#financial-distress-timing)

### Isolated Linux review

Use Python 3.12+ and Git. See [release slots and closed-ledger recovery](docs/STORAGE.md#isolated-release-slots)
before using the optional review menu. Its launch action uses disposable data. Keep the installed launcher unchanged.
