# Fed decision history protocol · January 1, 2027

Frozen before any forecast here was fitted or scored. The decisions themselves are well known, so this is a replay of visible history and never an untouched test. ABSTAIN whatever the result. Nothing from January 2016 onward is used. The [CPI53 rule](CPI53-PROTOCOL.md), the [event design](EVENT54-DESIGN.md) and every existing holdout stay as they are.

**Question.** On the day before each regular Federal Open Market Committee decision, how likely was a rise in the federal funds target?

## Decisions

- Take every regular decision from February 1994, when the Committee began announcing changes, through December 2015. Use the Board's yearly calendars, statements and [table of changes](https://www.federalreserve.gov/monetarypolicy/openmarket_archive.htm). A decision is dated by the last day of its meeting.
- Every change needs both a statement and a matching row in the table of changes. Stop on any mismatch.
- Before May 1999 the Committee usually published nothing after a meeting without a change. Record these meetings as holds with no statement. They were known only by silence.
- Changes made between meetings are kept and can inform the next forecast. They are never forecast themselves.
- Record the top of the range from December 2008 onward.

## Forecasts

Use only earlier decisions and the consumer price releases published before the decision day. Payrolls start in 2008 and bond yields have no publication clock, so neither is used. Where the archive lacks a price release, use the last one it holds.

Follow the existing minimum: no forecast until at least 60 earlier regular decisions include at least 20 rises and 20 without one. The first February 1994 decision only starts the history. If fewer than 30 decisions can be forecast, publish no scores.

1. Simple methods: a fixed 50%, the share of rises in all earlier decisions, the share in the last 16, and the share among earlier decisions that followed the same kind of last move (up, none or down). Shares add one rise and one decision without a rise.
2. The fitted method is the existing ridge logistic model with two inputs: the last move as 1, 0 or −1, and the newest first-print yearly inflation rate minus 2 percentage points. Nothing is tuned.

## Judgment

Score each method with Brier and log loss. Compare the model with the share of all earlier rises and with the best simple method by paired differences and approximate 95% intervals with 12 Bartlett lags. The model passes only if it improves Brier by at least 0.01 and every interval lies below zero on both scores. A pass would justify a new test on future meetings and nothing else. Publish the result either way.
