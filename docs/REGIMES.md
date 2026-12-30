# Continuous history and regime experiments

## Scope and rights

Source: ECB statistics. [Euro foreign exchange reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html), [ESCB reuse policy](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html), [ECB disclaimer](https://www.ecb.europa.eu/services/disclaimer/html/index.en.html). Free reuse with attribution and unmodified statistics and metadata. Preserve these notices. Third-party series require separate review. These are informational observations. ECB discourages transaction use. All calculations, regimes and scenarios are Oracle research.

The bundled extract preserves published date and quote strings in chronological order. USD, GBP and JPY are currency units per one EUR. No inversion, interpolation, artificial candles, weekend filling or assumed trading volume. The panel includes 7,165 dates from January 4, 1999 through December 24, 2026. All 21,495 values matched the parallel XML release by date and decimal value. Both publications share a source. The updated series can include historical revisions. Capture times do not establish point-in-time availability.

- [CSV ZIP](https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip) captured 2026-12-26 21:37 UTC. SHA-256 `94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd`
- [XML](https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml) compared December 26. SHA-256 `8529191ac0fad7363d50ba70e041288c887bf4a292134500bc16f8efa3e254fc`
- Compact JSON rows SHA-256 `9435fa72bdf2b4a3ecf26bcc32fffee01522d87b3f972ee631eccd8dc0fb123a`

## Reproduction and refresh

Run from the repository root with Python 3.12+ and Node 24. The first three operations work offline. The last downloads two public files to a **new** directory on designated storage. Set `ORACLE_ARCHIVE` to the chosen private directory and adjust the vintage as needed.

```sh
python3 fx_history.py
node web/regimes.js > runs.json
python3 validate_regimes.py
python3 fx_history.py --refresh "${ORACLE_ARCHIVE:?set a private archive directory}/ECB/2026-12-26"
```

Refresh checks field names, positive rates, publication dates, duplicates, malformed rows, coverage and both formats. The calendar uses weekdays except New Year and Christmas, plus Good Friday, Easter Monday, May 1 and December 26 starting in 2000. December 31 in 1999 and 2001 are explicit exceptions. Calendar changes require review. The check covers the first through last supplied observation, so inspect the end date for staleness. Revisions or vintage mismatches block staging. No scheduled downloads or silent installs. Review the staged ecb.js against web/ecb.js, back up the prior version, and promote only the reviewed file. Rerun checks and rebuild the preview. Restore the previous file for rollback. Keep source archives outside Git. Retain reports with the snapshot and code revision.

## Protocol

One EUR position or zero-interest quote cash, fractional conversion, no borrowing. At observation t compute the rule and regime. Use t+1 as the hypothetical conversion reference and score t+1 to t+2. Trend holds when price exceeds the 200-observation trailing arithmetic mean including t. Momentum holds on a positive 63-session move, reversal on a negative 20-session move. Equality means cash. Compare with holding EUR and staying in quote currency. Charge 0, 5 or 20 bp to wealth on each conversion including first entry and final liquidation. One-way costs are assumptions. Mark drawdown at each interval end relative to the running peak including starting capital. Annual growth uses elapsed calendar days divided by 365.2425.

Stress takes precedence when sample volatility of 20 daily log changes annualized by √252 reaches 12%. Otherwise classify the 63-session rate change above 3% as rising, below −3% as falling, and the remainder as range. Regime attribution groups daily growth factors without resetting positions at regime boundaries. The screen reports their geometric mean minus one in basis points. The full 6,964 scored intervals start at the October 11, 1999 reference after warmup. Three additional windows partition by interval end year through 2007, 2008–2019, and 2020 onward. Windows reset holdings and carry only historical signal inputs. All have been viewed.

The grid covers three quotes × four windows × three costs × five rules. Python independently rebuilds positions using integer comparisons and decimal cash balances. It checks all 180 runs to 1e-10 absolute tolerance on cumulative return, CAGR, worst drawdown, conversion count and exposure. This is a calculation check. Regime labels and uncertainty are separate diagnostics. The 95% normal intervals use annualized paired log differences and Bartlett long-run variance with 21 lags. They assume sufficient stability, do not adjust for multiple testing and do not measure uncertainty in historical prices.

## Findings at five basis points

Full-window annualized changes in quote currency, net of modeled conversions only.

| Quote | Hold EUR | Trend 200 | Momentum 63 | Reversal 20 | Cash |
|---|---:|---:|---:|---:|---:|
| USD | 0.02% | 0.84% | 0.48% | −1.87% | 0% |
| GBP | 0.97% | −0.38% | −0.44% | 0.34% | 0% |
| JPY | 1.56% | 1.19% | 1.98% | 0.16% | 0% |

For USD, trend recorded 182 conversions. Its annualized change was 1.18% at zero cost and −0.17% at 20 bp. At 5 bp the worst drawdown was −22.85%, compared with −40.18% for passive EUR. Trend trailed holding by 0.85 percentage points annually in the early window. It led by 1.81 and 1.00 points in the middle and recent windows. The full-window annualized log excess interval ran from −1.73% to +3.34%.

| USD regime | Intervals | Trend bp per interval | Hold bp per interval |
|---|---:|---:|---:|
| Stress | 959 | −0.376 | 0.025 |
| Rising | 1,504 | 0.978 | 0.623 |
| Falling | 1,223 | −0.443 | −1.815 |
| Range | 3,278 | 0.522 | 0.400 |

**Abstain from promotion.** All nine active full-sample comparisons at 5 bp have intervals spanning zero. Shared EUR exposure, repeated observations, cost sensitivity, unmodeled interest differentials, taxes, unavailable executable prices and absence of an untouched future sample limit interpretation. These results say nothing about stock selection. Continuous stock-level total-return data, including delistings and redistribution rights, remains a separate requirement.
