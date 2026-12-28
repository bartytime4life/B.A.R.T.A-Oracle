# Bankruptcy evidence

**ABSTAIN.** Of the 1,574 companies in the main study, 405 have no known outcome. This register shows which of them have a recorded bankruptcy petition. It is hindsight. It is not a label, feature, score, return or trading input.

A petition does not reveal the sign of operating cash flow in the next fiscal first quarter, so every case stays unknown. The study totals remain 253 positive, 916 nonpositive and 405 unknown.

## What is recorded

| Group | Cases |
|---|---:|
| New in this register | 12 |
| Already recorded, linked from the [Ghost registry](GHOST.md) | 7 |
| Already recorded, linked from the [Statement lab](STATEMENT16.md) | 1 |
| Petition after signal | 16 |
| Already in bankruptcy at signal | 4 |

Open **Financial ghost registry** and choose **Bankruptcy evidence** in the Workspace menu. The local app and the offline preview show the same records.

`evidence/bankruptcy.json` holds derived facts and links for the 12 new cases. `bankruptcy.py` checks the file against a pinned SHA-256 hash, confirms that each company is among the 405, and works out the timing from the study signal. The eight earlier cases are read from their existing records, not copied.

## How to read the dates

- **Signal** is the date the SEC accepted the filing that placed the company in the study.
- **Petition** is the date the bankruptcy case began.
- **Made public** is the SEC filing date of the linked report. Any use that respects time must start here, not at the petition date. Freedom Environmental Services reported its petition 46 days later.

## Review

Each of the 12 filings was read on SEC.gov, and each names the study company itself as a debtor. An empty `caseNumbers` list means the filing gives none. A `voluntary` value of `null` means that the filing does not say, or that authority to file was disputed. SEC filing dates come from the two datasets below. The original files were not downloaded, so the register stores links and accession numbers but no source document hashes.

Two public datasets supplied leads and a cross-check. Neither replaces the SEC filing.

- [US Bankruptcy Dataset](https://github.com/NathanZane/us-bankruptcy-dataset), CC0 1.0. Lists all 12 new cases.
- [Bankruptcy filings by Canli Capital](https://github.com/arhancanli/canlicapital/tree/main/public/datasets/bankruptcy-filings), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Also lists all 12. Facts were selected and restated here.

Both datasets include 2016 and later. Those years stay sealed and none of their records are used.

## Limits

- The search covered petitions from one year before the signal to 540 days after it. Companies outside that window, or missing from both datasets, are not shown. Absence here does not mean that a company avoided bankruptcy.
- Counts are not a failure rate, and a petition does not establish what shareholders received.

## Corrections

| Company | Recorded | Corrected | Made | Source |
|---|---|---|---|---|
| K-V Pharmaceutical | 2012-08-06 | 2012-08-04 | 2026-12-28 | [8-K](https://www.sec.gov/Archives/edgar/data/57055/000143774912007870/kvpharm_8k-080412.htm) |

`ghost-events.json` keeps the original date. Its hash is part of the v13 receipt, which the v14 receipt and existing local databases also check, so an edit there would break them. The correction is stored in `bankruptcy.json` and applied when the page is built. It must match the original value, or loading fails. The filing cited in the earlier record mentions August 6 only as the date of a previous 8-K. The timing group, labels and scores do not change.
