# Population lab · 30C-2B-13

A later [review](STUDY-REVIEW.md) found claims on this page that were too strong. The results below are unchanged.

**ABSTAIN.** Predicting positive directly reported operating cash flow next Q1 is different from predicting bankruptcy, shareholder recovery or net returns. The [frozen protocol](POPULATION-DESIGN.md) precedes this fit. All data end before 2016. No prospective, external or untouched validation occurred.

## Why did 877 signals yield only 65 training examples?

The [v10](TRAJECTORIES.md) training partition has 674 Q3 and annual chains, 243 also with prior Q1, 175 complete feature vectors and 65 observed targets among those 175. Across all 877, 189 have a candidate beyond the training cutoff. Those labels remain masked. Annual change in cash flow alone blocks 209 otherwise complete cases with known targets. Another nine lack only the operating ratio. Neither count establishes that an original fact exists.

Current cash and operating cash flow divided by positive assets require no historical changes. 747 have inputs, 414 also have targets, 71 recover. The possible recovery share among 747 spans 9.5% to 54.1% with unknown outcomes. One CIK per row does not imply independent economic exposure. Families A–G in the dashboard measure joint field availability in this extract. A zero can reflect tag coverage. No physical links are established. Family F on earlier rows is an uncomputed placeholder, excluded from the family table.

## Frozen development comparison

Ridge logistic regression with training-only standardization, clipped at five standard deviations and penalty one on slopes. The same 159 previously examined 2014 signals have 43 recoveries. Brier loss measures mean squared probability error. Smaller is better.

|Training|Positive / observed|Brier on 159|Training frequency baseline|Brier on wider 293|
|---|---:|---:|---:|---:|
|Lean on full histories|14 / 65|0.211183|0.200333|0.160679|
|Lean without history requirement|71 / 414|0.198256|0.207092|0.145814|
|Lean with earlier additions|91 / 438|0.192647|0.201231|0.146937|

The v10 combined model scored 0.215667 on 159. The primary expanded minus original lean difference was −0.018535. Resampling 30 two-digit SIC groups 5,000 times with seed 41012 gives a conditional 95% interval of −0.034275 to −0.003802. Approximate detectable change at observed cluster variation was 0.02254. This planning estimate provides no guarantee. The interval omits training variation, model selection and systematic bias. Expanded mean forecast was 22.4% versus 27.0% observed. At 0.5 all 43 positives were missed. On the wider sample of 293 with 54 recoveries, adding earlier rows slightly worsened loss versus 414. No evidence of capital preservation follows.

### Selection diagnostic added after the fit

The earlier rule takes the first qualifying 2009–11 Q1 per unused training-side CIK, preserving the v10 exclusions, industry and US filters and fiscal-year match at 350–380 days. Of 54 additions, 51 have inputs, 26 have outcomes and 24 have both. Before requiring cash, removing already selected v10 CIKs changed observed recoveries for 2011 from 31/114 to 13/13 and for 2010 from 12/30 to 9/12. A negative 2012 Q1 can itself qualify as a later signal and exclude a 2011 non-recovery. The earlier additions are selected using later information. Never deploy this rule. Preserve this result as a failed population design. Next assign CIKs once and choose the earliest eligible signal in chronological order without consulting future membership. Freeze the rule before attaching targets. Do not reopen the holdout.

## Source decisions

* [SEC financial statements](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets) supply eight ZIPs from 2009–10. They add 3,129 filtered reports, 106,656 fact entries, 940 CIKs and 35 new to the submission ledger. These are extracted observations subject to corrections and tagging errors. They do not prove unchanged original vintages.
* [SEC historical indexes](https://www.sec.gov/Archives/edgar/full-index/) supply 55,786 selected Q1 entries for 1998 and 2007. Filing days are metadata only. The first 12 annual filings per year by SHA-256 of index path yielded eight files with Article 5 candidate schedules. Review currencies, multipliers, context and original statements before use. No legacy schedule enters estimation.
* [Dell 8-K](https://www.sec.gov/Archives/edgar/data/826083/0001193125-13-416110.txt) documents $13.75 per eligible converted share and a separate $0.13 dividend for the October 28 record date. Preserve separate counts. No price path, individual eligibility, tax or realized proceeds assumed.
* Original statement searches for the 20 outside-precision cash-flow controls found a scale issue for Southwest in Q2 2011. Q3 in millions gives 985 minus 1,202 versus reported −218, compatible with display rounding. Mixed source units still prevent automatic repair. Repeated direct and cumulative amounts suggest duration checks. Keep all 20 quarantined. Preserve 77 open accounting exceptions and 49 pending debt rows.
* [SEC notes](https://www.sec.gov/data-research/sec-markets-data/financial-statement-notes-data-sets) are candidates for context review. [FDIC failure records](https://banks.data.fdic.gov/bankfind-suite/failures) concern banks and need a distinct entity model. [EDGAR crawler](https://github.com/lefterisloukas/edgar-crawler) is a parser lead only. Reddit, Kaggle and Hugging Face leads lack verified upstream price rights and complete delisting evidence here. CRSP access is not assumed. No third-party price files, filing text or licensed feeds redistributed. Only derived facts, identifiers and receipts are included. Follow [SEC access guidance](https://www.sec.gov/developer) when obtaining originals. Public availability does not establish blanket reuse rights.

## Offline reproduction

Use the repository Python environment. The preview opens Population lab from the workspace. Export the selected view to JSON. Outcomes on the issuer page are retrospective. Use Trajectories for masked replay.

```sh
python population.py Oracle-Population.sqlite
python population.py Oracle-Trajectories.sqlite --inventory
python population.py Oracle-Trajectories.sqlite --inventory --archive /data/early
python population.py Oracle-Trajectories.sqlite --archive /data/early --create new.sqlite
```

Inventory prints filenames, source URLs and hashes. With an archive it lists only missing or changed files. Place the 35 authorized originals on designated storage using these local names. No network requests are made. Creation verifies the read-only v10 source, checks all source receipts, rebuilds the study and refuses overwrites. Use the same Python runtime for exact floating-point reconstruction. Copy the closed database to separate backup storage and verify a restored copy with the first command. Verification checks v11 rows, summary, SQL loss and SQLite integrity. It does not re-audit every inherited table. Keep v10 separately.

The population_signal table holds all 1,462 records, early_report and legacy_index hold evidence, population_study holds the manifest and statistics, and population_predictions exposes 293 scored rows. The earlier trajectory_wealth view remains restricted to v10. No model promotion, paid services, live execution or AI inference.

[Going-concern warnings](GOING-CONCERN.md) later tested one more signal on these companies. It did not pass.
