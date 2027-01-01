# Verification record

## Security scan · January 1, 2027

[Wapiti](https://wapiti-scanner.github.io/) 3.3.8, a tool that attacks a running web app to find holes, ran for about two minutes against the local server. The private mode was on, with a temporary home, an empty ledger and no key. Wapiti cannot start a session, so a small stand-in added the session to each request and gave it 66 kinds of request to attack. HawkScan, the tool first planned, was not used, because no HawkScan key was available.

| Found | Answer |
|---|---|
| Unknown methods such as PUT got the library's own error page, without Oracle's protective headers | **Fixed**, with a [test](../tests/test_server.py). Nothing private was on that page. |
| A malformed request line got a reply without headers on Python 3.12, or no reply on newer versions. Found by the Mac checks, not by Wapiti | **Fixed**, with a test. Nothing private was in the reply. |
| No HTTPS, reported twice | Expected. The server answers only on this computer, and refuses any other host name, origin or session. |
| "Server error" on a Kalshi lookup | False alarm. It is the message for "Kalshi could not be reached", because the test computer has no access to it. |
| Methods that differ from GET, 108 notes | Information only. All were refused. |

It found no way to inject SQL, commands or scripts, read other files, or make Oracle call another address. No request caused an unhandled error.

**Limits.** Many test values were refused before they reached deeper code. The installer, the updater and the key windows are not web pages, so this scan did not cover them. Repeat it after a large change to the server.

## Checks · December 31, 2026

Run on Linux on [8673c75](https://github.com/bartytime4life/B.A.R.T.A-Oracle/commit/8673c75f7f9e24fba05c06baed3e4b8519a2816e), which adds the list of what needs the owner, copies of all records and the evening switch. **HOLD / ABSTAIN.**

| Check | Result |
|---|---|
| Python suite, Python 3.13.18 | 838 run with no failures, 8 skipped. One skipped group needs a user that is not root. GitHub runs it. |
| JavaScript suite | 57 passed |
| Single-file preview | Built, 8.5 MB |
| Browser test, Chromium 159 | Passed for the local app and the preview, with made-up accounts, prices and replies |
| Copies and restore | Five made-up records came back after their folder was deleted. Each passed its check and ended at the same last entry. |
| A bad day | Five problems at once, one press each in the list |

**Not tested:** a real USB drive or share, a real desktop note, the real window that asks for the folder, a real weather timer, real Kalshi, Alpaca or EODHD replies, a real phone, and a live AI model. The other drive in the tests is a stand-in, because the test computer has one disk. GitHub Actions covers Windows and macOS on Python 3.12 and 3.14. See the Actions tab.

## Linux follow-up on 30 December 2026

With the guide and fixture changes on [65f10be](https://github.com/bartytime4life/B.A.R.T.A-Oracle/commit/65f10be18a91f2ec5f42beb687a05af4e68cb64a), all 643 Python 3.12 tests passed, including the five desktop cases below. The browser suite passed with a temporary home, synthetic accounts, Chromium and Playwright 1.66.1. This includes loopback and offline sessions. The 57 JavaScript tests passed on 54a3a4d. No live provider, real account, scheduled task or investment outcome was tested.

The first environment could not import two optional modules. A separate package path then failed the synthetic folder check because the helper starts with Python isolation. A clean virtual environment with cryptography 51.0.1 resolved both problems. Keep the isolation flag. Check [Mac jobs](https://github.com/bartytime4life/B.A.R.T.A-Oracle/actions/workflows/macos.yml) separately. Physical device checks and human approval of screenshots remain open.

Two historical NSCC links in [Security history](SECURITY-HISTORY.md) returned HTTP 404 from the review environment. Retain the original citations and independently retrieve notices A9338 and A9538 before relying on those settlement dates.

## Earlier review on 30 December 2026

Source [6ace752](https://github.com/bartytime4life/B.A.R.T.A-Oracle/commit/6ace752ddb4cd695003d1bffe4527bac4bfde569). The results below describe this source before documentation changes. **HOLD / ABSTAIN.**

| Check | Observation | What remains |
| --- | --- | --- |
| Local Linux, Python 3.12.16 | 627 of 632 passed. Three failures and two errors. | Desktop activation could not create Unix sockets here. Repeat the five cases on Linux. |
| Node 24.24.0 | 57 of 57 passed | Simulated studies and calculations only |
| Offline build | Standard single-file reader built | Browser launch unavailable here. No fresh screenshots or hardware sign-off. |
| GitHub Actions | [Offline build](https://github.com/bartytime4life/B.A.R.T.A-Oracle/actions/runs/52778954418) and [privacy](https://github.com/bartytime4life/B.A.R.T.A-Oracle/actions/runs/52778954384) succeeded | [macOS](https://github.com/bartytime4life/B.A.R.T.A-Oracle/actions/runs/52778954456) reported failure with both jobs cancelled. No Mac verdict. |

See [reproduction commands](guide/Reference.md#rebuild-and-test) and [release checks](guide/Engineering.md). The affected cases are `test_desktop_opens_without_a_key` in test_kalshi_keys and `test_controls_cannot_start_or_read`, `test_full_local_cycle_uses_one_server_and_one_ledger`, `test_other_ledger_does_not_reopen_previous_session` and `test_reopen_then_restart` in test_linux_desktop. Permission errors were observed in activation. Assertion failures still need a normal desktop rerun. Do not suppress the failures.

### Documentation branch

The follow-up run added two offline documentation tests. **629 of 634 Python cases passed**, with the same five unresolved desktop cases. The focused server, stock, core and documentation runs passed 12, 93, 19 and 2 tests respectively. These are subsets. Both offline builds completed. A disposable HTTP exercise verified the 20-share refusal, single LAB fill, stop, backup and persistent stop after restart. The foreground launcher exited cleanly on interrupt. UI screenshot capture and physical devices remain unverified.

<a name="current-checks--december-28-2026"></a>

## Earlier checks · December 28, 2026

Run on Linux at `main` commit `62e6866`.

| Check | Result |
|---|---|
| Python suite | 304 run on Python 3.12 and 3.13 with no failures. 6 skipped |
| JavaScript suite | 55 passed on Node 22 |
| Single-file preview | Built |
| Browser test | Passed in Chromium with Playwright 1.62.0, for both the local app and the preview |

Use Python 3.12 or newer. On 3.11 two study replays (`test_credit` and `test_liquidity`) fail an exact comparison with the published numbers.

GitHub Actions also covers Windows and macOS on Python 3.12 and 3.14. See the Actions tab for the latest result. Mac jobs are sometimes cancelled because GitHub has no free Mac runner, so check that they ran. No real phone, GPU or live data feed was tested.

The rest of this page is the original 0.1.0 record. Its counts and gaps describe that release.

## Original record · 0.1.0

Evaluated 26 December 2026. Approved scope in this report means the checks support local research use. No trading authority, financial endorsement or production acceptance is implied.

### Results

| Check | Observation | Interpretation |
|---|---|---|
| Python automated suite | 52 passed, zero failed under each of CPython 3.12.16 and 3.13.5 on Debian Linux | Same 52 cases rerun on a second interpreter. Includes ledger, adapters, HTTP lifecycle, SEC, Treasury, Qwen boundaries and recovery. |
| JavaScript automated suite | 31 passed, zero failed under Node 24.24.0 | Quantitative engine, time order, execution, return calculations, uncertainty, forecasts, scenarios and timing checks. |
| Data lineage | 12 monthly Treasury XML responses retrieved through the official feed, January through December 24. The original 812 overlapping observations agreed. | 246 distinct dates, 14 tenors, 3,444 values. All raw response hashes and normalized values validated. No release-time guarantee. |
| UI test | Local and single-file tests passed with Chromium 143.0.7499.0 and Playwright 1.62.0 | 10 views at 390, 820 and 1360 CSS pixels wide. No page overflow in those runs. Inspected desktop and mobile renderings. These are browser viewport emulations. |
| Interactive workflows | Local run retained 18 events. Preview retained 10 in memory for that run. | Covered date changes, chart keyboard inspection, themes, assistant response and denial, strategy, statistical stress, final reveal, export, predictions, scenario changes, comparison, evidence links and decisions. |
| Paper controls | A 20-share buy was rejected. One approved share resulted in $9,999.86 equity. Stop persisted through reload. | The ledger handles synthetic accounting only. Tests cover duplicate, replaced, stale and concurrent confirmations, overexposure, turnover, cash and sale limits. |
| Integrity and recovery | Verified imported raw text and version identity, forced a false verification response in the browser and observed a refusal, created a backup, restored to a new file and matched history. | Preserve a separate receipt and backup. The on-disk history is tamper-evident within the stated trust assumptions. |
| Optional model | Local call defaulted to unavailable. Mock response checks passed. | No workstation model or GPU run. |
| Loading time | One desktop measurement to first visible rate chart was 612 ms on loopback and 329 ms on the single-file build. | Single observations on the development machine. No service-level or mobile performance claim. |

An additional development cross-check used separate decimal calculations for 10,000 attempted LAB orders at ten fixed marks. There were 7,427 denials, 1,079 buys and 1,494 sales, including 1,318 partial sales. No discrepancy was observed in that exercise. It was a one-off development check, excluded from the count of 83 repeatable unit and integration tests. The persistent tests include shorter randomized round trips.

### Scientific observations

| Experiment | Baseline | Challenger | Assessment |
|---|---:|---:|---|
| 10Y direction, 234 targets | 0.253225 | 0.256987 | Lower Brier is better. Baseline wins descriptively. |
| 10Y direction, last 58 dates, 46 targets | 0.251037 | 0.259404 | Same ordering. Overlapping evidence. |
| Synthetic development, price return net of modeled charges | +1.0941% | +2.9525% | Trend ahead by 1.8584 percentage points. |
| Synthetic final fifth, price return net of modeled charges | +25.23% | +23.10% | Trend behind by 2.12 percentage points on unrounded values. Paired interval crosses zero. |

The Treasury tests measure forecast calibration for a historical yield direction. They contain no portfolio profit. LAB tests are diagnostics on invented data. No current holding, investment recommendation or actual after-tax financial performance was evaluated.

### Remaining evidence gates

- Windows, macOS, phone hardware, Python 3.14 and GPU execution were not exercised. The CI matrix has not run on GitHub.
- SEC metadata tests used fixtures and simulated responses. No SEC contact identity was supplied. The optional Qwen provider was mocked. Neither integration should be treated as live-verified.
- No consolidated market-data permission, historical equity universe, corporate-action ledger, actual cash benchmark or prospective paper record was available.
- No external broker, OS credential service, application-level encryption, production deployment, unattended data service or live account was used. There is no automated path from a test to an order.
- Inspect the field definitions and limitations in the research, source and storage guides before using results. Any new provider or model version requires renewed validation.

The release includes source, an offline Git history, input captures, dependency information, unit tests, an optional browser test and a SHA-256 file manifest. For a full recovery, keep this release in addition to any later private ledger backup. Reproducing the test outcomes does not reproduce an investment edge.
