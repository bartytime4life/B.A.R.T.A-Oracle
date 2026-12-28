# B.A.R.T.A Oracle · Equity research preview

See [Statement lab](docs/STATEMENT16.md) for the v14 cash bridges, issuer discontinuities and filing lag test.
See [Financial ghost registry](docs/GHOST.md) for the 461-case investigation, recovered operating cash flow, separate event register and offline v13 rebuild.
See [Recovery replay](docs/CHRONOLOGY.md) for v12, chronological selection, filing investigation and prediction uncertainty.
See [Population lab](docs/POPULATION.md) for v11, the expanded cash-flow experiment and a selection bias warning.
See [Financial trajectories](docs/TRAJECTORIES.md) for the version 10 recovery study, cash-flow controls and model limitations.
See [Accounting proof](docs/ACCOUNTING.md) for the version 9 source ledger, quarterly comparisons and remaining limitations.
See [Quarter bridge](docs/RECONSTRUCTION.md) for v8 filing reconciliation, provisional arithmetic and the frozen cash-flow experiment.
See [Financial X-Ray](docs/XRAY.md) for the quarterly evidence database, filing reviews and inconclusive recovery screen.
A local investment research workbench. **Research only.** Historical data includes [daily ECB exchange rates and regime research](docs/REGIMES.md), Treasury yields and selected Apple and NVIDIA corporate-action windows. See the [equity replay guide](docs/EQUITIES.md). LAB is a fictional price path. The separate paper ledger uses a fixed mark to test accounting. The default app runs without account access. Linux users can opt in to a separate Kalshi balance reader. Oracle has no live execution route or automatic promotion.
See [continuous U.S. stock imports and delisting controls](docs/US-HISTORY.md) for the optional private archive.
See [Financial Data Discovery Engine](docs/DISCOVERY.md) for EquitAI scores, source search and filing and delisting checks.
See [Security history](docs/SECURITY-HISTORY.md) for issue identifiers, original SEC figures, private daily prices and exit outcomes.
See [Physical economy](docs/PHYSICAL-ECONOMY.md) for carrier histories, trade flows, federal contracts and revenue experiments.
See [Fleet monitoring and equipment finance](docs/FLEET.md) for the optional daily watcher, offline CSV delivery and Colorado UCC sample.
See [Multi-state secured parties and forecasting](docs/CREDIT-STUDY.md) for organization matches and the two-issuer financing test.
See [Lender distress](docs/DISTRESS.md) for the Chapter 11 warning test and acquisition exclusions.
See [Distress radar](docs/LIQUIDITY.md) for maturity schedules, cash shocks, warning tests and limitations.

See [After-cost return study](docs/CREDIT-RETURNS.md) for historical UCC exhibits, bankruptcy cases and the rejected two-stock rule.


## Start here

1. Extract the entire ZIP to a directory you control. Keep the web folder with the Python files. For actual research data use a private encrypted volume. Ledger files, CSV archives, journals and exports are unencrypted at the application layer. Keep personal account data and credentials out.
2. With Python 3.11 or newer including SQLite, double-click **Start-Oracle.cmd** on Windows. On macOS use **Start-Oracle.command** or run `python3 oracle.py` in Terminal. On Linux run `sh Start-Oracle.command`. If the Windows launcher is unavailable, open a terminal in the extracted folder and run `py -3 oracle.py`. No administrator rights, Node packages, Python packages, API keys or GPU required for the app.
3. A browser window opens on a random loopback port. Keep that terminal open. If the launch page is missing, stop with Ctrl+C and run `python3 oracle.py --no-browser` (Windows uses `py -3` in place of `python3`). Open the printed private session link on that same computer. Never share this link.
4. Press Ctrl+C in the terminal when done. Closing the tab alone leaves the local process running. The [storage guide](docs/STORAGE.md) describes the shared Linux workspace, default directory and explicit overrides. Use one process per ledger. Verify any DATA14TB mount before writing to it. Store large files outside this source tree on designated high-capacity storage. Direct the optional archive commands there explicitly.

The companion single-file HTML works offline in a modern browser, including the strategy engine and simulator. The preview keeps its journal only in memory. Export it before reloading. Use the Python launchers for the persistent ledger, validated imports, paper orders, verification and backups. A mobile file previewer may block JavaScript. Do not expose the local server to the LAN to get around that.

## Kalshi markets

Launch the local Python app, open **Kalshi markets** and choose **Load markets** to see monthly CPI contracts. You can also select Fed rates, New York weather or enter a public series ticker. Select a contract and choose **Load bids** for its order book. Each refresh is manual.

No key is needed for public markets. Use this view only for your own trading as a Kalshi member under the [Developer Agreement](https://kalshi.com/developer-agreement). Quotes stay out of the ledger, forecasts, reports and offline preview. Oracle cannot submit orders. See [how to read the snapshots and test the connection](docs/KALSHI.md).

**Optional Linux balance view.** Review [local setup and read-only permissions](docs/KALSHI.md#private-balance-on-linux). Run `/usr/bin/python3 -I -B install_desktop.py` once from this directory, then open **B.A.R.T.A Oracle** on the desktop. Alternatively run `sh Start-Kalshi.sh`. Launch checks the files offline. After you confirm permissions, **Check connection** makes one read without displaying amounts. **Show balance** and **Refresh balance** each make a separate read. Use **Shut down Oracle** when finished. The usual research launcher leaves private access off.

## Contract research and forecast validation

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
node --test tests/quant.test.cjs tests/science.test.cjs tests/policy.cjs tests/contracts.test.cjs
node --check web/app.js
node --check web/kalshi.js
python3 build_preview.py ../Oracle-Preview.html
```

The optional browser test requires Playwright for Python and a matching installed Chromium. The test uses a disposable home, a new browser profile and no account. Use a dedicated virtual environment if installing QA tools.

```sh
python3 -m pip install playwright==1.66.1
python3 -m playwright install chromium
python3 tests/ui_smoke.py
```

Set `ORACLE_TEST_BROWSER` to a compatible browser executable to use that installation instead. Tests never enable Qwen or a live feed. The included GitHub Actions definition is a proposed CI matrix, with no publishing step.

The private GitHub source tree runs without a Git bundle. Inter is bundled under its [SIL Open Font License](web/fonts/OFL.txt). The original verification and roadmap documents describe the 0.1.0 baseline. The equity update adds historical holding replay and action-aware strategy tests on authorized daily imports.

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

## Allocation lab

[Phase 30 historical comparison, evidence and replication](docs/ALLOCATION.md) · exploratory only · ABSTAIN.

## Payroll replay

[Phase 30C-1 · first estimates, revisions and as-of controls](docs/PAYROLL.md). Historical research only.

## Economic vintages

[Phase 30C-2A · SQLite reconstruction, original and as-known payroll releases](docs/ECONOMIC-VINTAGES.md).

## Inflation and interest rates

[Phase 30C-2B · CPI editions, retrospective curves and SQLite v2](docs/INFLATION-RATES.md).

[Phase 30C-2B-4/5 · Federal Reserve timeline, corporate refinancing stress and SQLite v3](docs/POLICY.md).

[Phase 30C-2B-6 · Reconciled schedules and annual after-cost capital review](docs/ROLLOVER.md).

[Phase 30C-2B-7 · Recovery lab, SEC panel and financing events](docs/RECOVERY.md).

[Phase 30C-2B-8 · Filing coverage, fiscal-year comparisons and security history](docs/COVERAGE.md).
