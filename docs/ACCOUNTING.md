# Accounting proof · 30C-2B-11 · 27 December 2026

A later [review](STUDY-REVIEW.md) found claims on this page that were too strong. The results below are unchanged. Most open gaps were [explained later](EXCEPTIONS.md).

**ABSTAIN.** No verified additions, return estimates, AI qualification or broker use. [Protocol](PROOF-DESIGN.md) and [frozen v8 study](RECONSTRUCTION-RESULTS.md). All additions below are retrospective.

## Repair and verification

The PR 39 merge test used a base without eight X-Ray artifacts. Four Windows/Linux jobs failed on the missing Python module. Restore the eight exact PR 38 blobs, including tests and receipts. No test removed. A green local workspace did not ensure those files were in the base.

The read-only v8 check reproduced 2,344 subtractions, 443 signals and 375 leads. A separate rendered-table pass read the 941 original submission files and matched their raw receipts. The HTML parser does not read XBRL to select lines. Both representations come from the same issuer, so confirmation of a number does not constitute independent evidence of accounting comparability.

## Taxonomy decisions

Five versions yield 284 concept records for the selected 58 tags. Compare declared attributes and normalized English documentation independently. For the operating cash flow tag, 91 candidate transitions from 2011 to 2012 and 10 from 2013 to 2014 had identical selected attributes and documentation. In this registry EXACT_EQUIVALENCE means this narrow match. It does not certify equivalent financial statement scope or identical taxonomy networks.

The 21 transitions from 2009 to 2011, 41 from 2012 to 2013, four from 2012 to 2014 and one from 2011 to 2013 retain operating cash flow including discontinued operations but have documentation changes. The 2011 language clarifies balance treatment. The 2013 definition is shorter. These 67 are conditional only. Taxonomy alignment occurs on a temporary copy of the operating cash flow cells. All fiscal, sign, unit and v7 amount gates still apply. No crosswalk is granted for company extensions. 15 fiscal and 34 missing-evidence exclusions are retained.

## Evidence and validation

Of the 158 same-version provisional pairs, nine had a unique rendered row and explicit matching table scale in both documents. Another 102 matched both amounts with weaker evidence in each. Table numbering is one-based in document order. First numeric column, missing scales, repeated tables, truncated labels and absent headings require manual confirmation. All five comparable direct controls agreed within rounding after alignment, up from one. The sixth lacked a qualifying context. No new standalone target was independently certified.

All 84 discrepancies across 29 filings were recalculated as six-month amount minus reported Q2 minus original Q1. Six tied to U.S. Pipe at [Mueller Water, March 2012](https://www.sec.gov/Archives/edgar/data/1350593/000135059312000033/0001350593-12-000033-index.htm), HTML table 14. For example, $197.0m less $100.9m equals $96.1m of discontinued Q1 sales. Its exclusion reconciles the sales difference. The other ties cover cost, gross profit, operating expense, operating income and tax. Preserve the source values. Four other rows imply sign reversals and 74 need other investigation. No adjustment to authoritative figures. All 59 debt filings have a locator review. The 49 outstanding cases still need accounting adjudication. Prior balance discrepancies remain in v8.

## Recovery study

|Diagnostic|Earlier seen|2014 seen|2014 covered positive|Below positive|Balanced accuracy|Brier base|Brier rule|
|---|---:|---:|---:|---:|---:|---:|---:|
|G|135|33|12/22|7/11|45.86%|0.255438|0.263170|
|Plus matching definitions|226|43|15/31|7/12|45.996%|0.257990|0.256966|
|Plus conditional mappings|289|47|17/35|7/12|46.29%|0.260970|0.260351|

Lower loss is better. The narrow Brier advantage changes with inclusion rules. The 2014 below-coverage group remains far below 30. In all three versions, fewer covered companies recovered proportionally than below-coverage companies in 2014. No causal explanation, model superiority or shareholder performance established. Do not tune against these years. The next control set should be selected by issuer and period before reading financial outcomes. No new trajectory or combined forecasting model was trained.

## Reproduction

Keep submissions, taxonomies, caches and database copies on a designated large volume. Use the v8 filings.csv receipts. Registry URLs and SHA-256 digests are in taxonomy.json. Download schemas and documentation to TAX using their URL basenames. Keep original definitions locally. Only hashes and selected declaration metadata are distributed. Review [FASB terms](https://xbrl.fasb.org/terms/TaxonomiesTermsConditions.html), [2009 terms](https://xbrl.us/legal2009) and [SEC archive guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) before obtaining or redistributing materials. Public access does not license republishing entire filings or taxonomies.

The dashboard, study, verification and migration use Python standard library and SQLite with JSON. Optional fresh HTML extraction was tested with lxml 6.1.1, Python 3.12. Cache files are write-once by accession, use a new directory after parser changes. A corrupt cache fails the evidence receipt. [Arelle](https://pypi.org/project/arelle-release/) is a candidate Apache-2.0 XBRL validator. It was not benchmarked or added to the runtime. Full linkbase validation, extension interpretation, broad Q3/Q4 expansion and new issuer adjudication are future work.

```
python statement_review.py v8.sqlite FILINGS CACHE
python accounting.py v8.sqlite --taxonomy TAX --cache CACHE --create v9.sqlite
python accounting.py v9.sqlite
python -W error -m unittest discover -s tests
node --test tests/*.cjs
python build_preview.py preview.html
```

Create a fresh output. Back up the closed file separately, compare SHA-256 and rerun the checker after restoring it. Keep v8 to roll back. Tables taxonomy_registry, html_review, proof, line_review and debt_review preserve version metadata, rendered locators, calculations, disagreements and maturity leads. Views registry_concept, proof_math, accounting_trajectory and false_alarm_review are diagnostics. The 331 proof_math rows include five direct controls. Earlier raw evidence, outcomes and economic veto are preserved.

Optional local benchmark command: python proof_lab.py FILINGS --split development --local. Use only with locally installed qwen3:8b. Three issuer examples for development, one validation and one reserved, deterministically ordered by identity hash. Five earlier debt labels are review anchors, not qualified gold data. Only the stub and scoring harness were exercised. The earlier extraction workflow already used these labels. No unseen model evaluation claim. No workstation, GPU, physical backup, security return, narrative contradiction or hardware efficiency claim.
