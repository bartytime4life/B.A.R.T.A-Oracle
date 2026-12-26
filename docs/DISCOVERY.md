# Financial Data Discovery Engine

Open **Data discovery** on the local server or in the single-file reader. Select a ticker and snapshot. Charts show observed four-pillar scores up to the chosen date. A missing month stays missing. The review tables use hindsight, so keep them outside historical signals. Export saves the selected history and its supporting audit. No score, report or catalog entry feeds strategy returns, the paper ledger or order entry.

## Reproduce the audit

Run from the repository root with Python 3.11 or newer. Output filenames must be new. Store private inputs and receipts on the designated data volume.

```sh
python discovery.py --verify
python discovery.py --inspect candidate.csv --out audit.json
python discovery.py --search "equity scores" --out leads.json
```

Only search transmits keywords, to the public Hugging Face and GitHub APIs. Use public terms only. Each catalog contributes up to 20 results. No credentials, external code execution, redirected downloads, background work or automated promotion. An unavailable catalog is reported separately. INVESTIGATE means a recognized license label and a recent catalog update within 365 days, with no reported restriction. HOLD covers the other cases. Neither result verifies redistribution rights, financial accuracy or observation freshness. GitHub license fields concern software. Review dataset terms independently.

Local inspection reads UTF-8 CSV up to 8 MiB. It checks recognized date and identifier columns, duplicate pairs, missing cells and filing dates later than the observation day. Null late counts mean comparison unavailable. Column presence cannot establish provenance. Unrecognized bytes remain quarantined. The report SHA-256 covers sorted compact ASCII JSON of the report, excluding receipt time. It detects changes against a trusted reference and does not authenticate the author. The dashboard displays imported receipts as untrusted text.

## Pinned release reviewed December 26, 2026

EquitAI Research (2026). *Coarse Two-Stage Fundamental Ranking Outperforms Continuous Scoring and Standalone Rolling ML in U.S. Equities (2014–2026)*. Working paper, publisher DOI [10.5281/zenodo.24654613](https://doi.org/10.5281/zenodo.24654613).

The [original archive](https://github.com/equitai/point-in-time-quant-benchmark/tree/main/data) and [license notice](../evidence/equitai/DATA_LICENSE.md) are included unchanged. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) applies to the sample scores. No vendor prices, financial statements, returns or delisting proceeds are licensed by this notice. Oracle decompresses the data and adds separate audit summaries and views. Preserve attribution and identify further modifications.

The decompressed CSV matched the [Hugging Face release](https://huggingface.co/datasets/equitai/point-in-time-us-equity-fundamental-scores/tree/d2d6df5614a58ee21b69bf83085ab2f1367f82db) byte for byte. These are two distributions by one publisher. SHA-256 is `bff7723cee70ebf2f4032b818bb5f133826fb62efcd16468f366b53eb136628f`. The build checks archive, notice, CSV and review fingerprints. Counted 68,420 records, 1,234 ticker strings and 72 monthly snapshots from January 2018 through December 2023. No duplicate monthly ticker keys or missing cells. Integer composites equal 2.5 times the sum of V, G, Q and S rounded half up. Income is separate. Continuous scores were range checked only.

## Why returns remain blocked

The publisher discloses as-restated accounting figures. No row-level accession, first-release vintage, stable security identifier or trading timestamp is provided. The [review file](../evidence/equitai/reviews.json) links eight SEC filing records and five exit cases to primary documents. Filing date, acceptance and period end are separate. The SEC accepted Apple's 2023 annual filing November 2 and dated it November 3. It cannot support a November 1 decision. No specific filing is attributed to any score.

285 tickers disappear before the final snapshot. Index changes and ticker changes are possible. First Republic has an observation on the receivership date. Its suspension announcement came the next day. The NYSE and Nasdaq notices reviewed here leave effective removal dates unresolved for FRC and SBNY. SIVB, TWTR and BBBY have notice dates for removal, without verified terminal proceeds in this release. Never impute zero, last price or automatic cash recovery.

Require date-valid security mappings, first-reported filings with publication lags, membership and market calendars, licensed prices and corporate actions, independently verified delisting outcomes and recovery timing before any return experiment. The audit does not establish a survivorship-free universe or validate the publisher's performance claims.
