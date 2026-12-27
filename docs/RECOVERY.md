# Recovery lab • phase 30C-2B-7

**ABSTAIN.** No evidence to promote a recovery or trading rule. See the [design committed before the outcome screen](RECOVERY-PROTOCOL.md). This is the first annual panel and disclosure review, not a population-wide event study.

## What we tested

Five Q1 [SEC Financial Statement Data Sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets) give 630, 2,164, 1,912, 2,153 and 2,203 original December-year-end reports for FY2010–14. Count is 9,062 reports, 2,916 distinct filing CIKs. Some issuers share parents. No modern listing filter. Coverage depends on early XBRL adoption, quarter and exact tags. The SEC reprocessed the extracts in 2024. No representation of original dissemination latency.

US business address, SIC 1000–5999, one original 10-K per CIK/year. The eight phase 6 CIKs are withheld from comparisons. Restrict to negative annual consolidated operating cash flow, positive current long-term debt and principal repayments, and nonnegative disclosed issuance. Use first qualifying report before matching the following year. A missing amount never becomes zero. All 42 qualifying CIKs remain in the denominator audit, even when no qualifying next report exists. One issuer per CIK reduces duplicates but cannot ensure economic independence.

| Signal fiscal year | Issuance at least repayments | Below repayments | Overall | Missing |
|---|---:|---:|---:|---:|
|2010–12|8/21|4/9|12/30|3|
|2013|0/1|1/3|1/4|5|

Numerators count next annual operating cash flow above zero. Persistence predicts nonpositive throughout and misses 12 then 1 positive outcomes. The funding rule flags 13 then 1 observed false positives and misses 4 then 1 recoveries. Cash coverage alone gives 8/24 versus 3/5 in development, with one positive outcome among missing cash classifications. Replication has no observed below-cash comparator. Neither screen reaches the 30-observed-per-arm minimum. The 95% Wilson intervals in the app assume independent observations. Missing extremes are deterministic bounds, not confidence intervals. Borrowing could reflect stress, growth or genuine replacement funding. This design cannot establish causes or predict security returns.

### All eight missing follow-ups

We separately reviewed late 10-Ks for Lime Energy and Perma-Fix. Both disclosed negative cash flow. NxStage, NanoString and Cempra had negative cash flows reported under the continuing-operations tag, outside the exact primary tag. Adding the five observations as a sensitivity check changes the groups to 8/22 versus 4/10 and 0/4 versus 1/3. Three remain deliberately unscored. Hughes Telematics and Furiex were acquired. EveryWare reported Chapter 11. Exit status is not a cash-flow value, and a contingent merger right is not certain cash. The timeline links each original disclosure, including the acquirer's separate CIK for Furiex.

## Financing evidence and the earlier warnings

Phase 6 remains unchanged. The independent dollar-ledger test reproduced the 2014 annual proxy, +68.31% held and +15.65% after switching flagged exposure at 25 bp per side. This delayed annual comparison remains subject to survivor selection. No new executable price chain or after-cost performance claim.

- United drew $900m and used additional cash to retire $1.192bn due February 2014. That March 2013 transaction was observable before the prior December 2013 portfolio decision.
- Avis placed EUR 250m of notes into escrow. Conditions matter. An issuance amount cannot count as available cash by default.
- JetBlue disclosed $266m lower debt including roughly $94m prepaid. Old Dominion reported $142.314m remaining revolver capacity. Their cited reports appeared in February 2014. Withhold these reports at the earlier December decision. The reviews cannot prove why stocks rose.
- YRC separates proposed, exchanged, closed, funded and amended. The $700m term loan's LIBOR margin at closing was 700 bp. September added 25 bp subject to conditional reversal, explaining the later 725 bp observation. The separate consent fee must not be treated as interest. The 3,394,501 shares issued in a Series B exchange do not by themselves determine total ownership dilution.

The case ledger uses direct manual review plus automated accession, filer, date, text-marker and raw SHA-256 checks. It is deliberately selective. The cutoff uses the later of EDGAR acceptance date and filing date. This is end-of-day evidence replay, not an intraday execution clock. The full historical snapshot and selector include retrospective entities. The study view and exports reveal outcomes. No blinded holdout is opened.

## Reproduction and storage

- Open Recovery lab or run `python recovery.py --create new.sqlite`. SQLite v5 preserves earlier tables and adds annual_fact, recovery_sample, financing_event and recovery_source. Creation refuses existing paths. Back up files externally and verify PRAGMA integrity_check on a restored copy. Never replace v4 in place.
- Rebuild using `python recovery.py --verify DIRECTORY`. On designated data storage place 2011q1.zip through 2015q1.zip and the 17 full EDGAR submissions named ACCESSION.txt. Resolve each submission as https://www.sec.gov/Archives/edgar/data/FILER_CIK/ACCESSION.txt (no leading CIK zeros). The database has URLs and hashes. Respect [SEC fair access](https://www.sec.gov/about/developer-resources). No index text, exhibits or source ZIP files in Git. Only derived factual data, metadata and short verification anchors. Do not assume general redistribution rights to third-party exhibits. Any drift needs new review.
- Run `python -W error -m unittest discover -s tests`, `node --test tests/*.cjs`, `python build_preview.py preview.html` and the optional Playwright tests/ui_smoke.py with ORACLE_TEST_BROWSER set. Independent SQL reconstruction starts from annual_fact and matches all 42 classifications. It does not independently validate SEC tagging.
- The offline dashboard loads study summaries, case facts and links. It does not request external data automatically. No new runtime dependency, GPU, model, subscription or account needed. The source ZIPs total about 388 MiB. Rebuilding streams numeric rows. The sealed normalized snapshot takes under 0.5 MiB.

## Next evidence gate

Request an expanded frozen design covering all filing quarters, alternative fiscal year ends, validated taxonomy equivalents and separately dated funding completion. Preserve this exact-tag run. Require complete common-equity event chains, actual prices, execution delays and cost data before a new capital test. Longer histories, broader bankruptcy controls, case-level default probabilities, AI extraction benchmarking and automated archive refresh remain open. January 2016 onward stays sealed. No trading or model promotion.
