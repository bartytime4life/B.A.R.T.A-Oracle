# Coverage lab • 30C-2B-8 • 27 December 2026

**ABSTAIN** on investment use. [Frozen study design](COVERAGE-PROTOCOL.md). The [original experiment](RECOVERY.md) remains available. Open Coverage lab for the screening waterfall, comparisons, individual filings, AMR identity example and source dictionary. The study is retrospective. Exports include outcomes.

## What limited the earlier study?

Counts are sequential. Each later exclusion depends on earlier ones. CIKs can repeat across years and are filing identifiers, not a count of independent securities.

| Original gate | Reports left | CIKs left | Reports removed |
|---|---:|---:|---:|
| Original SEC first-quarter selection | 9,062 | 2,916 | 0 |
| Reserve FY2014 for outcomes | 6,859 | 2,664 | 2,203 |
| Exclude earlier case studies | 6,834 | 2,657 | 25 |
| Operating cash flow present | 5,645 | 2,353 | 1,189 |
| Negative cash flow | 1,615 | 974 | 4,030 |
| Current long-term debt present | 263 | 183 | 1,352 |
| Positive current portion | 248 | 174 | 15 |
| Proceeds disclosed and nonnegative | 79 | 59 | 169 |
| Principal repayments disclosed | 60 | 45 | 19 |
| Positive repayments | 56 | 42 | 4 |
| First qualifying filing per entity | 42 | 42 | 14 |

The largest exclusion is economic eligibility. Recovered evidence cannot make positive cash flow negative. The highest-priority missing field is current long-term debt. Under C, 3,030 of 3,437 negative cash-flow reports lack it. In those 3,030, 90 have a combined debt and lease concept, 70 have broader current debt, 93 have short-term borrowing, 46 have total long-term debt and 173 have noncurrent debt. These overlap and none individually establishes the required current component. Do not sum them. Inspect maturity notes first, then gross issuance and principal payments. No claim that 3,030 cases can be recovered.

## Expanded tests

| Study | Eligible annual reports | First qualifying CIKs | Observed outcomes | Positive | Unmatched or missing |
|---|---:|---:|---:|---:|---:|
| A · earlier study | 9,062 | 42 | 34 | 13 | 8 |
| B · add filing quarters | 10,574 | 50 | 42 | 14 | 8 |
| C · all fiscal ends, unchanged tags | 15,298 | 67 | 56 | 24 | 11 |
| D · continuing operations sensitivity | 15,298 | 74 | 69 | 30 | 5 |

C adds 25 CIKs and a net 22 measured outcomes. The first eligible date can move earlier. This is not a paired set of 22 new independent cases. D is a different definition. It may miss discontinued operations.

| Design | Development covered | Below | Temporal check covered | Below |
|---|---:|---:|---:|---:|
| A | 8/21 | 4/9 | 0/1 | 1/3 |
| B | 8/26 | 5/12 | 0/1 | 1/3 |
| C | 12/32 | 5/14 | 4/5 | 3/5 |
| D | 14/36 | 7/16 | 5/10 | 4/7 |

Covered means gross long-term borrowing at least equal to repayments. Numerators count positive cash flow in a unique following period 350 to 380 days later. Neither verified refinancing nor investment performance can be inferred. The apparent direction changes with coverage. Among C CIKs outside A, the temporal check had 4/4 versus 2/2. No design met the 30-observed-per-arm threshold across both periods. The dashboard includes 95% Wilson intervals and missing-outcome extremes. No optimized model, significance or causal claim.

## Identity and missing evidence

The archive contains 70,769 submission records, 5,361 distinct primary CIKs, 15,304 originals on Form 10-K, 50,889 original 10-Qs and 4,576 amendments. Quarterly and amended filings are metadata only. Six duplicate original annual records were excluded from B–D. The remaining annual population spans 4,754 CIKs. 733 CIKs carry multiple reported name strings. An alias range describes observations only, never legal ownership or listing dates.

- [AMR in FY2013](https://www.sec.gov/Archives/edgar/data/6201/000000620114000004/aagaa10k-20131231.htm) and [AAG in FY2014](https://www.sec.gov/Archives/edgar/data/6201/000119312515061145/d829913d10k.htm) share CIK 6201. Old common was canceled. The approximate initial and additional distributions through December 2014 total 0.7441 successor shares per qualifying original share. Do not splice prices or infer a final dollar recovery.
- [HD Supply's 2014 submission](https://www.sec.gov/Archives/edgar/data/1465264/000104746914002899/0001047469-14-002899-index.htm) shows the danger of automatic joins. SEC 2014q1 sub.txt accession 0001047469-14-002899 has primary CIK 1573097 and lists 1465264 among co-registrants. Leave the old issuer unmatched pending separate statements.
- [eFleets disclosed operating uncertainty](https://www.sec.gov/Archives/edgar/data/1443157/000114420415020303/v406156_8k.htm) after an asset transaction. This does not prove a final shareholder loss. Aptalis remains unresolved. Hughes and Furiex were acquired, as documented in Recovery lab. These five lack a matched subsequent annual period in D.
- Original facts and later corrections remain separate. Missing fields never become zeros. Three annual submissions have withheld ambiguous or unusable values. 26 show unequal assets and reported counterpart totals. These are audit leads, not fraud findings.

## Source decisions

[SEC financial statement archives](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets) provide public issuer facts and metadata. They were reprocessed in 2024 and should not certify historical intraday availability. Use original filings for timing and footnotes. Only derived facts and references are committed, not filing text, exhibits or raw archives. [OpenFIGI](https://www.openfigi.com/about/benefits) is a candidate for instrument identifiers. It does not replace dated evidence of security continuity. No mapping has been inferred. No new daily price source was admitted. See [prior price controls](US-HISTORY.md). Until dated security chains, actionable prices, distributions, delisting proceeds and execution costs are verified, counterfactual returns remain withheld.

## Local warehouse

Use Python 3.12+ and a verified data drive. No new runtime packages or GPU. The public repo carries the small pinned result, not the complete database. SQLite v6 preserves v5 tables and adds submission, issuer_aliases, dictionary, reported_usd, security_event, archive_package and coverage_signal. Each reported fact links through the accession to period, source package and acceptance. The 19-concept mapping records units as USD and quarter count as duration or instant. Annual numeric rows include withheld conflicts. No assumption of available credit from cash. Full data build streams the ZIPs rather than unzipping to disk.

For opt-in acquisition set SEC_CONTACT locally to an accurate contact email or organization and email. Follow [SEC fair access](https://www.sec.gov/about/developer-resources). Set `ORACLE_ARCHIVE` to a private directory with enough space and create the destination folders before running this Linux example.

```sh
sh build-coverage.sh "${ORACLE_ARCHIVE:?set a private archive directory}/sec" "${ORACLE_ARCHIVE:?set a private archive directory}/research-v6.sqlite" --fetch
```

On Windows substitute the actual data drive for X:

```powershell
.\Build-Coverage.ps1 -Archive X:\Oracle\sec -Destination X:\Oracle\research-v6.sqlite -Fetch
```

Without the fetch switch both commands use existing files. The downloader waits at least one second between requests, skips verified packages and stops on changed bytes. Review incomplete .partial files before retrying. Recovery is at file boundaries. No automatic refresh, deletion, scheduling, paid access or post-2015 fetches. Required files are 2011q1.zip through 2015q4.zip and the two original SEC submissions 0000006201-14-000004.txt and 0001193125-15-061145.txt. The 20 ZIPs alone are 1,601,147,832 bytes. Allow additional space for originals, backups and partial files.

Run `python coverage_lab.py --archive DIRECTORY` for offline source verification. Add `--create NEW.sqlite` for a new database. Run `python coverage_check.py NEW.sqlite` for independent SQL replication. For a backup copy the closed file to separate storage and run the checker against a restored copy. The temporary restore test is not a test of the owner's physical backup drive.

Local rebuild and validation took 152 seconds. Database size was 31,375,360 bytes. The median of 500 local CIK lookups was 0.05 ms with 0.25 ms at the 95th percentile. Environment-specific, no workstation projections. Independent SQL reproduced B, C and D from normalized facts. It does not independently validate the source taxonomy. Run `python -W error -m unittest discover -s tests`, `node --test tests/*.cjs` and optional Playwright tests/ui_smoke.py.
