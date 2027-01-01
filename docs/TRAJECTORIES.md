# Financial trajectories · Phase 30C-2B-12

A later [review](STUDY-REVIEW.md) found claims on this page that were too strong. The results below are unchanged.

**Decision — ABSTAIN.** The simple historical recovery frequency had the lowest prediction error. Keep the models in research. No real-money comparison was possible. [Frozen protocol](TRAJECTORY-DESIGN.md) · [v9 evidence](ACCOUNTING.md).

## What was measured

The target is positive directly reported operating cash flow in the same quarter one fiscal year later. This tests recovery in a seasonal comparison. It does not measure bankruptcy, stock performance, sustained recovery or next-quarter accuracy. Earlier A–G results are preserved. H and 2016 onward are closed.

An original negative Q1 cash-flow signal, positive assets and the preassigned CIK partition determined entry. Select the first qualifying filing by acceptance, excluding simultaneous duplicates. Use Q3, fiscal year end and Q1 balance snapshots with adjacent periods 77–105 days apart and the same fiscal labels expected by the protocol. Only earlier accepted inputs are eligible. An original prior Q1 at 350–380 days supplies the year-over-year comparison. Use direct cash flow only. SEC dataset period ends are rounded. This is a retrospective analysis of reprocessed records, with historical issuer exclusions and possible revision and selection effects. The exclusion roster uses information unavailable to a contemporary investor. This cannot be represented as an executable historical strategy.

|Partition|Distinct signals|Complete inputs|Observed outcomes|Paired cases|Positive|
|---|---:|---:|---:|---:|---:|
|2012–13 training|877|175|477|65|14|
|2014 evaluation|531|244|342|159|43|

Of 1,408 signals, 1,121 have a Q3 and year-end chain. 632 also have an eligible prior Q1. 419 have complete financial features. No missing value becomes zero. Every training follow-up was accepted before 2014, so later training signals can be censored. The 85 missing evaluation outcomes among complete inputs allow recovery rates from 17.62% to 52.46%. Prior study exclusions left zero usable positive current-debt coverage comparisons. This precludes extending the old rule to this sample. Industry and size results use the identical paired rows as the models.

## Results

|Model|Brier loss ↓|ROC AUC|False positives|Missed positives|
|---|---:|---:|---:|---:|
|Training frequency|0.200333|0.5000|0|43|
|Asset size group|0.201334|0.4020|0|43|
|Levels|0.211196|0.4242|0|43|
|Velocity|0.214484|0.4000|1|43|
|Acceleration|0.215401|0.4336|1|43|
|Combined|0.215667|0.4389|1|43|
|SIC2 group|0.231456|0.5532|28|35|

The primary velocity-minus-levels difference was +0.003289 loss. The 95% percentile interval from 5,000 paired resamples of 30 evaluation SIC groups was +0.000620 to +0.006904. Removing one industry at a time left differences from +0.001469 to +0.004013. This conditions on fitted models and observed targets. It cannot capture training instability, broad macro shocks or missingness. Training has only 14 positive observations. Treat the finding as exploratory. No tuning or secondary significance claims. At 0.5, none of the fitted models found a single positive. An absence of false positives for the frequency baseline reflects predicting no recoveries. Do not use this as a safety rule.

Inputs in order are working capital/assets, cash/assets, Q1 CFO/assets, their first two balance-ratio changes, corresponding second differences, change from prior Q1 CFO/assets, and Q1 operating income/assets. Working capital equals current assets less current liabilities. Only positive assets qualify. Differences are in ratio units, with no annualization. Fiscal year-end cash flow is annual and never treated as a quarter. Ratios rounded to ten decimal places. Ridge logistic models use the first 3, 5, 7 and 9 inputs, training standardization, clipping and Newton updates. Sector and size frequencies fall back to overall frequency. Probability scores clip at 1e-9. The optional SciPy BFGS check agreed within 4e-10 on all four models, using the same feature matrix. It does not validate the source accounting.

Method context: [Casey and Ruch (2024)](https://ideas.repec.org/a/spr/reaccs/v29y2024i4d10.1007_s11142-023-09805-5.html) motivates matching measurement scope when comparing predictors. [Barth, Cram and Nelson](https://www.gsb.stanford.edu/faculty-research/publications/accruals-prediction-future-cash-flows) motivates examining components separately. This limited sign study is not a replication of either paper.

## Direct validation

250 pairs from 63 CIKs were selected on availability of direct and cumulative disclosures before measuring the differences. Retrieve 395 original submissions. Neither this coverage-selected sample nor repeated issuers represent an independent market-wide sample.

|Quarter|Exact|Additional within precision|Outside|Withheld|
|---|---:|---:|---:|---:|
|Q2|46|7|8|61|
|Q3|76|7|12|33|

156 comparable pairs covered 47 CIKs. 20 exceeded precision across 17 issuers. 74 had taxonomy changes and 20 other checks failed. Preserve both sign reversals. Southwest Airlines 2011 Q2, tables 13 and 14, shows a million-fold scale discrepancy. Northwest Biotherapeutics 2015 Q3 operating cash use in management discussion agrees directionally with the YTD difference, contradicting the standalone positive tag. The review ledger includes accessions, contexts and source URLs. Do not silently repair either. No reconstructed observations were promoted.

One of 78 earlier discrepancies ties arithmetically. [Monarch Cement Q2 2013](https://www.sec.gov/Archives/edgar/data/67517/000006751713000023/0000067517-13-000023-index.htm) table 5 reports Tulsa Dynaspan discontinued tax benefits of $710,000 quarterly and $1,300,000 cumulative. Removing the implied negative $590,000 from the earlier scope accounts for the +$590,000 tax difference. 77 remain open. Soy Energy and Enphase debt note amounts were rechecked. No independent debt approvals. All 49 continue pending.

## Local operation

Use Python 3.12 and SQLite with JSON support. Preserve v9 and create new targets. Use designated large storage for raw submissions. The source manifest lists exact SEC archive links and receipts. Use [SEC fair access](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data). Public access does not convey unrestricted redistribution rights. Do not publish complete submissions. Store each original as accession.txt and its exact source URL in an adjacent extensionless file named by accession. No network requests during rebuild.

```
python trajectory.py v9.sqlite --filings FILINGS --create new.sqlite
python trajectory.py new.sqlite
python trajectory_replication.py new.sqlite
python build_preview.py preview.html
python -W error -m unittest discover -s tests
node --test tests/*.cjs
```

The replication command alone requires NumPy and SciPy. Use the original Python environment for exact numeric receipts. Copy the closed database to separate backup storage, restore to a fresh filename, compare file hashes and run the checker. The host backup device has not been tested.

Tables trajectory_sample, trajectory_instance, trajectory_control, trajectory_study and trajectory_audit preserve signal windows, filing receipts, comparison pairs, fit statistics and earlier discrepancies. Views trajectory_features and trajectory_forecast separate feature vectors from later outcomes. trajectory_wealth abstains on every case pending a verified security and return chain. The dashboard masks outcomes until reveal, but the single file contains all evaluation results. Do not train from the preview.

## Open gates

Investigate the 20 direct-control failures before scaling ([half are now explained](EXCEPTIONS.md)). Seek disjoint negative Q1 examples with usable earlier histories and mature outcomes. Pre-register a comparison of a smaller input set on an expanded training population before examining new outcomes. Do not open the holdout. Q4 residuals, physical data joins, full forensic scoring, sustained recovery, AI evaluation, issuer-level debt adjudication, tradable returns and geographic mapping remain unvalidated or unimplemented. No automated promotion, brokerage integration or live trading.
