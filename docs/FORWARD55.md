# Forecast center · Phase 55

**ABSTAIN.** The [registered protocol](FORWARD55-PROTOCOL.md) separates the new station experiment from historical diagnostics and the [manual journal](PREDICTION-LAB.md). All account and exchange controls remain separate. No private data, automatic service installation, schedule activation, trading signal or investment return is part of this release.

## Operator guide

Open **Forecasts → Forecast center**. Today shows intake status. Calendar marks upcoming scheduled releases and recorded weather targets. Forecast shows the five locked distributions, their inputs and subsequent issues. Journal keeps separate morning and afternoon entries. Models and Calibration let you switch between historical CPI and the selected prospective weather panel. Errors replays disagreements. Evidence shows provenance. Market handles temporary hypothetical costs. Health shows source failures, receipt tip, disk usage and timer status.

Run the following from the checkout on Linux. The app and CLI use the same [home selection](STORAGE.md). A custom desktop home must be repeated with `--home`. Use a private owner-only directory outside Git. Keep an approved storage mount available before writing to it. There is no archive downloader.

```sh
/usr/bin/python3 -E -s -B field55.py status
/usr/bin/python3 -E -s -B field55.py collect
/usr/bin/python3 -E -s -B field55.py verify
```

One collection makes bounded HTTPS GETs to allowlisted government sources. The first eligible weather observation registers one immutable paper forecast per lead. It cannot edit or replace an existing lock. The browser performs no collection at startup. A fresh attempt waits 15 minutes between checks of the same weather source and six hours for economic sources. Network timeouts and selected transient server errors get at most one retry. Rate limits, denial, missing metadata and invalid inputs do not trigger rapid retries. A provider failure leaves independent sources available. Check Health after running. An unavailable feed cannot support a result.

**Only after the operator approves recurring collection**, choose Enable weather timer in Health and confirm the prompt, or run the first command below. New timers and terminal watches collect only NWS weather. The timer runs at minutes 10 and 40 of each hour through the Linux user service manager. It is transient. It can run with the browser and server closed. Disabling it prevents future runs. An in-progress transaction may finish. Stop it before changing checkout or home. Recheck after logout or restart.

```sh
/usr/bin/python3 -E -s -B field55.py enable --confirm-recurring
/usr/bin/python3 -E -s -B field55.py status
/usr/bin/python3 -E -s -B field55.py disable
```

If the user service manager is unavailable, a separately approved foreground alternative is `/usr/bin/python3 -E -s -B field55.py watch --confirm-recurring`. It starts immediately, waits 30 minutes between passes and stops with Ctrl+C. Keep its terminal open. Choose only one scheduler. Health reports systemd status and terminal watch status separately. A separate directory lock prevents overlapping collectors. No automatic upgrade, boot service or remote notification is installed.

An offline reader can be generated with `python3 build_preview.py --forecast-center preview.html`. It contains only the public study. No prospective journal, collection or local model is embedded.

## Receipt design and recovery

The existing manual forecast journal remains the place for manual practice, rejections and holdouts. The new prospective tab uses a separate `forward55/public.sqlite3` under the selected home so collection does not take the application ledger lock. It has no endpoint for importing probabilities, backdating, rejecting a losing forecast, deleting rows or changing a cohort. Every transaction appends evidence, possible locks, later outcomes and a compact run report. Weather and economic collection use [separate transactions](CONTINUITY56.md). An interruption rolls back the unfinished group. Malformed and missing inputs appear as rejected or insufficient attempts without creating scored predictions. A new edition cannot overwrite the original. A correction or ambiguous coverage moves an affected result to disputed, retaining the earlier outcome. Only resolved results enter the current scores.

Every observed item has a public source URL, SHA-256 of the response, parsed observation fingerprint, source clock when known, local UTC receipt time, edition, method, units, source guidance and quality status. The raw payload is discarded. Duplicate normalized observations are suppressed. The ledger records subsequent check times. Clock rollback stops writes. Sequence, timestamp, type, canonical JSON payload and parent digest form a SHA-256 chain. Verification replays this chain and the SQLite integrity check. This is local tamper evidence. It cannot prove a trustworthy wall clock or detect a complete rewrite or truncation without an independent saved reference. Keep the tip privately and use `verify --expect-head DIGEST` against that exact snapshot.

The manual ledger backup is separate. Use `field55.py backup` for the public journal. It verifies a snapshot, returning a basename within the forward55 directory and a SHA-256 digest. Keep both privately with an independent backup on approved storage. Restore requires the expected file digest and an unused target. Original files remain intact.

```sh
/usr/bin/python3 -E -s -B field55.py backup
/usr/bin/python3 -E -s -B field55.py restore --source "$SNAPSHOT" --sha256 "$DIGEST" --home "$NEW_PRIVATE_HOME"
/usr/bin/python3 -E -s -B field55.py verify --home "$NEW_PRIVATE_HOME"
```

## Public evidence

- [NWS point matrix](https://forecast.weather.gov/product.php?site=OKX&issuedby=OKX&product=PFM&format=txt&version=1&glossary=0) and [CLINYC](https://forecast.weather.gov/product.php?site=OKX&issuedby=NYC&product=CLI&format=txt&version=1&glossary=0) rotate. Validate WMO headers, Eastern clocks, Central Park coordinates, date columns, next daytime high and full climate-day labels. The [KNYC station observation](https://api.weather.gov/stations/KNYC/observations/latest) supplies context only. The station observation time is distinct from issuance. Polling can miss intermediate versions. See [NWS use](https://www.weather.gov/disclaimer) and [service guidance](https://www.weather.gov/documentation/services-web-api).
- Resolve using the first full next-day climate report observed within 65 minutes of issuance. Require a check before local midnight and no gap over 65 minutes through receipt. Accept an explicitly partial climate product as a check only. An interruption, missed check, corrected edition or changed high can prevent scoring. A run after three complete waiting days voids unresolved cases. A daily maximum may occur overnight. Hourly observations never fill a missing climate maximum.
- The [Board calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) supplies the latest statement and implementation link. [H.15](https://www.federalreserve.gov/releases/h15/) supplies the effective rate. [FCI-G](https://www.federalreserve.gov/econres/notes/feds-notes/a-new-index-to-measure-us-financial-conditions-20230630.html) supplies the latest monthly baseline. [Treasury par yields](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve) are daily 3-month, 2-year and 10-year market rates. Missing publication clocks stay unknown. No interpolation or time-sensitive model use. [Board reuse guidance](https://www.federalreserve.gov/disclaimer.htm).
- The [pinned context](../evidence/forward55-context.json) lists the dated November 2026 BLS CPI components, PPI, trade prices, payroll and unemployment announcements and December Board projections. Verify the linked releases by date and bulletin number. Published times are separate from unknown historical local receipt times. No inferred market consensus, release surprise or proprietary expectations series. The automatic BLS path checks release identities only. It may be denied. Never substitute undated or revised prints. [BLS guidance](https://www.bls.gov/opub/copyright-information.htm).
- The [policy extension](../evidence/forward55-policy.json) contains 24 regular meetings from 2009 through 2011, all holds. Exclude the May 2010 conference call. The combined 2009–15 panel contains 56 decisions and just one hike. Keep the 2026 panel separate. To rebuild, save the three Board historical calendar pages as `fomchistoricalYYYY.htm`, their regular meeting statements as `monetaryYYYYMMDDa.htm` and minutes as `fomcminutesYYYYMMDD.htm`. Use the public statement path `/newsevents/pressreleases/monetaryYYYYMMDDa.htm`. Compare `LC_ALL=C python3 -B forward55_history.py "$PUBLIC_ARCHIVE" | cmp - evidence/forward55-policy.json`. Raw-page changes require review.

## What the experiments show

The 2015 diagnostic is post hoc. Every changed decision had a point high of 59°F or 60°F. Raw classification said No. The logistic classifier said Yes. At 59°F it fixed four calls and introduced seven misses. At 60°F it fixed six. That leaves three fewer misses across 361 days. No generalization claim follows. The newly frozen model uses the historical 724 eligible pairs as development data. The morning lead and alternate thresholds remain exploratory.

| CPI development panel | N | Eligible prior frequency | Prior headline Brier | Headline and core Brier | Difference with core, approximate 95% interval |
|---|---:|---:|---:|---:|---:|
| 2002–07 | 72 | 0.259829 | 0.254544 | 0.255408 | −0.000661 to +0.002388 |
| 2008–Nov 2015 | 95 | 0.231137 | 0.217263 | 0.217080 | −0.001436 to +0.001071 |

The 72 earlier cases reuse visible training history solely for a diagnostic. Keep them separate from the original 95, whose [original results](EVENT54.md) stand. The eligible prior frequency here requires a complete predecessor. Both incremental intervals include zero. Retain the unsuccessful core comparison. No new economic model qualified for promotion.

Effective counts apply a conservative positive dependence adjustment to the loss series. Constant losses have unknown effective count. Five calibration bins show the mean predictions and observed fractions. Stability is mean absolute change between consecutive forecasts. Only the registered afternoon 60°F contrast can trigger a formal review. Other slices are descriptive. The first formal review uses the first 365 qualifying days. A drift flag requests investigation. No automatic promotion. Run `python3 scripts/verify_forward55.py` in an isolated environment with NumPy and SciPy for a separate BFGS replay, including both CPI panels and 655 temperature scenarios. The dashboard itself uses the standard library.

## Market and local AI boundaries

The [agreement](https://kalshi-public-docs.s3.amazonaws.com/Kalshi-Developer-Agreement.pdf), [fee schedule](https://kalshi.com/fee-schedule), [key scopes](https://docs.kalshi.com/getting_started/api_keys) and [order book documentation](https://docs.kalshi.com/api-reference/market/get-market-orderbook) govern the separate viewer. Verify the [temperature](https://kalshi-public-docs.s3.amazonaws.com/contract_terms/NHIGH.pdf), [CPI](https://kalshi-public-docs.s3.amazonaws.com/contract_terms/CPI.pdf) and [Fed](https://kalshi-public-docs.s3.amazonaws.com/contract_terms/FED.pdf) definitions and current listing before treating any events as equivalent. The new calculator uses only temporary, independently supplied illustrations. Check entered fees, depth, age, slippage and rule. No API capture, persistence, order routing or historical price reconstruction. A probability score cannot establish profitability.

Errors shows deterministic explanations even offline. An optional verified local `qwen3:8b` can prioritize one of four fixed questions when `ORACLE_LOCAL_QWEN=1`. Only the aggregate public historical comparison is sent to loopback. No free prompt, journal, account, credentials, tools, generated prose, numerical override or cloud model is allowed.
