# Task reference

[Guide home](Home.md) · [Five-minute check](Start.md) · [All documents](Directory.md)

## Kalshi markets

Launch the local Python app, open **Kalshi markets** and choose **Load markets** to see monthly CPI contracts. You can also select Fed rates, New York weather or enter a public series ticker. Select a contract and choose **Load bids** for its order book. Each refresh is manual.

No key is needed for public markets. Use this view only for your own trading as a Kalshi member under the [Developer Agreement](https://kalshi.com/developer-agreement). Quotes stay out of the main ledger, forecasts, reports and offline preview. Oracle cannot submit real orders. See [how to read the snapshots and test the connection](../KALSHI.md).

**Paper orders.** Pick a contract and choose **Write paper order**. Oracle checks your limits, then waits for you to approve that one order. After approval the desk rechecks limits, available quantity and fees. A fill can be partial or refused. The prices used are saved in a separate ledger on your computer. See [Kalshi paper orders](../KALSHI-PAPER.md).

**Optional Linux balance view.** Review [local setup and read-only permissions](../KALSHI.md#private-balance-on-linux). Run `/usr/bin/python3 -I -B install_desktop.py` once from this directory, then open **B.A.R.T.A Oracle** on the desktop. Alternatively run `sh Start-Kalshi.sh`. Open **Connections** to add, replace, check or remove your key in a separate window outside the browser. Oracle checks a saved key offline at launch and still opens without one. After you confirm permissions, **Check connection** makes one read without displaying amounts. **Show balance** and **Refresh balance** each make a separate read. Use **Shut down Oracle** when finished. The usual research launcher leaves private access off.

## Contract research and forecast validation

Open the [Linux station menu](../STATION58.md) with `sh Station.sh menu` for cooldowns, individual weather checks, backup verification and optional timer controls. Recurring operation requires explicit approval.

Use [Forecast operations](../OPERATIONS57.md) to review missed windows, seasonal coverage and progress through the primary and replication samples. An eligible outcome requires a qualifying afternoon forecast and verified climate report. All counts are for research only.

For [station checks and recovery](../CONTINUITY56.md), select **Check weather once**. The optional Linux weather timer stays off until confirmed. Use Health to inspect overnight gaps and verify the public journal before interpreting results.

Open **Forecasts → [Forecast center](../FORWARD55.md)** to inspect scheduled events, prospective weather records, calibration, evidence, model comparisons and collection health. Collection is opt-in. The research journal is separate from the manual ledger and has its own backup command. Build a public, disconnected review with `python3 build_preview.py --forecast-center preview.html`. All research remains **ABSTAIN**.

Open **Forecasts → [Event intelligence](../EVENT54.md)** for CPI, Fed decisions and the Central Park high. Review release clocks, historical distributions, calibration, misses, model comparisons, data gaps and hypothetical costs. The public snapshot works offline. All three studies abstain. The [paper journal](../PREDICTION-LAB.md) keeps model versions and cumulative results separate by cohort.

Open **[CPI forecast lab](../CPI53.md)** to replay 95 first releases, compare probability scores, test hypothetical costs and review a separate practice question. The result remains **ABSTAIN**.

Open **Kalshi markets** and load a contract and its bids to examine the **Contract lab**. Check the applicable fee model first. The calculator uses only the displayed public book. No data flows from this view into the **Forecast journal**. The journal records your own locked probabilities, optional benchmarks and sourced outcomes in the local paper ledger. Use **System health** for deep verification, backup controls and recovery guidance. See the [walkthrough, calculations and limitations](../PREDICTION-LAB.md).

## A five-minute evaluation

| Open | What to try | What to look for |
|---|---|---|
| Overview | Select a historical date or a heatmap cell. Move over the plot or use arrow keys. | All yield comparisons stop at the chosen observation. One basis point is 0.01 percentage point. No available date means no estimate. |
| Equity history | Buy at the August 6 close and compare with August 7. | Only the earlier holder accrues the dividend. Both holdings split four ways. |
| Forecast audit | Open the score table and inspect individual predictions. | On both the 246-date snapshot and the 58-date subset, conditioning on the last yield direction scored worse than a simple frequency baseline. No capital is involved. |
| Strategy lab | Leave defaults in place, run, test robustness, then inspect the previously reported final fifth in the verification guide. | LAB trend wins the development comparison but trails hold by 2.12 percentage points in the last fifth. Viewing that result contaminates reuse. The journal preserves failed engine runs and reveals. |
| Market replay | Predict the next close, step one bar and change the disclosure lag. | A forecast is graded by squared error. The timing experiment compares an unavailable entry with the first open following publication. Both use fictional events. |
| Wealth simulator | Change the cash reserve, monthly contribution, fee or inflation assumption. Compare adding $200 each month. | All 3,000 paths share a seed. Inspect purchasing power, fee impact, shortfall and the timing of a 30% shock. Assumptions are examples. |
| Research council and Exposure map | Review the risk objection and select a Kansas wheat link. | Rule-based evidence, counterarguments and next tests come from explicitly named sources. |
| Paper desk | Try buying 20 LAB shares, then preview one. Write a test reason and exit. Optionally confirm one hypothetical fill. Test stop and restart. | 20 breaches the cap. A single simulated share costs $131.35 plus $0.14. Expected cash is $9,868.51 and equity is $9,999.86. Stop persists. |
| Data & integrity | Download the sample CSV, supply source, date and rights, import it, then select it. Verify receipts and create a backup. | A series may be structurally valid without being suitable for investment research. Preserve the receipt away from the primary disk. |
| Decision journal | Record a rejected idea and export the reviewed history. | The interface shows the newest 200 entries. The SQLite backup includes full history. |

Use Ctrl+K or Command+K for local evidence lookup. The sun or moon changes theme. The download button exports the selected view to JSON or opens the print dialog. The latter can save a PDF through the browser. The standard launcher does not install a scheduler. The optional Linux station timer has a separate lifecycle.

## Rebuild and test

Run from the repository root. The test suite needs Python 3.12+ with SQLite and Node.js 22 or 24. The application runtime has no Node dependency. The Linux release check used Node 24.24.0.

```sh
python3 -W error -m unittest discover -s tests
node --test tests/*.cjs
node --check web/app.js
node --check web/kalshi.js
node --check web/kalshi_paper.js
node --check web/managed.js
node --check web/decisions.js
node --check web/connections.js
node --check web/news.js
node --check web/reading.js
node --check web/moves.js
node --check web/picture.js
node --check web/strategies.js
node --check web/odds.js
python3 build_preview.py ../Oracle-Preview.html
```

The optional browser test requires Playwright for Python and a matching installed Chromium. The test uses a disposable home, a new browser profile and no account. Match the browser job in the workflow for optional key tests. Use a dedicated virtual environment if installing QA tools.

```sh
python3 -m pip install playwright==1.66.1
python3 -m playwright install chromium
python3 tests/ui_smoke.py
```

Set `ORACLE_TEST_BROWSER` to a compatible browser executable to use that installation instead. Tests never enable Qwen or a live feed. GitHub Actions runs the checks on every pull request. It publishes nothing.

**This GitHub repository is public.** Never commit private archives, ledgers, exports or personal data. The **Keep personal data out** check scans every push and pull request for likely account numbers, personal finances, credentials and personal email addresses. GitHub runs it after a push, when the content is already public. To stop a commit on your own computer first, run `git config core.hooksPath .githooks` once per copy. Patterns miss things, so still read the patch. The source tree runs without a Git bundle. Inter is bundled under its [SIL Open Font License](../../web/fonts/OFL.txt). The original verification and roadmap documents describe the 0.1.0 baseline. The equity update adds historical holding replay and action-aware strategy tests on authorized daily imports.

## Historical investigations

### Final listed sessions

Data discovery includes four 2025 exits and 527 checked daily observations. See [private archive setup and coverage limits](../SECURITY-HISTORY.md#final-listed-sessions--reviewed-december-26-2026) to reproduce the analysis and view local charts. Only summary statistics ship with the preview. Live trading remains disabled.

### Earlier and OTC prices

Open Data discovery → Earlier prices & OTC evidence. [Review the 82 source archives and reproduce the comparison](../SECURITY-HISTORY.md#earlier-and-otc-observations--december-26-2026). Sparse observations are excluded from backtests.

### Inspect OTC continuity

Data discovery → Earlier prices & OTC evidence lets you select a symbol, chart one uninterrupted period and inspect missing dates. [Coverage and listed price conventions](../SECURITY-HISTORY.md#otc-coverage-and-closing-conventions--december-26-2026) document the six OTC issues and the 278 matched reference dates.

The [December close review](../SECURITY-HISTORY.md#december-26-close-review-and-added-otc-histories) expands the OTC view to twelve legacy symbols. All 76 listed-price exceptions have a dated secondary check. The original last-minute bars and inferred prior closes remain separate.

The [November 2026 archive expansion](../SECURITY-HISTORY.md#november-2026-archive-expansion) brings the total to 1,881 OTC references across 19 symbols from 102 SEC archives. Gaps remain visible. Run `python auctions.py` to list the 76 sessions awaiting official closing prints. Live trading stays disabled.

[Three retail cancellations](../SECURITY-HISTORY.md#retail-equity-cancellations-reviewed-december-26-2026) extend the same sample to 1,958 OTC references across 22 symbols.

### Compare OTC histories

In Data discovery → Earlier prices & OTC evidence, expand **Compare OTC histories**. Choose 5, 20, 60 or 120 consecutive reference sessions and select Compare. Select a ticker to inspect its runs or export a JSON gap report for all 22 symbols. [Read the coverage audit](../SECURITY-HISTORY.md#otc-window-audit) before interpreting the counts.

[Review the seven Spirit and Proterra gaps](../SECURITY-HISTORY.md#seven-original-otc-gaps-reviewed-december-26-2026). The January 9 settlement correction brings OTC coverage to 1,961 references. Six of the seven target dates remain open.

### Quarterly watch

Open **Quarterly watch** to compare dated credit disclosures for Yellow, J.B. Hunt, Spirit Airlines and Proterra. Select a filing to replay the information available by that day and export a review. See [quarterly monitoring](../QUARTERLY.md) for the local SEC queue, calculations and coverage limits.

### Disclosure lab

Explore the [filing review queue and six-horizon warning study](../SURVEILLANCE.md). Includes offline replay, recovery comparisons and a separate opt-in local SEC metadata collector.

### Capital preservation experiment

[Results and archive replay](../CAPITAL-REVIEW.md) explain the new Disclosure lab controls, 148 filing classifications and six-company after-cost comparison. Both rules underperformed in this window.

### Financial distress timing

Open **Event timing** to replay SEC acceptance, compare delayed entries and measure results against an equal-cash control. [Study, source limits and archive replay](../TIMING.md).
