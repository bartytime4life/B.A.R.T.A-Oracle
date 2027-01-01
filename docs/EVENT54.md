# Event intelligence · Phase 54

**ABSTAIN on every family.** Open **Forecasts → Event intelligence** in the local app or offline reader. The snapshot is dated 28 December 2026. The clock shows how long remains to the stated release or research cutoff and flags old snapshots. It cannot refresh a schedule. Check the linked primary source, station, comparison operator, release vintage, corrections and expiration. The questions here are research examples. Never assume a listed contract has identical terms.

## What the comparison found

The [frozen design](EVENT54-DESIGN.md) and [calendar](../evidence/event54-calendar.json) precede model fitting. No fitting on the new context or reserved observations. Existing [CPI53](CPI53.md) scores and the separate practice lock are unchanged. Only earlier examples with available labels train each fit. CPI uses the prior monthly headline and core changes, weather the issued next-day temperature. Models run locally with the Python standard library. Select a method, period and score to inspect loss differences, intervals, calibration and rows, including misses.

| Method | CPI Brier | CPI log loss | NYC Brier | NYC log loss |
|---|---:|---:|---:|---:|
| Fixed 50% | .25000 | .69315 | .25000 | .69315 |
| Expanding history | .23048 | .65374 | .24266 | .67840 |
| Recent window | .24651 | .68933 | .10217 | .32972 |
| Same month | .24602 | .68606 | .08868 | .28190 |
| Ridge logistic | .21708 | .62387 | .02834 | .09465 |
| Equal blend | .22663 | .64410 | .04592 | .16136 |

- CPI exceeded +0.2% in 33 of 95 first prints. The logistic difference against expanding history was −.01340 Brier (approximate paired 95% interval −.02490 to −.00189) and −.02987 log loss (−.05462 to −.00511). The Brier improvement was smaller in 2008–11 (.24005 versus .24791) than in 2012–15 (.19362 versus .21267). The CPI blend fails the predeclared screen. Reject it.
- The Central Park maximum exceeded 60°F in 215 of 361 scored days. Against same-month history, the logistic difference was −.06034 Brier (−.09255 to −.02813) and −.18725 log loss (−.27066 to −.10384). The weather blend also clears the historical screen. The underlying forecast carried valuable information. A **post hoc** check found only three fewer classification errors than thresholding that forecast directly. Logistic fixed 10 calls and broke seven, leaving 16 misses versus 19. This check was added after scoring and changes no selection rule. Average forecast minus observation was −1.99°F, mean absolute error 2.81°F. The climate maximum can occur overnight.
- The Fed panel had only one hike among 32 earlier decisions. It fails the minimum size and class counts. Withhold fitting, losses and calibration. A [later test](FED-HISTORY.md) reaches back to 1994 and has enough rises, and its model did not beat a simple rule. The 2026 four- and eight-meeting comparisons are small, overlapping descriptive windows.
- Loss intervals use paired differences with 12 Bartlett lags. They are approximate and do not adjust for multiple comparisons. Calendar breaks, selection of the strongest baseline, publication delays, overlapping observations, single-year weather coverage and previously visible history limit inference. A screen pass only warrants a new independent test. The historical predictions are replays. No live prices, fills, earnings or prospective scores were reconstructed.

## Public evidence and gaps

**US Bureau of Labor Statistics.** The [historical archive](INFLATION-RATES.md) has 258 of 263 releases. The five older gaps stay out of it, and their [first prints were found later](INFLATION-RATES.md#the-five-missing-releases--january-1-2027). The [additional context](../evidence/event54-bls.json) adds ten monthly first changes from December 2024 through September 2025 before the existing twelve usable prints. October 2025 lacks a release and November lacks a monthly change. Verify against the [archive](https://www.bls.gov/bls/news-release/cpi.htm) by UTC date, USDL number, headline and Table A all-items seasonally adjusted change. The file stores tenths of a percentage point. A null is unknown. Check the [release calendar](https://www.bls.gov/schedule/news_release/cpi.htm) and [reuse guidance](https://www.bls.gov/opub/copyright-information.htm). Later seasonal revisions cannot replace an original.

**Federal Reserve Board.** [Meeting calendars](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm), statements, minutes and implementation notes supply 2012–15 and separate 2026 regular decisions. Clocks are scheduled times. Read the majority decision even when dissents favor another range. The [March 2013 change](https://www.federalreserve.gov/newsevents/pressreleases/monetary20130313a.htm) explains the different release hours. The target range is in basis points. Holds have no new historical effective date. The [December 2015 note](https://www.federalreserve.gov/newsevents/pressreleases/20151216a1.htm) and 2026 notes supply effective dates. Separate this target from the observed effective federal funds rate. The older panel shows earlier first-print inflation for 32 meetings and three-month payroll changes for 27. Exclude daily Treasury curves until timestamped vintages are available. No interpolation over the intervening years. [Board reuse guidance](https://www.federalreserve.gov/disclaimer.htm).

**National Weather Service, New York.** [Iowa Environmental Mesonet text archive](https://mesonet.agron.iastate.edu/cgi-bin/afos/retrieve.py?help) supplies NWS PFMOKX (NYZ072 Central Park at 40.78 N, 73.97 W) and CLINYC. Use the last eligible afternoon matrix and the first complete next-day report for the named climate date. Verify the printed Eastern time against the UTC header within ten minutes and take the later time. Preserve later accepted issues and correction flags. An R denotes a record high. Treat the named CLINYC day as authoritative without trying to redefine it in UTC. The archive can be incomplete. Of 729 days, 363 warm-up and 361 evaluation pairs qualified. No qualifying forecast on 2014-08-26 or 2015-06-11. No verified observation on 2014-09-23, 2015-06-30 or 2015-12-14. Three days across both periods have differing later maxima. Publication is a proxy for availability. Receipt times are unknown.

The [outlook](../evidence/event54-outlook.json) uses the December 27 complete report and a December 28 morning matrix for December 29. That issue falls outside the forecast window. Show only the seasonal reference. Use the [NWS climate portal](https://www.weather.gov/wrh/Climate?wfo=okx) to check subsequent reports. The [NWS API](https://www.weather.gov/documentation/services-web-api) is useful for current forecasts. A current forecast cannot fill an old forecast vintage. [NWS reuse guidance](https://www.weather.gov/disclaimer). These are independent calculations using selected federal facts. No endorsement, third-party text, maps or raw archive redistribution.

## Reproduce offline

Run from the checkout with Python 3.12 or newer. The standard release needs no network, credentials, paid data or model server.

```sh
python3 -B event_lab.py
python3 -W error -m unittest discover -s tests -p 'test_event_lab.py'
python3 build_preview.py preview.html
```

The first command writes public results to standard output. Public input and protocol digests are checked before calculation. For optional upstream verification, use an external directory on approved storage, an installed IANA time zone database and English month names. Preserve original response bytes and compare the SHA-256 manifests. A changed upstream page requires review. Do not replace pins automatically.

- NWS files use names `<PIL>YYYY-MM-01`, December 2013 through December 2015 inclusive. Use the archive link above with `?pil=PFMOKX&fmt=text&limit=2000&sdate=2014-01-01&edate=2014-02-01`, varying product and month. Outlook archive dates are December 25 through December 29, 2026 with the end date exclusive.
- For each Board historical calendar use `calYYYY` from `/monetarypolicy/fomchistoricalYYYY.htm`. Use `cal2026` from the regular calendar. For each listed meeting save `fedYYYYMMDDa` from `/newsevents/pressreleases/monetaryYYYYMMDDa.htm` and `minutesYYYYMMDD` from `/monetarypolicy/fomcminutesYYYYMMDD.htm` (older panel). The 2026 notes append `1` before the extension and in the filename. Save the linked 2015 note as `fedimpl`.

```sh
LC_ALL=C python3 -B event_sources.py weather "$PUBLIC_ARCHIVE" | cmp - evidence/event54-weather.json
LC_ALL=C python3 -B event_sources.py fed "$PUBLIC_ARCHIVE" | cmp - evidence/event54-fed.json
```

## From a question to a paper record

Use the [prospective journal](PREDICTION-LAB.md) and a fresh version label. Nothing is recorded automatically. Enter only authorized observations. The separate public market viewer requires a manual load and does not populate model features or copy quotes into a journal. Missing benchmarks stay missing. Check the [agreement](https://kalshi-public-docs.s3.amazonaws.com/Kalshi-Developer-Agreement.pdf) and [fees](https://kalshi.com/fee-schedule) before using a quote. The temporary cost illustration reports midpoint, spread, break-even and payouts under additional cost assumptions. It never routes orders.

Explanations work offline. Optionally enable `ORACLE_LOCAL_QWEN=1` only with a verified local, offline Ollama service and existing `qwen3:8b`. The review button checks loopback model metadata, then sends a fixed question menu and public summary only. One allowed key can highlight an explanation. No journal, account, personal inputs, model prose, score changes, service startup, download, tool calls or automatic promotion. If unavailable, retain the deterministic explanations.

**Next test.** Freeze new receipt-time collection for the Central Park afternoon matrix and next-day climate reports. Compare a fixed logistic model with the raw temperature threshold and a simple calibrated forecast-error baseline across fresh seasons. Keep existing reserved observations sealed. Continue ABSTAIN.
