# Review of three studies · January 1, 2027

**No decision changes. All three studies stay at ABSTAIN.** No new leak of future data was found. Six claims were stronger than their evidence. This review read [Accounting proof](ACCOUNTING.md), [Financial trajectories](TRAJECTORIES.md) and [Population lab](POPULATION.md), their rules and their code, and recalculated numbers from the saved receipts. An AI did it, not an outside person. It had no copy of the large databases, so it did not rebuild the studies from the SEC files.

Every number below comes from one command, and [tests](../tests/test_study_review.py) keep them true.

```sh
python study_review.py
```

## Claims that were too strong

| # | Study and place | Problem | What the evidence supports |
|---|---|---|---|
| 1 | [Trajectories, Results](TRAJECTORIES.md#results) and `contrast` in [`trajectory.py`](../trajectory.py) | The range for "velocity was worse than levels" leaves out zero, +0.00062 to +0.00690. It treats 30 industries as equals, but four hold over half of the companies, so they count as about 12. | −0.00069 to +0.00727. Zero is inside, so neither model was shown to be worse. |
| 2 | [Population, Frozen development comparison](POPULATION.md#frozen-development-comparison) and `fit_study` in [`population.py`](../population.py) | The gain of 0.0185 uses 159 companies. Another 85 had forecasts but no known outcome, and the page gives no best and worst case for them. | −0.0429 to +0.0222 if the 85 were known. The gain could be a loss. |
| 3 | The same comparison | It reads as the value of adding earlier rows. Most of it, 0.0129, comes from using 414 companies in place of 65. | Earlier rows account for 0.0056, with a range of −0.0119 to +0.0007. Zero is inside. |
| 4 | The same comparison | The model it beat did worse than a constant forecast. | Against that constant forecast, 0.2003, the gain is 0.0077, with a range of −0.0181 to +0.0027. Zero is inside. |
| 5 | [Trajectories, What was measured](TRAJECTORIES.md#what-was-measured), the row "2012–13 training" | Only 4 of the 224 signals from 2013 have a known outcome, because outcomes had to arrive before 2014. | The model learned almost only from 2012. That is one year, not two. |
| 6 | [Accounting, Recovery study](ACCOUNTING.md#recovery-study) | The table gives 33, 43 and 47 known outcomes in 2014, but not that there were 64 companies. It also leaves out the industry forecast, which was scored and did worst, 0.313 to 0.352. | For companies whose cash covered their debt, the share that recovered lies between 26% and 79% in the first row. |

## What was checked

- **Future information:** signals use only filings accepted before them, the scaling comes from training companies only, and every training outcome arrived before the first 2014 signal. Two leaks were already published and remain: the earlier rows in Population lab were picked using later membership, and the list of excluded companies was made with later knowledge. SEC data sets can also contain later corrections.
- **Companies left out because they failed:** a company that stopped reporting has no outcome, so it drops out of every score. Of the 175 training companies with complete inputs in Trajectories, 110 have no known outcome. The pages give the possible recovery rates, but not what this does to the comparisons. See row 2.
- **Repeated testing:** the same 159 companies scored 12 different forecasts across Trajectories and Population lab, and later studies used them again. No correction was made. Both pages do call the result exploratory. Treat any small gain on those companies as unproven.

## Using this

Don't quote the two ranges in rows 1 and 2 as evidence that one model beats another. A new study should fix its comparison against a constant forecast first, count large industries as few, and give best and worst cases for unknown outcomes.
