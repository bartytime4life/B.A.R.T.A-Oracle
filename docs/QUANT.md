# Oracle quantitative laboratory 1.0

**Research status — experimental.** This single-instrument engine studies timing and costs. The included price history is fictional. The engine has no brokerage connection or authority to change the separate LAB accounting book.

## Run and reproduce

From the project directory, use Node's standard library. No installation of JavaScript packages is needed.

```sh
node --test tests/quant.test.cjs
node -e "const Q=require('./web/quant.js'); console.log(Q.evaluate(Q.demo(42),Q.defaults))"
```

A browser that loads `web/quant.js` gets the same API as `globalThis.Quant`. Save the code version, input bytes and their digest, source, permissions, as-of date, full options, strategy family, attempted variants, and whether anyone saw the final window. The functions are pure and do not write a journal themselves.

```js
const Q = require('./web/quant.js')
const bars = Q.demo(42)
const options = {strategy:'trend', fast:20, slow:90, bps:10,
                 initial:10000, exposure:0.9}
Q.validate(bars)
const development = Q.evaluate(bars, options, {reveal:false})
const diagnostics = Q.robustness(bars, options)
const replay = Q.run(bars.slice(0, development.cut), options)
console.log(development.folds, diagnostics, replay.metrics)
```

To inspect a **previously frozen** configuration once, call `Q.evaluate(bars, options)`. This scores and returns the final window. A normal `Q.run(bars, options)` uses **every row supplied**. A full chart, replay, strategy comparison, or prior examination of the final window spends its independence. The demonstration below is already disclosed. For genuine prospective evaluation, physically segregate new observations until after registration. Never reuse a disclosed window as confirmation.

## Data contract and execution

- `demo(seed)` uses a deterministic 32-bit generator, default seed 42. Six synthetic 150-session regimes produce 900 bars dated January 3, 2022 through June 13, 2025. These weekday labels include exchange holidays. The path has no corresponding security, benchmark index or actual tradable price.
- `validate(bars)` accepts 1 to 100,000 rows with exactly `date, open, high, low, close, volume`. The local CSV service has tighter file and row limits. Dates must be unique, ascending Gregorian YYYY-MM-DD values. Volume must be a nonnegative safe integer in shares. All prices must be positive, cent-precise, at most $10 million, and inside the reported low and high. There is no silent sorting, imputation or rounding of input quotes.
- This engine assumes the entire bar is observable after each close. A signal from that close first authorizes a hypothetical trade at the next supplied open. The order quantity is set from previous information. The initial buy budget is the configured share of cash, inclusive of costs, rounded down to cents. Whole shares only. A gap down cannot increase the committed quantity. A gap up can reduce it to preserve the cash reserve.
- The requested quantity per session is capped at 1% of the prior session's volume, rounded down. The simulator separately bounds the realized quantity by all reported prints on the fill date. This retrospective feasibility check never increases the submitted quantity. Positive fill records expose both `requested` and `qty`. Partial fills can carry over while the signal persists. A reversal cancels an unfinished sale and keeps the residual position. A gap that makes the request unaffordable cancels the excess.
- The session open is a price proxy. Daily volume cannot establish the quantity actually available at the opening price. There is no order book, auction simulation, spread history or queue model. The configured basis points combine estimated fees, half-spread and slippage on **each** fill, with the monetary charge rounded half-up to cents. The separate synthetic order book rounds charges upward. Neither models an actual provider's fee schedule.
- Prices and account amounts use integer cents, exact BigInt products for fee and budget arithmetic, and explicit precision checks. Ratios and statistical functions use floating point. The exposure fraction applies at entry. Price appreciation can increase the subsequent weight. This research setting never changes the hard position cap in the LAB book.
- Cash earns zero. Holdings are marked at each close. The final mark includes unrealized P&L and excludes the hypothetical cost of liquidation. All figures are pre-tax and exclude dividends. Never use raw or revised histories spanning splits, distributions, delistings or other actions as stand-alone evidence of strategy performance. A separate point-in-time action ledger, historical universe, trading calendar and total-return comparator remain prerequisites.

## Strategies and learning

| Key | Rule fixed before evaluation |
| --- | --- |
| `cash` | Hold the opening cash balance. |
| `hold` | Buy once at the first eligible open with the same entry budget, cost and execution rules. Retain the position. |
| `trend` | Invest while the fast simple moving average exceeds the slow average. |
| `momentum` | Invest while the latest close exceeds the oldest close in the slow window. |
| `reversion` | Enter if the fast average falls below 98% of the slow average. Exit when it reaches the slow average again. |
| `logistic` | Learn a binary next-open to following-open direction classifier. Invest only above probability 0.52 after 20 matured labels. |

The default options above use integer windows of 20 and 90 observations. Allowed windows satisfy 2 ≤ fast < slow ≤ 2,000. The initial hypothetical balance ranges from $0.01 to $1 billion. Exposure ranges from 0 to 1 with up to six decimals. Friction ranges from 0 to 1,000 bps with up to two decimals.

The logistic model starts with zero weights. Its features are a constant and three simple close-to-close returns over 1, fast−1 and slow−1 intervals, multiplied by 50, 10 and 5 respectively and clipped to ±3. At close t the newest label for training belongs to the forecast at t−2. That label is one if the open at t exceeded the open at t−1. Weights update by the delayed probability residual times the feature, with 0.002 shrinkage and step size 0.06 / √(1 + prior updates / 100). No future normalization or offline training is used. The score target excludes costs and therefore differs from realized cash performance.

`run().forecasts` retains scored cases with forecast date, outcome interval, probability and target. `metrics.brier` is the mean squared probability error. Directional accuracy uses the 0.5 threshold, separate from the entry threshold. `calibration` reports nonempty 10-point probability bins, count-weighted absolute calibration error, Brier skill relative to always predicting 50%, and first-half and second-half Brier scores. Small bins and shifting base rates limit interpretation. A change across halves alone cannot establish drift.

## Chronology, uncertainty and repeated testing

1. `evaluate` requires at least 160 bars and at least slow + 60 bars before the final window. It reserves all observations starting at zero-based index floor(0.80 × n).
2. The first development fold begins at max(slow, floor(0.35 × n)). Three nonoverlapping test folds divide the remaining development history. Each starts with the original cash balance and access only to matured preceding history. Warm history can trigger an entry at the first open. The passive comparator resets on the same date. Each window is scored separately. The expanding online model keeps learning when new labels mature, including within the final window. There is no automatic parameter selection.
3. The final window reports strategy total return minus the passive total return. Its exploratory 95% interval uses 1,000 paired moving-block resamples of net daily returns, seed 202611. Block length is round(√n) for the window. Both legs share starting indices. The last block is truncated. The endpoints are the 25th and 975th ordered simulated differences after compounding each leg. This conditional interval ignores re-estimation, strategy search and uncertain execution costs. It assumes reasonably stable short-range dependence. Regime shifts and short samples can invalidate it.
4. `robustness` uses only the third development fold. It compares trend, momentum, reversion, cash and logistic strategies separately with hold. A one-sided diagnostic tests positive mean daily log-return difference. Each candidate's paired log differences are centered under the zero-mean null. The test draws 999 circular block samples with shared seed 101 and block length round(√n). Add one to the exceedance count and divide by 1,000. Essentially constant differences receive p = 1. The calculation applies Holm's step-down correction to these five p-values. It cannot correct for other datasets, dates, parameters, ideas, repeated runs, or weak bootstrap assumptions.
5. Cost sensitivity replays this same fold at zero, the requested friction, and the larger of 25 bps or double the requested friction, capped at 1,000 bps. Duplicate levels are removed. Both legs receive the same assumptions.

Do not concatenate fresh-start folds as a continuous portfolio. The only supervised label uses adjacent opening prices, with delayed updates. Longer overlapping labels would require purging and a new embargo design before inclusion.

## Metric definitions

| Outputs | Calculation |
| --- | --- |
| `total`, `benchmark`, `excess` | Ending marked equity divided by initial cash minus one for each leg, followed by their arithmetic difference. |
| `cagr` | Geometric growth with 365.2425 days per year between first and last dated marks. Annualizing a short span is unstable. |
| `vol`, `downside` | Sample standard deviation and root mean square of negative simple returns including zeros for nonnegative observations, both scaled by √252. |
| `sharpe`, `sortino`, `calmar` | Arithmetic mean return × 252 divided by volatility or downside deviation, and CAGR divided by drawdown magnitude. Risk-free and minimum acceptable return are both zero. |
| `maxDD`, `recoverySessions`, `underwaterSessions` | Minimum equity divided by its running peak minus one. Count sessions from trough to recovery, and from the preceding peak to recovery or the final observation. An unresolved recovery is null. |
| `turnover`, `costs` | Sum of absolute traded notionals divided by average marked equity, and cumulative dollar charges. Both sides count. |
| `winRate`, `profitFactor`, `expectedValue` | Fraction profitable, sum of net gains divided by absolute net losses, and mean net dollar outcome for fully closed position cycles. |
| `var95`, `es95` | Negative of the largest and negative of the mean among the worst ceil(5% × n) daily returns. Historical losses appear positive. |
| `alpha`, `beta` | Intercept × 252 and slope of daily strategy returns regressed on the single-instrument hold comparator. No claim of market or factor alpha. |

Returns and drawdowns use decimal units. Undefined ratios return null. For annualized volatility and ratios, 252 observations per year is a modeling assumption. The uninvested first mark in a full run contributes no daily return.

## Reproduction checkpoint

With seed 42 and the default settings, the dashboard first reports the 720-row **synthetic development sample**. Trend returned 2.9525% after $54.81 of costs across six fills. Hold returned 1.0941% after $8.96 of costs. The respective maximum drawdowns were −22.7766% and −31.7533%.

On the full 900-row disclosed synthetic path, trend returned 26.5942% against 27.1622% for hold. In development fold three the trend strategy lost 1.1150% while hold lost 22.0938%. The apparent relative advantage had a raw diagnostic p-value of 0.014 and a family-adjusted value of 0.070. In the final fifth, trend lagged by 2.1236 percentage points with an illustrative paired interval from −25.55 to +15.59 points. The logistic model's full-path Brier score was 0.25253, worse than a constant 50% prediction at 0.25. These checks exist to catch code changes and illustrate how a large apparent advantage can disappear.

For any investable conclusion, require independently sourced point-in-time observations, liquid executable prices, corporate actions, market-wide and risk-matched benchmarks, realistic taxes and cash returns, independent replication, and prospective validation. This version cannot clear those gates.

## Method references

- [Hyndman and Athanasopoulos, *Forecasting: Principles and Practice*, §5.10](https://otexts.com/fpp3/tscv.html) describes chronological evaluation at rolling origins.
- [Künsch, *The Jackknife and the Bootstrap for General Stationary Observations*, 1989](https://doi.org/10.1214/aos/1176347265) provides background on block resampling of dependent observations.
- [R statistical documentation on adjustment for multiple comparisons](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/p.adjust.html) summarizes Holm's method and its family-wise interpretation.
- [Harvey, Liu and Zhu, *… and the Cross-Section of Expected Returns*, 2016](https://doi.org/10.1093/rfs/hhv059) explains the financial significance of accounting for extensive factor searches.

The choices of windows, seed, signals, model parameters and cost levels are experimental engineering defaults. The references do not endorse these choices.
