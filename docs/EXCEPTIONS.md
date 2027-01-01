# Old accounting exceptions · January 1, 2027

**59 of 78 quarterly gaps and 10 of 20 cash flow gaps now have an explanation.** 40 of 49 debt cases are still open. No study, receipt or published result changes.

The [accounting proof](ACCOUNTING.md) and [financial trajectories](TRAJECTORIES.md) left cases where a company's own figures did not add up. For example, the first half less the second quarter did not equal the first quarter. This review compares each case with what the company filed later, using the SEC's own data by company.

## Figures that did not add up

| What was found | Quarterly lines | Operating cash flow |
|---|---:|---:|
| **Restated.** A later filing gives the earlier part again, with the amount that closes the gap | 31 | 2 |
| **Recast.** Later filings give new figures for all three periods, and those add up. Why they changed was not checked | 9 | 0 |
| **Wrong period.** The filing's data marks the year-to-date amount as the quarter's | 1 | 3 |
| **Wrong scale.** The data says $1,202 where the filing says $1,202 million | 0 | 2 |
| **Rounding.** The gap is $2 or less, or within twice what the filing's rounding allows | 18 | 3 |
| **Open.** Nothing filed later settles it | 19 | 10 |
| Total | 78 | 20 |

Six filings were then read to test the method, and all six agreed:

- [Arabian American Development](https://www.sec.gov/Archives/edgar/data/7039/000000703913000021/form10q-a033113.htm) amended its quarter to add its share of a mining company's earnings. Net income went from $2,120,000 to $4,786,000.
- [Mueller Water](https://www.sec.gov/Archives/edgar/data/1350593/000135059313000013/mwa12312012-10xq.htm) moved U.S. Pipe to discontinued operations for all earlier periods.
- [SecureAlert](https://www.sec.gov/Archives/edgar/data/1045942/000109690614000203/securealert.htm) did the same after it sold Court Programs.
- [Albany International](https://www.sec.gov/Archives/edgar/data/819793/000089109213004194/e53455-10q.htm) shows the lower 2012 quarter next to discontinued operations. The page also gives net sales of $180,077,000, which closes a gap the data left open. The count above still calls it open.
- [Titan International](https://www.sec.gov/Archives/edgar/data/899751/000089975115000052/twi0630201510-q.htm) reports $7,842,000 for six months, not for the quarter.
- [Southwest Airlines](https://www.sec.gov/Archives/edgar/data/92380/000009238011000070/form10q.htm) reports $237 million and $1,202 million, as the earlier review suspected.

**What this means for the studies.** Most large gaps came from companies changing what they include after the first report. Subtracting an old first quarter from a newer half-year mixes two definitions. The studies were right to keep these amounts out.

## Debt due within a year

49 cases needed proof that a debt line covers what is due within a year. The check asks whether the same filing's repayment schedule gives the same amount.

- **5 agree:** Quiksilver 2012, CTI Industries 2012, U.S. Steel 2010, Recovery Energy 2012 and Black Elk Energy 2013. This supports the amount. It does not approve it for a study.
- **4 more were settled by hand,** from the SEC data, the saved tables and the report text:
  - Soy Energy 2012: a schedule under another label gives the same $5,606,432.
  - Lilis Energy 2013: $10,662,904 on the balance sheet, $10,663 thousand in the schedule.
  - Stratum Holdings 2012: two lines, $2,558,790 and $14,714, add up to the schedule's $2,573,504.
  - Global Power Equipment 2012: the report says it had no debt outstanding.
- **40 stay open.** The data holds no schedule or line that agrees. Some amounts include leases or are shown after a discount. Each needs its debt note read. [EDGAR-CORPUS](https://zenodo.org/records/5528490) has these reports, but without their tables, so it cannot show a repayment schedule.
- The [record](../evidence/exceptions.json) holds only the automatic check, so it still counts these four as open.

## Limits

- The SEC's data comes from the same filings. It shows that a company later gave another figure, not which figure is right.
- A later figure can also hide an error. Only the six filings above were read.
- Later figures were not known at the time, so no study may use them as if they were.

## Reproduce

```sh
python exceptions_review.py
python -W error -m unittest discover -s tests -p test_exceptions_review.py
```

To recreate the [record](../evidence/exceptions.json), save `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json` for each company as `<number without zeros>.json` in one folder and run `python exceptions_review.py --rebuild FOLDER`. The SEC updates these files, so a later copy has another fingerprint.
