# Quarterly reconstruction findings · 27 December 2026

**ABSTAIN.** The cash-coverage rule failed to improve the 2014 provisional Brier loss over the earlier unconditional frequency. A single directly comparable operating cash flow check is inadequate validation. No verified additions, financial recommendations, security returns or after-cost capital preservation estimates.

## Baseline and eligibility

Restored SQL checks reproduced B 50, C 67, D 74, 443 signals, 3,030 annual debt gaps and the original fact counts. The preserved 70,769 filings include 50,889 original quarterly reports across 5,274 CIKs and 1,571,534 original quarterly line records across a 58-concept dictionary. 941 distinct submission receipts checked. 762 submissions support the 375 candidates plus six overlapping control pairs. Documents also cover 59 debt reviews and 124 exceptions. Counts overlap.

Of 443 signals, 10 direct outcomes remain unchanged. Of 433 missing, 42 lack an eligible match and 16 more lack the applicable Q1-to-Q2 structure or YTD data. The remaining 375 split as follows.

|Disposition|Count|
|---|---:|
|Provisional arithmetic pending scope and revision review|158|
|Taxonomy version mismatch|168|
|Fiscal period mismatch or absence|9|
|Fiscal calendar mismatch or absence|6|
|No qualifying consolidated context|29|
|Document metadata check failed|5|

The 183 conflicts are conservative exclusions. The taxonomy test alone does not demonstrate a change in meaning. Do not bypass it wholesale. Independently compare definitions and scope for the 168 pairs before designing a new test. All 158 arithmetic leads require revision and entity continuity checks. No sign-ambiguous case reached the final precision rejection step.

## Validation and statistical limits

2,344 subtractions reproduced in SQL. Across financial line items, 942 of 1,087 direct comparisons were exact, 1,003 agreed within rounding and 84 exceeded bounds. No strict positive-to-negative reversal. Median absolute relative error among nonzero direct values was zero. Mean absolute error was $299,077, influenced by large observations. Lines are correlated, and zero sign reversals do not certify individual values. Only one of six direct CFO controls survived (four taxonomy changes, one context exclusion). It matched exactly. False acceptance and rejection rates cannot be estimated reliably.

E and F have eight observed early outcomes, all covered, and two later outcomes, both below. G includes the 158 provisional additions. Coverage means cash at least current long-term debt. The target is strictly positive next-quarter operating cash flow.

|G|Covered positive|Below positive|Balanced accuracy|MCC|
|---|---:|---:|---:|---:|
|2011–13|69/96|23/39|56.1%|0.126|
|2014|12/22|7/11|45.9%|−0.087|

2014 Wilson 95% intervals span 34.7–73.1% and 35.4–84.8% respectively. Missing-case extremes span 25.5–78.7% and 41.2–76.5%. Neither group meets 30 observations. Training on earlier observed G cases and scoring 33 later observations produced Brier losses of 0.255438 unconditional, 0.263170 by coverage, and 0.313447 by industry with global fallback. Lower is better. Missingness, selection and possible accounting changes preclude a general inference. No threshold optimization or model promotion. H remains closed.

G coverage was 52/153 below $100 million assets and 115/289 at or above that level, plus one unknown. Annual coverage was 44/89, 56/190, 35/100 and 33/64. SIC2 denominators are in study.json. Failure and acquisition bias cannot be ruled out without independently linked outcomes. No cluster-adjusted significance or calibrated risk claim.

## Accounting review

All 49 pending documents were screened. Soy Energy's $5,606,432 tied to two lines. Two Enphase candidates of $2,384,000 and $3,507,000 require discount and scope review. Remaining screens include 10 possible mixed leases, six dash cases, ten ambiguous maturity leads and 20 without a decisive standard line. All 49 await independent adjudication. Five earlier anchors rechecked. Sears and Protea remain excluded from the primary cohort. No missing or dash amounts became zeros.

Across 98 quarterly and 26 annual balance flags, 90 pairs remained unequal outside rounding, 17 fell within rounding tolerance and 17 lacked qualifying contexts or metadata. No silent adjustments. No finding of wrongdoing.

## Verification and open work

The closed v8 database is approximately 150 MiB. A local restored copy passed the checker and earlier cohort replication. Median warm review lookup was 0.007 ms and p95 was 0.028 ms across 443 reads here. These figures exclude extraction, networking, rendering and disk cold starts. Owner hardware, full-build peak memory, local Qwen inference and physical backup recovery remain unverified. No permission to trade, merge or release the holdout.

Highest priority is a blinded accounting equivalence audit across adjacent taxonomy releases and the 84 disagreements. Retain a new direct validation set separate from these diagnostics. See RECONSTRUCTION.md for commands, data definitions, safeguards and limitations.
