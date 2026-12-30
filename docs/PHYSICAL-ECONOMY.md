# Physical economy · freight pilot

Open **Intelligence → Physical economy** in Oracle. Switch issuer, fiscal year and trade partner. The year controls the inspection window. The experiment uses completed pairs through the selected year and the SAFER card stays at its dated snapshot. Export study saves the inputs and model comparisons locally. No refresh, inference service, scheduler or brokerage runs on page load.

## What does fleet growth tell us?

For each 2019–24 annual observation, use the change from the preceding fiscal year to estimate consolidated revenue growth in 2020–25 respectively. Score the estimate against the next original 10-K. Measure mean absolute error in percentage points. Flat predicts zero growth. Persistence repeats the last growth rate. Each other rule averages persistence and the year-over-year percentage change of one measure with equal weights. Smaller error is better.

| Issuer | Flat | Persistence | Owned tractors | Capital purchases | Imports from Mexico |
| --- | ---: | ---: | ---: | ---: | ---: |
| Old Dominion | 10.82 | 14.05 | 11.59 | 29.83 | 13.37 |
| J.B. Hunt | 12.18 | 12.45 | 9.89 | 23.18 | 10.79 |

**ABSTAIN.** Six observations per selected surviving issuer, overlapping economic exposures, no untouched holdout. Filings arrive partway into the target year. Trade data can be revised. This is retrospective and cannot establish timely information, causality or excess stock returns. A replacement cycle, change in freight rates, outsourcing or acquisition could separate revenue from fleet growth. Compare pricing, utilization, cargo volume and margins before interpreting a divergence.

## Sources and limits

Reviewed 2026-12-26. The release contains selected factual observations, source URLs, query parameters, acceptance times and hashes. Keep full company documents and downloaded archives private. Public access does not establish blanket redistribution rights. Recheck each provider before reuse outside this research project.

| Source | Use and boundary |
| --- | --- |
| [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | 16 original annual filings for 2018–25. Match submissions, issuer, accession, exact calendar duration and USD Companyfacts. Current extracts can change. Respect SEC fair access. Preserve issuer document rights. Old Dominion reports company tractors. J.B. Hunt measures only its intermodal segment here. Capital purchase tags differ by issuer. |
| [FMCSA](https://data.transportation.gov/Trucking-and-Motorcoaches/Company-Census-File/az4n-8mr2) and [SAFER](https://safer.fmcsa.dot.gov/CompanySnapshot.aspx) | Two manually reviewed snapshots. USDOT 90849 is Old Dominion. USDOT 80806 identifies the operating subsidiary, not all J.B. Hunt entities. A power unit can differ from an owned tractor. Check form age. Do not infer purchases or historical fleet sizes. |
| [Census goods](https://www.census.gov/foreign-trade/balance/c2010.html) | 288 country-months for Mexico, Canada and China. Nominal, unadjusted, millions converted to USD. Revisions possible. No individual shipper or cargo attribution. |
| [USAspending](https://api.usaspending.gov/docs/) | Federal FY2019–25 obligations for contract types A–D and NAICS 4841/4842. October–September fiscal years. Aggregate obligations do not identify issuer revenue, deliveries or cash payments. |

## Reproduction and review

Use Python 3.12+ and set `ORACLE_ARCHIVE` to a private directory outside Git with sufficient space. The UI and tests work without the archive. The raw-byte replay requires the original 24 files. Use a new directory for a fresh pull. Supply the SEC contact locally only if authorized to disclose it to SEC. This shell example assumes a verified mount and user-supplied environment variables.

```sh
python physical.py "${ORACLE_ARCHIVE:?set a private archive directory}/freight/review-01" --contact "$SEC_CONTACT"
python physical.py "${ORACLE_ARCHIVE:?set a private archive directory}/freight/review-01"
python physical.py "${ORACLE_ARCHIVE:?set a private archive directory}/fleet" --census "$AUTHORIZED_CSV" --observed "$OBSERVED_DATE"
```

Refresh uses fixed public endpoints, throttling, redirect refusal and byte limits. After successful extraction, candidate.json is saved before the revision check. A changed input stops promotion even when numbers agree. Compare source digests, schema, values and dates. Review manually curated snapshots and relationships separately. Require a reviewed PR to update evidence/physical.json and its PIN. The original automated panel replay digest is `1eeb702370043151bb07a7ca386b981d940580f7f377e959c73e0f446bab8e60`. It excludes manual fields and the retrieval clock.

For optional FMCSA imports use an authorized Company Census CSV with DOT_NUMBER, LEGAL_NAME, POWER_UNITS, TOTAL_DRIVERS, MCS150_DATE and STATUS_CODE. Observation date is YYYY-MM-DD. The [fleet monitor](FLEET.md) reads fleet.sqlite3 from the local app home. Keep raw files access-controlled. Only approved carrier totals, dates and provenance enter the journal. A repeated or stale form is weak evidence of change. Never backfill an earlier date from a current snapshot.

## Next validation gates

1. Archive successive authorized carrier releases and review identity changes, stale reports and missing carriers. Add failed and acquired peers before generalizing. Keep unresolved OTC prices missing.
2. Test operational divergence against later margins. Require dated, genuinely available vintages for imports, contracts and Kansas crop pressure before predictive use. Review Kansas Frontier Matrix licensing and publication holds separately.
3. Treat [Capital Group’s active equity discussion](https://www.capitalgroup.com/advisor/investments/equities/active-us-equity-outcomes.html) as a hypothesis source. Compare rolling net total returns, downside capture and drawdowns against risk-matched passive alternatives including closed funds, expenses and benchmark definitions. Block performance claims without licensed histories and independent replication.
4. Expand UCC beyond the Colorado pilot only after a separate review. Defer manifests, AIS, remote sensing, job postings and location feeds until access, retention, privacy and historical coverage are documented. No person-level tracking. Local Qwen and Shake & Bake reviews may explain cited facts only after qualification. No model promotion or trading.
