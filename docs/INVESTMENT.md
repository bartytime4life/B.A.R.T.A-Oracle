# Does heavy investment come before sales growth?

**Result: both signals failed.** The decision is **ABSTAIN**. The study ran once on 28 December 2026, on real SEC filings from 2009 to 2015.

Unusually high capital spending did not improve a forecast of next year's revenue growth once last year's growth was known. Any gain was too small to tell from zero. This is not a test of stock returns.

The [frozen protocol](INVESTMENT-PROTOCOL.md) fixed the companies, formulas, dates and pass rules first. The [summary file](../evidence/investment.json) holds every total, the 28 file hashes and the protocol hash.

## Error of each forecast

Average error in next year's growth, measured in logs. Lower is better. An error of 0.116 is roughly 12 percentage points of growth.

| Forecast | Signal 1: spending ÷ depreciation | Signal 2: change in spending ÷ assets |
|---|---|---|
| **With the signal** | **0.11553** | **0.11539** |
| Growth groups, no signal | 0.11556 | 0.11567 |
| Training median | 0.12500 | 0.12506 |
| Last year's growth | 0.13507 | 0.13552 |
| No growth | 0.13940 | 0.13970 |
| Verdict | **Failed** | **Failed** |

The growth groups forecast uses only last year's growth, so it shows what the signal adds. Signal 1 lowered its error by 0.03% and signal 2 by 0.24%.

## How much each signal improved on the others

Improvement in average error, with its 97.5% interval. A pass needed every interval to lie above zero.

| Compared with | Signal 1 | Signal 2 |
|---|---|---|
| **Growth groups** | **0.00003** (−0.00038 to 0.00042) | **0.00028** (−0.00075 to 0.00099) |
| Training median | 0.00947 (0.00640 to 0.01300) | 0.00967 (0.00645 to 0.01326) |
| Last year's growth | 0.01954 (0.00798 to 0.03116) | 0.02013 (0.00871 to 0.03233) |
| No growth | 0.02387 (0.01875 to 0.02917) | 0.02431 (0.01858 to 0.02982) |

Both signals beat the three simple forecasts by more than the required 2%. Growth groups did almost as well without them, so nearly all of that gain comes from last year's growth.

## Companies

| | Signal 1 | Signal 2 |
|---|---|---|
| Training filings | 2,930 | 3,031 |
| Scored filings | 1,905 | 1,975 |
| Scored companies | 1,904 | 1,973 |
| Industry groups | 61 | 61 |
| 2014 filings without the signal, left out | 274 | 198 |
| **No usable outcome** | **188 of 2,093 (9.0%)** | **194 of 2,169 (8.9%)** |
| – no later 10-K in these files | 162 | 167 |
| – later 10-K without usable revenue | 25 | 26 |
| – changed fiscal year | 1 | 1 |

A company with no later 10-K may have failed, been bought, stopped filing or reported after 2015. These files cannot tell which.

**How far the missing companies could move the answer.** This is the improvement over growth groups after filling in every missing outcome.

| Missing outcomes set to | Signal 1 | Signal 2 |
|---|---|---|
| Very badly (−1) | 0.00018 | −0.00001 |
| Very well (1) | −0.00012 | 0.00052 |
| Whatever hurts the signal most | −0.00051 | −0.00083 |
| Whatever helps the signal most | 0.00057 | 0.00135 |

Each signal loses its lead in one of the first two cases, so each also fails the missing-company rule. The other three forecasts stay behind both signals in every case.

## Overlap with earlier studies

The result is **exploratory** because much of this data was read before.

| Scored filings | Signal 1 | Signal 2 |
|---|---|---|
| Inside the coverage study's archive | 1,457 (76%) | 1,512 (77%) |
| Company named in committed evidence | 1,204 (63%) | 1,254 (63%) |
| In neither | 437 (23%) | 450 (23%) |

In the last group the error was 0.11155 with signal 1 against 0.11190 for growth groups, and 0.11073 with signal 2 against 0.11143. The protocol allows this only as a description.

## Checks

- **Hashes first.** All 28 files were hashed before any outcome was calculated. The run accepted only those files.
- **Ten filings compared by hand.** They were drawn at random with seed 20261228 from filings that passed the entry rules. All 37 figures the reader found for the filing year matched the original documents. It left three measures missing although the filing showed a figure. One was an aircraft lessor's spending on planes and two were depreciation. Those companies used labels outside the frozen list, so the rule was left alone.
- **Recalculated separately.** A script that shares no code with the study gave the same errors, row counts, missing companies, intervals and limits.
- **Nothing from 2016.** No 10-K in the files was accepted in 2016. The latest acceptance was 31 December 2015, and the latest outcome used was 30 December 2015.

## How sure we can be

The intervals are narrow. In this test, the improvement over growth groups was at most about 0.4% for signal 1 and 0.9% for signal 2. Neither would matter in practice.

The test has limits:

- It scores one calendar year of forecasts, for US companies outside finance and real estate.
- Three groups of a signal are coarse. An effect only at the extremes could be missed.
- Growth includes acquisitions and inflation.
- Companies whose spending uses other labels, such as lessors, are left out.

## Questions for unused data

These were not tried here. Each needs its own protocol and data not used in this study.

- Does spending matter more over two or three years than over one?
- Do lessors and similar companies need their own spending measure?

## Repeat it

You need an SEC contact, set up on the **Connections** page or in `ORACLE_SEC_USER_AGENT`. Use an empty private folder outside this repository.

```bash
python3 investment_study.py ~/oracle-investment --fetch
python3 investment_study.py ~/oracle-investment --receipt
python3 investment_study.py ~/oracle-investment --run
```

1. `--fetch` downloads 28 quarterly SEC files, 2009 to 2015, one at a time.
2. `--receipt` records their hashes. Compare them with the summary file, because the SEC can replace a package.
3. `--run` checks the hashes, runs the study once and saves `result.json` in the same folder.

The other tests use invented companies. They show that later filings cannot change earlier forecasts, sealed records are refused, a planted effect is found, random data fails and vanished companies are counted.
