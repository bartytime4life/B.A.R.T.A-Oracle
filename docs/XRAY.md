# Financial X-Ray · Phase 30C-2B-9

**ABSTAIN** on investment use. See the [design recorded before extraction](XRAY-PROTOCOL.md) and [v6 universe](COVERAGE.md). Original 2011–15 SEC packages are reprocessed historical extracts. They cannot certify a contemporaneous information set. [SEC financial statements and documentation](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets). This project distributes selected numeric facts and citations. Obtain archives independently under applicable terms and fair access. No wholesale filing text, paid sources, brokerage access or 2016+ observations.

## Results

50,889 original quarterly reports from 5,274 primary CIKs, 50,723 with selected facts. 58 standard concepts across 70,769 original and amended reports. No replacement by amendments. CIKs are registrants, not securities. Restriction to US business addresses and SIC 1000–5999, standard tags, no segments or co-registrant facts limits inference. Repeated names, changing entities, joint filings and stale tags need review. 98 unequal quarterly totals among 49,763 comparable pairs plus 26 annual exceptions need source reconciliation. Differences alone imply no wrongdoing.

12,604 standalone CFO values and 38,484 YTD values overlap in Q1. From 443 first signals, 401 had eligible follow-ups and 10 supplied direct outcomes. Treat covered as predicting positive next-quarter CFO. Missing cases are outside the confusion matrix.

|Signal period|True positive|False positive|False negative|True negative|Missing|
|---|---:|---:|---:|---:|---:|
|2011–13|6|2|0|0|371|
|2014|0|0|2|0|62|

Only the covered arm was observed in the first period and only the below arm in the second. No comparative estimate is defensible. No trade, bankruptcy or return outcome was tested. The interface reports Wilson intervals conditional on observation plus missing-case extremes. 375 missing Q1 outcomes have a subsequent YTD value. Check original XBRL context dates, restatements, fiscal scope and units before a separate differencing experiment. Preserve the direct result.

Study C debt audit reproduced 3,030 gaps, including 59 otherwise meeting the proceeds and repayment conditions. Five separate current amounts on original statements or notes came from CIKs outside C. Two Sears estimates rely on compatible lease scope. Three Protea amounts remain mixed. 49 pending. No changes to A–D. Source receipts verify document identity and selected anchors, not independent accounting approval. Original dates can differ from rounded dataset periods.

## Offline build

Use Python 3.12+ with SQLite JSON and STRICT support. Keep archives, cache, databases and backups on designated data volumes. Follow the v6 guide for the base. Supply the same twenty ZIPs, or a previously verified extraction cache. Choose a new output filename.

```
python xray.py --base v6.sqlite --archive ARCHIVES --cache CACHE --create v7.sqlite
python xray_check.py v7.sqlite
python build_preview.py preview.html
```

Optional second argument to xray_check.py is a local directory of ten accession.txt files listed with URLs and hashes in xray_review.detail. Verify a separate restored copy with the same checker. Cache files are canonical UTF-8 JSON lines, one per accession. xray.release() verifies and decodes evidence/xray.json (base64 zlib JSON). SQL replication reads original direct cells in the pinned conflict-free sample. It shares the extract and cannot independently confirm filing semantics.

Join xray_report to submission on accession. xray_fact expands the JSON as decimal text, unit, taxonomy and duration. Zero quarters denotes an instant. xray_quarter uses unambiguous whole-dollar fields and six-place ratio strings. Current ratio = current assets / current liabilities. Working capital = difference. Interest coverage = operating income / interest expense. Margin uses Revenues only. Cash coverage uses cash and equivalents / current long-term debt, without assuming availability. Nonpositive denominators withheld. Free cash = CFO less nonnegative capital expenditure. Available quarter counts vary. Use xray_signal for retrospective outcomes only. Example:

```sql
SELECT s.period, s.accepted, q.cfo, q.cfo_ytd, q.cash_coverage
FROM submission s JOIN xray_quarter q USING(accession)
WHERE s.cik=712034 ORDER BY s.accepted;
```

Financial DNA uses the 15 illustrative histories selected through observed outcomes and separate debt reviews. It is descriptive and selection biased. The ten document checks also form a small development set for optional local extraction. Run only with an installed local model and verified documents:

```
python xray_lab.py --folder FILINGS --local-model qwen3:8b
```

This calls loopback only and does not download models. Output is untrusted. No independent test set, promotion or automatic edits. No actual model benchmark was run. Review every extracted value separately.
