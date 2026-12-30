# B.A.R.T.A Oracle

**The goal:** an AI-driven stock market tool. You enter an amount, a goal and your limits. Oracle joins past and present data, makes dated forecasts and manages the investments, and you approve every order. [Read the direction](docs/DIRECTION.md).

**What works today:** Oracle runs on your own computer and uses pretend money only. **It cannot place a real order.**

- You can place [paper orders on real Kalshi contracts](docs/KALSHI-PAPER.md), one approval at a time, with limits, a stop button and a scoreboard.
- You can lock forecasts before the outcome and score them, and read current company filings and Federal Reserve news.
- You can replay many historical studies. Most end in ABSTAIN, and failed results stay visible.
- You can [set up a pretend managed account](docs/MANAGED.md) with an amount, a goal and limits, get a proposed plan, approve practice orders one at a time on invented prices, or on [real ones](docs/MANAGED.md#real-prices) in the Linux desktop app, and compare the result with a plain mix and an index fund.

**What does not work yet:** the managed account has not been used with a real price key, and the AI analyst has made no real forecast. In its first trial it had no view on any honest question. No strategy here has shown an edge.

The default app runs without account access. Linux users can opt in to a separate, read-only Kalshi balance view.

- **Try it:** follow [Start here](#start-here), then the [five-minute evaluation](#a-five-minute-evaluation).
- **Read a study:** pick one from [Study guides](#study-guides).
- **Change the code:** run the checks in [Rebuild and test](#rebuild-and-test).

Historical data includes daily ECB exchange rates, Treasury yields and selected Apple and NVIDIA corporate-action windows. LAB is a fictional price path. The separate paper ledger uses a fixed mark to test accounting.

## Start here

1. Extract the entire ZIP to a directory you control. Keep the web folder with the Python files. For actual research data use a private encrypted volume. Ledger files, CSV archives, journals and exports are unencrypted at the application layer. Keep personal account data and credentials out.
2. With Python 3.12 or newer including SQLite, double-click **Start-Oracle.cmd** on Windows. On macOS use **Start-Oracle.command** or run `python3 oracle.py` in Terminal. On Linux run `sh Start-Oracle.command`. If the Windows launcher is unavailable, open a terminal in the extracted folder and run `py -3 oracle.py`. No administrator rights, Node packages, Python packages, API keys or GPU required for the app.
3. A browser window opens on a random loopback port. Keep that terminal open. If the launch page is missing, stop with Ctrl+C and run `python3 oracle.py --no-browser` (Windows uses `py -3` in place of `python3`). Open the printed private session link on that same computer. Never share this link.
4. Press Ctrl+C in the terminal when done. Closing the tab alone leaves the local process running. The [storage guide](docs/STORAGE.md) describes the shared Linux workspace, default directory and explicit overrides. Use one process per ledger. Verify any DATA14TB mount before writing to it. Store large files outside this source tree on designated high-capacity storage. Direct the optional archive commands there explicitly.

The companion single-file HTML works offline in a modern browser, including the strategy engine and simulator. The preview keeps its journal only in memory. Export it before reloading. Use the Python launchers for the persistent ledger, validated imports, paper orders, verification and backups. A mobile file previewer may block JavaScript. Do not expose the local server to the LAN to get around that.

## Kalshi markets

Launch the local Python app, open **Kalshi markets** and choose **Load markets** to see monthly CPI contracts. You can also select Fed rates, New York weather or enter a public series ticker. Select a contract and choose **Load bids** for its order book. Each refresh is manual.

No key is needed for public markets. Use this view only for your own trading as a Kalshi member under the [Developer Agreement](https://kalshi.com/developer-agreement). Quotes stay out of the main ledger, forecasts, reports and offline preview. Oracle cannot submit real orders. See [how to read the snapshots and test the connection](docs/KALSHI.md).

**Paper orders.** Pick a contract and choose **Write paper order**. Oracle checks your limits, then waits for you to approve that one order. It buys with pretend money at the current asking price, plus fees. The prices used are saved in a separate ledger on your computer. See [Kalshi paper orders](docs/KALSHI-PAPER.md).

**Optional Linux balance view.** Review [local setup and read-only permissions](docs/KALSHI.md#private-balance-on-linux). Run `/usr/bin/python3 -I -B install_desktop.py` once from this directory, then open **B.A.R.T.A Oracle** on the desktop. Alternatively run `sh Start-Kalshi.sh`. Open **Connections** to add, replace, check or remove your key in a separate window outside the browser. Oracle checks a saved key offline at launch and still opens without one. After you confirm permissions, **Check connection** makes one read without displaying amounts. **Show balance** and **Refresh balance** each make a separate read. Use **Shut down Oracle** when finished. The usual research launcher leaves private access off.

## Contract research and forecast validation

Open the [Linux station menu](docs/STATION58.md) with `sh Station.sh menu` for cooldowns, individual weather checks, backup verification and optional timer controls. Recurring operation requires explicit approval.

Use [Forecast operations](docs/OPERATIONS57.md) to review missed windows, seasonal coverage and progress through the primary and replication samples. An eligible outcome requires a qualifying afternoon forecast and verified climate report. All counts are for research only.

For [station checks and recovery](docs/CONTINUITY56.md), select **Check weather once**. The optional Linux weather timer stays off until confirmed. Use Health to inspect overnight gaps and verify the public journal before interpreting results.

Open **Forecasts → [Forecast center](docs/FORWARD55.md)** to inspect scheduled events, prospective weather records, calibration, evidence, model comparisons and collection health. Collection is opt-in. The research journal is separate from the manual ledger and has its own backup command. Build a public, disconnected review with `python3 build_preview.py --forecast-center preview.html`. All research remains **ABSTAIN**.

Open **Forecasts → [Event intelligence](docs/EVENT54.md)** for CPI, Fed decisions and the Central Park high. Review release clocks, historical distributions, calibration, misses, model comparisons, data gaps and hypothetical costs. The public snapshot works offline. All three studies abstain. The [paper journal](docs/PREDICTION-LAB.md) keeps model versions and cumulative results separate by cohort.

Open **[CPI forecast lab](docs/CPI53.md)** to replay 95 first releases, compare probability scores, test hypothetical costs and review a separate practice question. The result remains **ABSTAIN**.

Open **Kalshi markets** and load a contract and its bids to examine the **Contract lab**. Check the applicable fee model first. The calculator uses only the displayed public book. No data flows from this view into the **Forecast journal**. The journal records your own locked probabilities, optional benchmarks and sourced outcomes in the local paper ledger. Use **System health** for deep verification, backup controls and recovery guidance. See the [walkthrough, calculations and limitations](docs/PREDICTION-LAB.md).

## A five-minute evaluation

| Open | What to try | What to look for |
|---|---|---|
| Overview | Select a historical date or a heatmap cell. Move over the plot or use arrow keys. | All yield comparisons stop at the chosen observation. One basis point is 0.01 percentage point. No available date means no estimate. |
| Equity history | Buy at the August 6 close and compare with August 7. | Only the earlier holder accrues the dividend. Both holdings split four ways. |
| Forecast audit | Open the score table and inspect individual predictions. | On both the 246-date snapshot and the 58-date subset, conditioning on the last yield direction scored worse than a simple frequency baseline. No capital is involved. |
| Strategy lab | Leave defaults in place, run, test robustness, then score the final fifth. | LAB trend wins the development comparison but trails hold by 2.12 percentage points in the last fifth. Viewing that result contaminates reuse. The journal preserves failed engine runs and reveals. |
| Market replay | Predict the next close, step one bar and change the disclosure lag. | A forecast is graded by squared error. The timing experiment compares an unavailable entry with the first open following publication. Both use fictional events. |
| Wealth simulator | Change the cash reserve, monthly contribution, fee or inflation assumption. Compare adding $200 each month. | All 3,000 paths share a seed. Inspect purchasing power, fee impact, shortfall and the timing of a 30% shock. Assumptions are examples. |
| Research council and Exposure map | Review the risk objection and select a Kansas wheat link. | Rule-based evidence, counterarguments and next tests come from explicitly named sources. |
| Paper desk | Try buying 20 LAB shares, then preview one. Write a test reason and exit. Optionally confirm one hypothetical fill. Test stop and restart. | 20 breaches the cap. A single simulated share costs $131.35 plus $0.14. Expected cash is $9,868.51 and equity is $9,999.86. Stop persists. |
| Data & integrity | Download the sample CSV, supply source, date and rights, import it, then select it. Verify receipts and create a backup. | A series may be structurally valid without being suitable for investment research. Preserve the receipt away from the primary disk. |
| Decision journal | Record a rejected idea and export the reviewed history. | The interface shows the newest 200 entries. The SQLite backup includes full history. |

Use Ctrl+K or Command+K for local evidence lookup. The sun or moon changes theme. The download button exports the selected view to JSON or opens the print dialog. The latter can save a PDF through the browser. No telemetry, scheduled polling or unattended data refresh runs.

## Study guides

| Topic | Guides |
|---|---|
| Stocks and prices | [Equity replay](docs/EQUITIES.md) · [U.S. stock history and delisting controls](docs/US-HISTORY.md) · [Security history and exits](docs/SECURITY-HISTORY.md) · [Exchange rates and regimes](docs/REGIMES.md) · [Data discovery](docs/DISCOVERY.md) |
| Company filings | [Financial X-Ray](docs/XRAY.md) · [Quarter bridge](docs/RECONSTRUCTION.md) · [Accounting proof](docs/ACCOUNTING.md) · [Trajectories](docs/TRAJECTORIES.md) · [Population lab](docs/POPULATION.md) · [Recovery replay](docs/CHRONOLOGY.md) · [Ghost registry](docs/GHOST.md) · [Bankruptcy evidence](docs/BANKRUPTCY.md) · [Statement lab](docs/STATEMENT16.md) · [Coverage lab](docs/COVERAGE.md) · [Recovery lab](docs/RECOVERY.md) · [Capital review](docs/ROLLOVER.md) · [Quarterly watch](docs/QUARTERLY.md) |
| Credit and distress | [Distress radar](docs/LIQUIDITY.md) · [Lender distress](docs/DISTRESS.md) · [Secured parties and forecasting](docs/CREDIT-STUDY.md) · [After-cost return study](docs/CREDIT-RETURNS.md) · [Disclosure lab](docs/SURVEILLANCE.md) · [Capital preservation](docs/CAPITAL-REVIEW.md) · [Event timing](docs/TIMING.md) |
| Economy | [Fed and refinancing](docs/POLICY.md) · [Inflation and rates](docs/INFLATION-RATES.md) · [Economic vintages](docs/ECONOMIC-VINTAGES.md) · [Payroll replay](docs/PAYROLL.md) · [Allocation lab](docs/ALLOCATION.md) |
| Managed account | [Setup, limits and records](docs/MANAGED.md) · [Direction](docs/DIRECTION.md) |
| Current reading | [News and filings](docs/NEWS.md) · [Expansion signals](docs/NEWS.md#expansion-signals) · [Investment study, both signals failed](docs/INVESTMENT.md) |
| Forecasting | [Contract lab, forecast journal and system health](docs/PREDICTION-LAB.md) · [Kalshi markets](docs/KALSHI.md) · [Kalshi paper orders](docs/KALSHI-PAPER.md) |
| Freight and equipment | [Physical economy](docs/PHYSICAL-ECONOMY.md) · [Fleet monitoring](docs/FLEET.md) |

## What the checks establish

- [Verification report](docs/VERIFICATION.md) records measured results and remaining gaps.
- [Architecture and stage gates](docs/ROADMAP.md) separates implementation, experiments and approvals.
- [Strategy and statistics guide](docs/QUANT.md) defines timing, cost rules, validation, confidence intervals and metrics.
- [Sources and broker register](docs/SOURCES.md) covers Treasury refresh, candidate licenses, macro vintages, alternatives and three broker APIs.
- [SEC evidence index](docs/FILINGS.md) separates accepted filings from metadata actually received by the cutoff.
- [Ledger, API and recovery guide](docs/STORAGE.md) covers schema, controls and restoration.
- [Research notebook](docs/RESEARCH.md) gives the forecast equations, wealth assumptions, literature and optional Qwen setup.

## Rebuild and test

Run from this directory. The test suite needs Python with SQLite and Node.js 22 or 24. The application runtime has no Node dependency. The Linux release check used Node 24.24.0.

```sh
python3 -W error -m unittest discover -s tests
node --test tests/*.cjs
node --check web/app.js
node --check web/kalshi.js
node --check web/kalshi_paper.js
node --check web/managed.js
node --check web/connections.js
node --check web/news.js
python3 build_preview.py ../Oracle-Preview.html
```

The optional browser test requires Playwright for Python and a matching installed Chromium. The test uses a disposable home, a new browser profile and no account. Use a dedicated virtual environment if installing QA tools.

```sh
python3 -m pip install playwright==1.66.1
python3 -m playwright install chromium
python3 tests/ui_smoke.py
```

Set `ORACLE_TEST_BROWSER` to a compatible browser executable to use that installation instead. Tests never enable Qwen or a live feed. GitHub Actions runs the checks on every pull request. It publishes nothing.

**This GitHub repository is public.** Never commit private archives, ledgers, exports or personal data. The **Keep personal data out** check scans every push and pull request for likely account numbers, personal finances, credentials and personal email addresses. GitHub runs it after a push, when the content is already public. To stop a commit on your own computer first, run `git config core.hooksPath .githooks` once per copy. Patterns miss things, so still read the patch. The source tree runs without a Git bundle. Inter is bundled under its [SIL Open Font License](web/fonts/OFL.txt). The original verification and roadmap documents describe the 0.1.0 baseline. The equity update adds historical holding replay and action-aware strategy tests on authorized daily imports.

### Final listed sessions

Data discovery includes four 2025 exits and 527 checked daily observations. See [private archive setup and coverage limits](docs/SECURITY-HISTORY.md#final-listed-sessions--reviewed-december-26-2026) to reproduce the analysis and view local charts. Only summary statistics ship with the preview. Live trading remains disabled.

### Earlier and OTC prices

Open Data discovery → Earlier prices & OTC evidence. [Review the 82 source archives and reproduce the comparison](docs/SECURITY-HISTORY.md#earlier-and-otc-observations--december-26-2026). Sparse observations are excluded from backtests.

### Inspect OTC continuity

Data discovery → Earlier prices & OTC evidence lets you select a symbol, chart one uninterrupted period and inspect missing dates. [Coverage and listed price conventions](docs/SECURITY-HISTORY.md#otc-coverage-and-closing-conventions--december-26-2026) document the six OTC issues and the 278 matched reference dates.

The [December close review](docs/SECURITY-HISTORY.md#december-26-close-review-and-added-otc-histories) expands the OTC view to twelve legacy symbols. All 76 listed-price exceptions have a dated secondary check. The original last-minute bars and inferred prior closes remain separate.

The [November 2026 archive expansion](docs/SECURITY-HISTORY.md#november-2026-archive-expansion) brings the total to 1,881 OTC references across 19 symbols from 102 SEC archives. Gaps remain visible. Run `python auctions.py` to list the 76 sessions awaiting official closing prints. Live trading stays disabled.

[Three retail cancellations](docs/SECURITY-HISTORY.md#retail-equity-cancellations-reviewed-december-26-2026) extend the same sample to 1,958 OTC references across 22 symbols.

### Compare OTC histories

In Data discovery → Earlier prices & OTC evidence, expand **Compare OTC histories**. Choose 5, 20, 60 or 120 consecutive reference sessions and select Compare. Select a ticker to inspect its runs or export a JSON gap report for all 22 symbols. [Read the coverage audit](docs/SECURITY-HISTORY.md#otc-window-audit) before interpreting the counts.

[Review the seven Spirit and Proterra gaps](docs/SECURITY-HISTORY.md#seven-original-otc-gaps-reviewed-december-26-2026). The January 9 settlement correction brings OTC coverage to 1,961 references. Six of the seven target dates remain open.

### Quarterly watch

Open **Quarterly watch** to compare dated credit disclosures for Yellow, J.B. Hunt, Spirit Airlines and Proterra. Select a filing to replay the information available by that day and export a review. See [quarterly monitoring](docs/QUARTERLY.md) for the local SEC queue, calculations and coverage limits.

### Disclosure lab

Explore the [filing review queue and six-horizon warning study](docs/SURVEILLANCE.md). Includes offline replay, recovery comparisons and a separate opt-in local SEC metadata collector.

### Capital preservation experiment

[Results and archive replay](docs/CAPITAL-REVIEW.md) explain the new Disclosure lab controls, 148 filing classifications and six-company after-cost comparison. Both rules underperformed in this window.

### Financial distress timing

Open **Event timing** to replay SEC acceptance, compare delayed entries and measure results against an equal-cash control. [Study, source limits and archive replay](docs/TIMING.md).
