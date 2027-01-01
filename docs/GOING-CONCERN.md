# Going-concern warnings in annual reports

**ABSTAIN.** Companies whose annual report doubted their survival rarely brought in cash the next year. But adding that warning to cash and assets improved forecasts by too little to pass.

The [rules](GOING-CONCERN-PROTOCOL.md) and the wording check were committed before any report was reviewed and before any outcome was joined.

## Reports

- [Population lab](POPULATION.md) has 1,446 signals from 2011 to 2014. 1,341 were linked to an annual report filed earlier, one per company.
- 105 were left out: 53 had no report in [EDGAR-CORPUS](https://zenodo.org/records/5528490), 40 had no single report filed before the signal, and 12 texts did not show the right year end.
- 616 of the 1,341 reports carry a warning.

## Is the wording check right?

100 reports were drawn without outcomes. **An AI read the matching sentences in each, not a person, and not the whole report.**

- All 60 flagged reports say the doubt exists now, for that company. The rule needed 54.
- Two of the 40 unflagged reports say there is "doubt" now without the word "substantial", so the check misses them.

## Result

191 linked signals lack cash or assets, so neither model can score them. The rules did not foresee this. They were left out before any score was seen.

| Signals | Companies | Brought in cash | With a warning | Of those, brought in cash |
|---|---:|---:|---:|---:|
| Training | 402 | 80 | 139 | 4 |
| 2014 test | 275 | 52 | 115 | 10 |

Lower scores are better.

| Model | Brier | Log loss |
|---|---:|---:|
| Cash and assets | .14925 | .46714 |
| With the warning | .14290 | .45141 |

The warning improved Brier by .00635 (approximate 95% interval −.01704 to +.00435) and log loss by .01573 (−.05796 to +.02650). The rule asked for .01 and for both intervals to clear zero. **It fails on both.**

Another 149 test companies have no known outcome. If each had the answer that hurts the warning most, it would make Brier worse by .04707.

This is a replay of old, known outcomes. "Brought in cash" means positive operating cash flow in the next first quarter. It says nothing about bankruptcy, share prices or profit. Nothing accepted in 2016 or later was used.

## Reproduce

```sh
python going_concern.py
python -W error -m unittest discover -s tests -p test_going_concern.py
```

These need no network. To recreate the links in the [input](../evidence/going-concern.json), run `python going_concern.py --rebuild REPORTS LISTS`. `REPORTS` holds EDGAR-CORPUS files named `<cik>_<year>.json`. `LISTS` holds one `<cik>.json` per company with its 10-K filings from the SEC, each as form, filing date, period end, acceptance time, accession number and document. The input keeps the SHA-256 of every report read, not its text.
