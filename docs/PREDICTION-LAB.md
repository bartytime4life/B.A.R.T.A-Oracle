# Testing a probability before the outcome

[Worked scoring example](guide/Forecasts.md) · [Link an earlier forecast to a paper ticket](KALSHI-PAPER.md#link-the-forecast-behind-an-order). Linking a forecast copies its evidence. It does not resolve the case.

The [CPI lab](CPI53.md) adds a fixed practice rule with a separate publication time. The journal also reports mean natural log loss, limiting probabilities to 0.000001–0.999999 for that metric only. Matched forecast and midpoint log losses use the same resolved pairs. Lower scores are better.

Use this workspace privately for your own research. Only the local Python app can access the ledger. **System health** verifies the ledger, shows whether the optional reader was enabled at launch, and links to recovery and backup controls. It makes no provider requests. A verified ledger says nothing about the validity of forecasts or the permissions of an API key.

The [Forecast center](FORWARD55.md) adds a separate time-locked station cohort under the same home. Its backup and integrity checks are independent. No automatically collected event enters a manual holdout.

## Keep a versioned record

Record a short model version for each new forecast. Use a new version for any rule, data or parameter change. Legacy entries replay unchanged with display labels `legacy-manual` or `CPI53-12m`. The latter stays governed by its separate fixed protocol. Server receipt times order events. A local hash chain detects inconsistent edits but cannot establish external time or prevent a machine owner from rewriting the database.

Before cutoff, an incorrect rule, input, duplicate or wrong version can permanently close a manual entry as **Rejected**. The original and its reason remain visible. Never discard a case for performing poorly. After cutoff record its actual outcome or a documented void. Cumulative Brier and mean signed forecast error use only Yes and No results in settlement order. The tables also show log loss, matched paper net and each version’s scores. Review the preserved evidence for misses. A numerical error alone does not establish a cause.

Back up the ledger before upgrading. New readers accept older records without migration. Older versions may reject new version fields or rejection events. Restore a pre-upgrade backup to a separate, empty location if an older build must be used. Retain the newer ledger.

## Record a prospective forecast

1. In **Forecast journal**, choose an unambiguous case label and binary rule. Define the measurement, public source, threshold, time and treatment of revisions. Record your Yes probability before looking at the current price.
2. Select **Practice** for development. Use **Holdout** only for new cases evaluated under a rule fixed in advance. Choose a UTC cutoff before the first possible disclosure of the outcome. Locking requires at least a minute of lead time. The local server timestamps the record.
3. Open the case before cutoff to record an optional manual comparison. Enter a contemporaneous Yes bid and ask in cents, an estimated fee and assumed slippage per contract. The benchmark is locked separately and may differ in time from your estimate. Do not enter account information or paste provider responses.
4. After cutoff, refresh the journal. Once the outcome is known, record Yes, No or Void and a public evidence reference. Use Void for an indeterminate result. Neither pending nor void cases enter the scores. Historical entries cannot be edited. Use a new label for a subsequent hypothesis.
5. Compare cohorts separately. A label alone cannot guarantee independence. The software rejects retroactive entries, duplicate labels, repeated benchmarks, early resolution and clock reversal relative to earlier forecast events. It cannot tell if the result was already public, the local clock was manipulated or the same question was registered twice under different labels.

Squared probability error is averaged over resolved cases, with Yes scored as 1 and No as 0. Smaller Brier scores are better. The matched comparison includes only resolved pairs with a pre-cutoff benchmark. The market proxy is the midpoint of the two entered prices. The calibration chart groups probabilities in 20-point bins, including 100% in the last one. Wilson 95% intervals refer to the observed Yes fraction under independent trials. Correlated contracts and selective reporting can make these summaries misleading. Paper net illustrates one Yes contract per matched case, subtracting the ask, fee and slippage from the hypothetical settlement payout. It does not measure the return of a forecast-based strategy.

These manual records are ordinary local prediction events. They appear in journal exports and verified backups. Store them privately. [Recovery instructions](STORAGE.md) cover the digest, offline verification and restore into a new directory.

## Explore a contract without placing an order

For a member's own use under the [Kalshi Developer Agreement](https://kalshi-public-docs.s3.amazonaws.com/Kalshi-Developer-Agreement.pdf), open **Kalshi markets**, load public markets, choose an event and load the selected contract's bids. Compare two contracts from that event. Scheduled close and the provider's estimated resolution time have different meanings. A missing estimate stays unknown. Receipt age is measured on this computer. Upstream quotes may have been cached.

Supply a Yes probability, uncertainty in percentage points, side and whole-contract count. Check the current [fee schedule](https://kalshi.com/fee-schedule) and any event-specific changes before enabling the multiplier. The implementation models only the general direct-member taker formula in the [July 7, 2026 fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) and [fee rounding guide](https://docs.kalshi.com/getting_started/fee_rounding). Do not enable it for a different formula, membership type or unknown multiplier.

Each hypothetical purchase consumes up to five visible opposite bid levels at the complementary price. Each level is modeled as one fill. The price impact relative to the best level is already included. The fee at each level is 0.07 times the multiplier, size, price in dollars and complementary price. Trade fees round up to microdollars. Direct-member debits round up to the next $0.0001 increment with accumulated rounding rebates, capped at each fill's fee. Actual fill splits can differ.

For a hypothetical direct-member purchase of one contract at 50 cents with a multiplier of one, the model fee is $0.0175, loss at zero payout is $0.5175 and break-even probability is 51.75%. The sensitivity chart shows expected net at the central and boundary probabilities, clipping probabilities to zero and one. No probability is estimated from private funds. No fills are guaranteed.

The calculator abstains when either receipt reaches two minutes old, the scheduled close has passed, primary rules are missing, book or quotes are incomplete, the depth is inadequate, or inputs are unconfirmed. The two-minute bound is a local display rule. A fresh receipt cannot certify an executable price. Refresh requests are manual. Exchange responses remain in the view and never populate the journal, the LAB paper desk or model inputs. A [Kalshi paper order](KALSHI-PAPER.md) saves the prices it used in its own ledger.

## Reproduce the checks

Use the commands in the [README](../README.md#rebuild-and-test). The browser suite uses an isolated ledger, synthetic data and a temporary browser profile. It covers rejected credentials, cooldown without automatic retry, stale responses, visibility, private shutdown, thin books, side selection, calibration and a locked case through resolution. CI runs the browser checks on Linux without real credentials or uploaded account artifacts.
