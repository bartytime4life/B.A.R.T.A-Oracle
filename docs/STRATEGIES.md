# Strategies

A page that shows five simple automatic ways to invest, sized to the largest fall you could accept. It forecasts nothing, and it trades nothing without your approval.

## The picture

Every line starts at cash. Moving right along a line, more of your money follows that strategy, its worst fall gets deeper and its growth gets higher. The dashed line is your limit. The dot where a line meets it is the share of your money that would have kept the worst fall inside your limit.

| Strategy | Rule |
|---|---|
| Steady mix | The same share in stocks, set back every month |
| Trend follower | Stocks while they are above their average of ten month-ends, otherwise cash |
| Last year's winner | Stocks if they beat Treasury bills over twelve months, otherwise cash |
| Calm seeker | Fewer stocks when prices swing more than 10% a year |
| Half and half | The average of the trend follower and the calm seeker |

## Why Oracle suggests the steady mix

It uses no signal, so nothing about it has to be proven first. The other rules look better in hindsight. Only the trend rule was tested, and it [passed two of four checks](ALLOCATION.md). Against a mix with the same average share of stocks, it did worse from 1970 to 1999. The suggestion changes only if the evidence does.

## Where the numbers come from

They are the published results of the [allocation study](ALLOCATION.md): US stocks and Treasury bills, January 1928 to December 2015, after costs of 0.1% of each trade and before taxes. The study keeps 2016 onward out of its results, and so does this page.

- **Shares are estimates.** A share *s* of a strategy with worst fall *F* is taken to fall 1 − (1 − *F*)^*s*, and its growth lies in a straight line between cash and the strategy. For the mixes of 50%, 60% and 80% that the study did measure, the real fall was smaller and the real growth higher in every period. A test checks that. For the other rules nobody measured it.
- **Smaller than the plain mix.** The [managed account](MANAGED.md) plans for a 55% fall in US stocks. This page uses the worst on record, 84%, so the same limit gives a smaller share.
- **A future fall can be deeper.** Your limit guides the size. It cannot promise that a loss stops there.

## This month

In the Linux desktop app, **Show this month** asks Alpaca for fifteen months of prices of an S&P 500 fund (SPY) and a Treasury bill fund (BIL), and runs the study's own rules on them. Like the study, they use prices through the end of the month before last. The answer stays in memory. No AI sees it, and it is never used to judge one.

**Write this as a pretend order** writes one order for the US stock fund of the [real-price account](MANAGED.md#real-prices). It stays inside that account's limits, leaves the other funds alone, and waits for your approval in **Decisions**. Oracle does not follow a strategy by itself after that. Its weekly plan keeps its own mix, and may propose the opposite.

Tested with invented prices only. [Page test](../tests/ui_strategies.py) · [Rules](../tests/test_strategies.py) · [Sizes and orders](../tests/strategies.test.cjs)
