# Payroll replay · Phase 30C-1

[Protocol](PAYROLL-PROTOCOL.md) locked before counting. This increment asks how often later revisions change whether payrolls were falling. It does not forecast markets. ABSTAIN on investment decisions.

## Reproduce

Run `python payroll.py` to check the pinned public [evidence](../evidence/payroll.json) and protocol. Run `python build_preview.py oracle.html` and choose Payroll replay. The date menu steps through eligible release instants. The chart uses first estimates in thousands, with gaps left blank. Opening the retrospective audit reveals later estimates and changes the JSON export. Changing dates resets that mode. The whole evidence bundle is accessible locally, so the UI is not a security boundary for blinded tests.

For a byte-for-byte reconstruction supply the original 94 files in a private directory on data storage, named by receipt key (rev or MMDDYYYY without extensions). Run `python payroll.py DIRECTORY` and `python payroll_check.py DIRECTORY`. The latter independently reads HTML, excludes annual summary rows, and recomputes the six counts and totals with SQLite. The source HTML includes mutable site navigation. A changed download will fail the digest check and needs separate review. Receipts preserve URL, SHA-256 and UTC retrieval time. The revision table retrieval time uses the download file's completion time. No background traffic or GPU required.

For deterministic as-of queries use `payroll.as_of(payroll.release()["tape"], aware_datetime)`. It returns eligible first prints up to the supplied instant. Missing windows and prints aged 35 days or more suppress the sum. This freshness limit is a conservative display rule, not a tested forecasting parameter. Dates from 2016 onward are rejected. For financial research, isolate this function's output from the retrospective bundle, use next eligible session execution and verify actual distribution delays before testing tradability.

## Evidence boundaries

- US Bureau of Labor Statistics [CES revision table](https://www.bls.gov/web/empsit/cesnaicsrev.htm), seasonally adjusted monthly total nonfarm payroll changes. The first, second and third sample estimates are distinct from subsequent annual benchmark revisions. Only the first estimate is eligible for replay. The other estimates have no modeled availability date. No current benchmark data substituted.
- [Employment Situation archive](https://www.bls.gov/bls/news-release/empsit.htm). January 2008–September 2015 observations. Compare the headline with the BLS first estimate. Require matching observation title, explicit embargo clock and calendar date. Convert EST and EDT to UTC. This verifies the stated release boundary, not instantaneous receipt or an unaltered original file. Four correction notices withheld pending scope review (June 2008, December 2009, November 2012, January 2015 observations). Withholding is conservative even when the notice concerns another table. Publication schedules and surviving archive copies can themselves reflect later information.
- [BLS public domain policy](https://www.bls.gov/opub/copyright-information.htm). Numeric facts and attribution only. No logos or third-party images.
- Mixed-date source pages include newer data. The revision reader selects only pre-cutoff tables and stops at September 2015. Archive discovery inspected metadata and downloaded two additional pre-2016 reports outside the study. Phase 30 previously parsed later market rows for integrity. No January 2016 onward strategies were scored or charted.

## Findings and next test

January 1979–September 2015 includes 441 candidate months. BLS flags incomplete revisions for March and April 2003 during a sample redesign. Ignore their placeholder zeros and break rolling windows. Among 439 complete months, 21 first-estimate contractions disappeared and six emerged by the third estimate. The mean absolute change was 55.4 thousand jobs. For three adjacent months the corresponding disagreement was 14 of 435 overlapping sums. Smoothing may delay warnings. Neither comparison establishes a crash predictor, independent crisis count or financial benefit.

Next date and corroborate second and third releases, review correction scope and extend first prints into earlier contractions. Then preregister a comparison between frozen first prints and the latest information actually known at each date. Keep the market holdout closed.
