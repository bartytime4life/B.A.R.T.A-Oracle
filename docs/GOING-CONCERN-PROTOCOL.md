# Going-concern warning protocol · January 1, 2027

Frozen before the review below began and before any outcome was joined. ABSTAIN whatever the result. Nothing accepted in 2016 or later is used.

**Question.** A company's latest annual report says there is substantial doubt that it can continue. Does that improve a forecast of whether its next quarter brings in cash from operations, once its cash and assets are known?

## Companies and reports

- Take the dated quarterly signals from 2011 to 2014 in [Population lab](POPULATION.md). Their outcomes were published before this, as totals and by company. No outcome was opened while writing this.
- Take report text from [EDGAR-CORPUS](https://zenodo.org/records/5528490) (CC BY 4.0). Its year behaves like the fiscal year, so a same-year report can come after the signal. Use only the folder for the year before the signal.
- The collection gives no filing date. Take it from the SEC's filing list: exactly one original annual report for a period ending in that earlier year, accepted before the signal. The text must print that year-end date. Leave out every other signal.

## Wording check

A report warns if one sentence contains both "going concern" and "substantial doubt", and the 90 characters before "substantial doubt" have no word that makes it a rule, a possibility or something past. The exact words are in `going_concern.py`. They were chosen on 400 other companies from 2012.

**Review.** Draw 60 reports with a warning and 40 without, in hash order, without outcomes. Read the sentences in each. A warning is right only if the report says the doubt exists now, for this company. **Stop if fewer than 54 of 60 are right.** An AI does this reading, not a person.

## Test

- Train on the signals Population lab marks as training with a known outcome. Test on its 2014 signals with a known outcome. Need at least 30 warned companies in training and 20 in the test, or stop.
- Compare two ridge logistic models that already exist here. One uses cash divided by assets. The other adds the warning as 0 or 1. Nothing is tuned.
- Score with Brier and log loss. The warning passes only if it improves Brier by at least 0.01 and the 95% intervals of the paired differences lie below zero on both scores.
- Then give every 2014 signal without an outcome the answer that hurts the warning most. Report whether the Brier gain survives.

Publish the result either way.
