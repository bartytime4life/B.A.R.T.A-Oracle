# Phase 30C-2B-16 · Statement lab

ABSTAIN. Retrospective pre-2016 research. The outcome is positive consolidated operating cash flow next fiscal Q1. No return, bankruptcy, tradability or recovery inference.

## Evidence
See [frozen protocol](RECONSTRUCTION16-DESIGN.md). Review is accession-specific. Table and row numbers are one-based in the primary document, with the first current amount scaled to USD. Read the three-month heading, unit and comparative year before using the review map. Both identities must reconcile exactly. Missing currency lines remain absent. Arithmetic alone cannot prove scope. The manual map is fixed, not a parser for unseen filings. Never silently reassign an issuer across an accounting change.

Of 433 previous unknowns, 28 direct statements added 12 positive and 16 nonpositive labels. Across 1,574 issuers, 253 positive, 916 nonpositive, 405 unknown. No relabeling of prior known outcomes. The expanded search across 148 prior empty cases found 1,225 index entries for 145 issuers, 51 verified headers and three additional 10-Q period-gap matches requiring review. Leads do not become labels. Index dates and acceptance timestamps remain distinct.

- [Ambient Item 1.03](https://www.sec.gov/Archives/edgar/data/1047919/000135448814003778/ambt_8k.htm) reports a voluntary petition. No assumption of zero proceeds.
- [Turtle Beach](https://www.sec.gov/Archives/edgar/data/1493761/000149376114000012/hear-2014930x10q.htm) illustrates why the same CIK can span noncomparable operating histories.

## Results
632 complete training rows, 139 positive. Conditional Brier scores, lower is better.

|Evaluation|Frozen v13|Refit|Refit with filing lag|Training frequency|
|---|---:|---:|---:|---:|
|Original 386|0.161979|0.161990|0.161051|0.165912|
|Expanded 409|0.170082|0.170094|0.168536|0.174366|

The extra labels slightly worsened refit loss on the same cases. Lag is calendar days from the signal period end to acceptance. Its expanded loss difference was −0.001558 with a 41-industry interval of [−0.005171, +0.002985]. Refit versus frequency also crossed zero. At 0.50 the refit missed all 92 positives. Unknown outcomes can reverse the ranking. Repeated development comparisons and selective missingness preclude promotion. The optional independent solver also found cash/assets alone scored 0.169994, slightly better than both ratios. Keep the holdout sealed.

## Reproduce
Build the [v13 database](GHOST.md) first. Python 3.12 recommended.

    python statement16.py Oracle-Ghosts.sqlite --create Oracle-Statements.sqlite
    python statement16.py Oracle-Statements.sqlite
    python statement16_check.py Oracle-Statements.sqlite

Last step uses optional NumPy and SciPy with a separate BFGS implementation. For original replay add --originals DIR --indexes DIR --extras DIR to creation. Use the v13 filing and index directories and a separate directory of accession.txt originals from statement16.release()["docs"] URLs. Observe SEC fair access. The pinned compressed receipt and review map contain derived observations and links only. Keep originals off Git. Creation refuses overwrite. Query statement16_targets for previous and updated labels. The facts table is keyed by signal accession. Events are keyed by disclosure accession. All are retrospective. The dashboard reads pinned evidence offline without database credentials.
