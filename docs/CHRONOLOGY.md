# Recovery replay · v12

**ABSTAIN.** This study concerns positive operating cash flow next Q1, not solvency, shareholder returns or investment suitability. See the [protocol](CHRONOLOGY-DESIGN.md), [v11 counterexample](POPULATION.md) and [v10 model definition](TRAJECTORIES.md). No trading, promotion or 2016+ research data in the experiment. The broader app contains separate historical demonstrations which are never inputs here.

## Why the old result changed

A negative 2012 Q1 could both count as a failure to recover from a 2011 signal and qualify its issuer for a later sample. Removing later members erased such failures. The previous 2011 comparison changed from 31/114 to 13/13 positive known targets. We retain both counts, remove all previous-panel membership tests, assign by CIK hash once and take the earliest qualifying filing within the appropriate window. The new 2011 population has 189 first signals, 41 positive and 102 nonpositive, with 46 unknown. Other panel exclusions also changed, so this is not a single-factor comparison. Five historical prefix checks establish invariance on these inputs. CIKs may share parents or economic risk. The effective number of independent companies is unknown.

## Data flow and definitions

The v11 read-only backup supplies 28 SEC statement packages. Only original US business address, SIC 1000–5999, Q1 10-Q submissions in the inherited extract are considered. Selection does not require continuing reports. Each period uses the direct USD entries, unique as in v10. No amended forms or later outcome fields are accepted as signal features. SEC package values can incorporate retrospective corrections. Original vintage fidelity, tradeable issue identity and intraday availability remain unproved. Acceptance timestamps use source wall time, with date queries inclusive through the end of that source day. No simulated fill is assumed.

* forward_decision holds the 12,722 candidate decisions through 2014 in acceptance and accession order. detail stores CIK, issuer, SIC, accession, period, fiscal year, acceptance, source package, USD assets, cash and CFO, reason, partition, sector and two ratios. First signals require positive assets and negative CFO. Repeats inside 540 days remain visible. No observation is replaced because of missing cash or future reporting. Training is 2009–12 and evaluation 2014. The earliest observation within a window need not be the company's first distress.
* forward_result adds retrospective links, observed acceptance time, status, y, incomePositive, fcfPositive, optional forecast p, comparison control accession and filing leads. An observed target requires one eligible next fiscal Q1 at 350–380 days by period, accepted before 2014 for training and 2016 for evaluation. Controls are positive CFO peers selected without replacement by year, two-digit industry and nearest log assets. They may later become distressed. Controls and repeats never enter fitting. Only the first-signal partition is CIK-disjoint.
* filing_lead links unresolved signals to 2,209 index entries across 24 quarterly SEC indexes (2010–15) within 540 days after acceptance, truncated at partition cutoffs. Priority goes to Form 15/25, then NT 10-Q, then periodic filings nearest the anniversary. Windows can differ in length. The 94 selected original headers match CIK, form family, accession and timestamp window. No legal effect, delisting proceeds or reason for missing data inferred. The other groups contain 169 late notices, 191 periodic filings and seven without a selected entry. Lack of an entry proves nothing about bankruptcy.
* forward_evaluation is retrospective. forward_study holds study metrics, protocol hash, archive URLs, SHA-256 receipts and screen data. The as-of command reads only the pinned feature ledger. The database and browser contain outcomes for explicit retrospective review. They are not an access-control boundary against someone reading the full file. Use only the as-of export for blind research.

## Results

Of 1,574 first signals, 235 recovered by this definition, 878 did not and 461 remain unknown. Of the unknowns, 304 have no matching quarter, 133 lack resolved CFO, 23 have fiscal mismatch and one is ambiguous. Positive income is observed in 355 cases with 431 unknown. Positive CFO less nonnegative capex is observed in 124 with 923 unknown. Neither secondary endpoint substitutes for shareholder outcomes. Among 1,082 matched pairs, 195 distress signals and 635 controls had positive follow-ups, with 298 and 231 unknown respectively. This is descriptive and cannot establish causality.

Of 913 first training signals, 613 have both inputs and target, including 137 positives. Of 661 evaluation signals, 579 support forecasts, 377 can be scored and 78 scored targets are positive. All models below use identical rows within each column. Lower Brier loss is better.

|Fit|Original 159|Broader 377|
|---|---:|---:|
|Lean 65|0.211183|0.172354|
|Lean 414|0.198256|0.159485|
|Lean 438, biased selection|0.192647|0.159200|
|Chronological 613|0.193208|0.160005|
|Chronological frequency|0.199507|0.164366|

The primary difference −0.004361 has a conditional 95% interval of −0.011023 to +0.002114 across 40 industries and −0.010284 to +0.001416 with issuer resampling. Approximate 80% power detectable difference is 0.00955 under observed clustering. Training uncertainty is omitted. The 999 label shuffles give a descriptive lower tail fraction of 0.001 including the observed value. This checks randomized association under exchangeability, not superiority to the fitted baseline under industry dependence. Assigning the 202 unobserved forecastable outcomes to minimize or maximize the paired difference gives −0.027059 to +0.031697. No assumption of random missingness is warranted.

Forecast mean 23.14%, observed 20.69%, calibration intercept −0.223 and slope 0.933. ROC AUC 0.606 and average precision 0.259 show limited separation. At 50% no scored prediction qualifies. At training prevalence 22.35%, 58 correct positives accompany 183 false positives and 20 misses. Neither threshold is approved. The 2011 walk abstained with one training case, 2012 used 40 and scored 0.12736 vs 0.17339 on 439, 2014 used 613. Only one designated evaluation year exists. No independent time-regime inference. An exploratory post-fit cash-only score of 0.159965 and CFO-only 0.163760 do not establish incremental value. No model search or tuning. No confirmatory secondary tests.

## Best and worst cases with chance

Three studies give the lowest and highest Brier difference that the unknown outcomes allow. Those bounds leave out chance, so they look more certain than they are. [`missing_intervals.py`](../missing_intervals.py) rebuilds each study's rows from its saved receipt, matches the published bounds and adds a 95% interval. This was done after the studies and changes none of their results.

|Study|Companies|Unknown|Published bounds|With chance|
|---|---:|---:|---:|---:|
|v12, this page|579|202|−0.02706 to +0.03170|−0.03430 to +0.04525|
|[v15](GHOST.md)|579|193|−0.02613 to +0.03021|−0.03372 to +0.04409|
|[v16](STATEMENT16.md)|579|170|−0.02428 to +0.02765|−0.03219 to +0.03988|

**The usual method was rejected.** [Imbens-Manski intervals](https://scholar.harvard.edu/sites/scholar.harvard.edu/files/imbens/files/confidence_intervals_for_partially_identified_parameters.pdf) had to cover the true value at least 95% of the time in simulations with the real forecasts and the real industry sizes. Their lowest coverage was 93.0%. A few industries hold most of the companies, so the 43 industries count as only about 13.

The interval shown instead covers the whole range between the bounds and uses a t value for those 13. It was chosen after a first simulation showed that the usual method failed. Its lowest coverage in 48 settings was 95.3%, with 20,000 draws each. The settings varied how alike companies in an industry are, how common recoveries are and which outcomes are hidden. They all treat industries as independent and do not include the error from fitting the model.

```sh
python missing_intervals.py
python missing_intervals_check.py
```

The second command needs NumPy and SciPy.

## Reproduce and restore

Run from the repository. Python 3.12 is the reference runtime. Keep raw data and backups on separate designated volumes. Do not overwrite earlier databases. Replace example paths with actual storage paths.

```sh
python chronology.py Oracle-Chronology.sqlite
python chronology.py Oracle-Chronology.sqlite --as-of 2012-06-30 > features.json
python chronology_fetch.py /data/inputs
python chronology.py Oracle-Population.sqlite --freeze --folder /data/new-study
python chronology.py Oracle-Population.sqlite --inventory --indexes /data/inputs
python chronology.py Oracle-Population.sqlite --folder /data/new-study --indexes /data/inputs --create new.sqlite
python filing_review.py /data/inputs
python chronology_check.py new.sqlite
```

Create empty input and study directories first. The optional final check uses NumPy and SciPy. Other commands use the standard library. The fetch command lists receipts offline. Only an explicit --download with SEC_CONTACT set to a valid identifying contact sends that contact to SEC. It skips matching files and quarantines drift, with file-level restart on a filesystem supporting hard links. Inspect interrupted partials before retrying. Follow [SEC guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) and [source notes](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets). This release includes derived data and receipts only for new sources. No redistribution of original filing text or new price feeds. Verify closed copies on separate storage by matching whole-file SHA-256 and running the first command. Keep v11 to reproduce construction. Metrics include floating point values and exact rebuilds may require the reference runtime.

## Remaining work

Review index leads against actual statements and corporate exit documents. Preserve unknown status unless resolved. Missingness by cash/assets below 10% versus higher was 87/261 vs 115/318 in evaluation, with 29/82 unknown among cases missing cash. The cash split is exploratory. No support yet for weighting corrections, formal competing-risk inference, raw vintage certification, broad OTC prices, complete after-cost accounting, GPU or local LLM accuracy claims. No protected period may be opened based on these results.
