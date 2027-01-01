# Fed decisions, 1994 to 2015

**ABSTAIN.** A small model fitted to 22 years of Federal Reserve decisions did not beat a simple rule: expect whatever usually followed the last move.

The [rules](FED-HISTORY-PROTOCOL.md) were committed before anything was scored. The [event study](EVENT54.md) had only one rise among its 32 older decisions, too few to fit. This adds the decisions back to February 1994, when the Committee began announcing changes.

## What was added

- 176 regular decisions, with 31 rises and 23 cuts, plus 7 cuts or rises made between meetings.
- Each change matches both a Board statement and the Board's [table of changes](https://www.federalreserve.gov/monetarypolicy/openmarket_archive.htm). From May 1999 each stated rate matches the table too.
- 30 meetings before May 1999 ended without a statement. They are recorded as holds known only by silence.
- The June 28, 2007 statement sits at an address dated June 18. Its own text has the right date.

## Result

86 decisions, from May 2005 to December 2015, had at least 20 rises before them. Eleven were rises. Lower scores are better.

| Method | Brier | Log loss |
|---|---:|---:|
| Fixed 50% | .25000 | .69315 |
| Share of all earlier rises | .11781 | .40315 |
| Share in the last 16 | .09033 | .29954 |
| What followed the same last move | **.04026** | **.18733** |
| Fitted model | .04794 | .20470 |

Against the best simple method, the model was worse by .00769 Brier (approximate 95% interval −.00631 to +.02169) and .01737 log loss (−.02623 to +.06098). Those gaps could be chance. Against all earlier rises its Brier gain of .06986 had an interval that just reaches zero (−.14010 to +.00037). Its log loss gain of .19844 did not (−.34502 to −.05187). The rule asked for every interval to clear zero, so the model fails.

- Ten of the eleven rises came in one unbroken run to June 2006. Every method missed December 2015, when the best one gave a rise 7%.
- High inflation in mid-2008 pushed the model to 56% and 57% for two meetings that held, weeks before the deep cuts that followed.
- The decisions were well known before this was written, and the [price archive](INFLATION-RATES.md#the-five-missing-releases--january-1-2027) leaves out five releases. Adding them afterwards moved the model's Brier score only to .04760. This is a replay and not proof of skill.

Nothing here changes the event study, CPI53, the January 2027 example or any reserved period.

## Reproduce

```sh
python fed_history.py
python -W error -m unittest discover -s tests -p test_fed_history.py
```

The first command needs no network. To recreate the [input](../evidence/fed-history.json), save these Board pages in one folder and run `python fed_history.py --rebuild FOLDER`. It stops if a date, rate or change disagrees.

- `openmarket` and `openmarket_archive` from `/monetarypolicy/openmarket.htm` and `/monetarypolicy/openmarket_archive.htm`
- `calYYYY` from `/monetarypolicy/fomchistoricalYYYY.htm`, 1994 to 2011
- `fedYYYYMMDD` for each page a calendar links as "Statement". Name the June 2007 one `fed20070628`.

A changed page gives a different fingerprint and needs a review. [Board reuse guidance](https://www.federalreserve.gov/disclaimer.htm).
