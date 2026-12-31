# New York daily high strategy · NYH1

**Accepted by the owner on December 29, 2026.** Orders count toward the paper test only after the owner locks these rules on the scoreboard. Paper orders only. The running [weather study](FORWARD55-PROTOCOL.md) stays unchanged and stays ABSTAIN.

The question: can Oracle's locked forecast of the Central Park high beat Kalshi's prices after fees? A likely answer is no. Traders see newer forecasts than this one. The test exists to find out.

## The rule

| Step | Fixed choice |
|---|---|
| Contracts | Kalshi's `KXHIGHNY` event for tomorrow, New York time |
| Forecast | The study's afternoon forecast for that day (`CP55-…-afternoon`). Never the morning one. |
| When | After that forecast locks and before 8:00 PM New York time the same evening. One look per day. |
| Chance | The forecast high plus the study's past errors, counted three ways: both years, 2014 only and 2015 only. Use the lowest chance for the side being bought. |
| Price | The current asking price, between 5¢ and 95¢ |
| Edge | Chance minus price minus the fee, per contract. At least 5¢. |
| Choice | The one contract and side with the largest edge. A tie goes to the lower price, then the ticker. |
| Size | 50 contracts, at a limit equal to the price seen |
| Exit | Hold to Kalshi's final result |

`nyc_high.py` applies the rule. On **Kalshi paper orders**, choose **Apply the rule** once each evening, or turn on evening orders there and Oracle applies it once each evening by itself. Either way, Oracle writes one order with its forecast linked, or records why it skipped the day. A person approves or rejects each order as usual.

**Why three ways.** Past forecasts ran 0.8°F too cool in 2014 and 2.0°F in 2015. An edge that exists only under one year's errors may be an artifact. Taking the worst case trades less often but does not need newer data.

**Why 50 contracts.** An order can lose at most about $48. The 15% drop limit is $1,500, so ordinary bad luck should not end the test.

## Skip the day when

- the afternoon forecast is missing, late or rejected
- a contract's range cannot be read, or the ranges leave a gap or overlap
- the event is closed, or its settlement rules changed since this protocol was checked
- no contract has enough edge
- the paper account's limits refuse the order, or paper trading is stopped

Never use another forecast, a guess, a second contract or a second try. An order that is not filled stays unfilled. Partial fills count. Oracle records each skipped day it was asked about, with the reason. A day when the rule was not applied leaves no record, so its absence shows a gap.

**Evening orders** are off until the owner turns them on, and only after the rules are locked. They need the Linux desktop app to be running. Oracle makes one attempt, after the afternoon forecast locks or, if it never does, after 6 PM New York time. If Kalshi does not answer, Oracle does not try again by itself, and **Decisions** shows **Prepare tonight's order** until 8 PM. The switch changes who presses the button and nothing else: the same rule, prices, limits, skips and approval. An order that is not approved is not a trade, so expect one decision most evenings. Each evening without an approved order makes the test longer.

## Results

- Kalshi's official result decides the order, even when the study later marks that day as disputed or void.
- Compare Kalshi's result with the first complete Central Park climate report. If they fall in different ranges, stop and review before the next order.
- The [paper test](KALSHI-PAPER.md#the-paper-test) judges it: 200 settled events, a 95% range above zero after fees and no drop over 15% of the starting account.
- With an order most days, 200 events take about seven months. With fewer trades it takes longer. Do not lower the 5¢ edge to speed it up.
- Do not judge the result before 200 events. Record a fail as openly as a pass.

Changing any choice on this page makes a new version and restarts the count. Results of the weather study may not be used to change it.

## Before the first counted order

1. The owner accepts this page. Done on December 29, 2026.
2. Read the open contracts' rules again and compare them with [the check from December 29, 2026](KALSHI-WEATHER.md).
3. On **Kalshi paper orders**, choose **Lock a strategy's rules**. Enter `NYC high NYH1` as the strategy and paste the text below.

```text
NYH1. Follow docs/NYC-HIGH-PROTOCOL.md and nyc_high.py exactly. KXHIGHNY for tomorrow, New York time. Use the weather study's afternoon forecast, after it locks and before 8 PM New York time. Chance is the lowest of three error histories: both years, 2014, 2015. Buy the one contract and side with the largest edge after fees, if it is at least 5 cents, priced from 5 to 95 cents. 50 contracts, limit at the price seen, one try, hold to the result. Skip the day if the forecast is missing or the ranges are unclear. Any change is a new version.
```
