# Event timing • research release 2026-12-27

Open **Event timing**. Change the rule, entry delay, holding sessions and one-way cost. Select a disclosure and reveal the outcome. The export contains the entire research release, including subsequent outcomes. This is an educational replay rather than a blinded holdout.

## What the experiment says

The [exploratory protocol](TIMING-PROTOCOL.md) records the primary settings and coverage amendment. In seven FY24 transport disclosures from February 2025 the mean open-to-open return over 20 sessions was −16.93% at 25 bp on each side. Skipping four declining-cash names returned −9.75%. Skipping the three names with both cash and operating cash flow declining returned −10.73%. Both rules skipped the decline in Avis Budget and the rise in Southwest. Leaving Avis out reduced the advantages from 7.19 and 6.20 points to 2.34 and 1.19 points.

A follow-up control holds exactly as much idle cash and spreads the invested dollars equally over all seven events. It earned −7.26% and −9.67% respectively. Among the 35 possible subsets with the same number of invested slots, 29 and 23 respectively matched or exceeded the rules. These counts include the observed subset. They are descriptive, not p-values. The cash allocation helped during this particular decline. The issuer selections lagged the controls. Keep ABSTAIN.

These are retrospective averages of overlapping event returns, not a self-financing backtest. Equal notional per event. No leverage, interest, tax, compounding across events or market-impact estimate. The deterministic transaction cost is an assumption. A reported regular-session open is not a guaranteed auction fill. The 90 combinations are sensitivity checks. Small samples, sector dependence and retrospective selection preclude statistical or investment claims.

## Boundaries

- The original 11 FY22 reports remain visible without returns. The keyless dated [Market History feed](https://getmarkethistory.com/docs/limits/) offers a rolling two-year window. Do not extrapolate 2025 conclusions to 2023. No paid access was used.
- The FY24 repeat omits Yellow, Proterra and Spirit because their original equity histories had entered bankruptcy before the new decision. American Airlines reported a separate cash line but lacks the study's comparable consolidated cash-and-equivalents input. Eight 82-session archives were checked (656 observations). Seven events qualified. This cohort is conditioned on survival.
- Reuse the separately pinned iRobot and Nikola series for case studies only. The overnight moves to the first eligible open were approximately −36.4% and −52.3%. Never credit those moves to trading on the filings. The iRobot 10-K discusses going concern. Nikola's petition is an outcome, not an early warning. Its remaining listing window cannot support a 20-session trade. No OTC splice.
- Use SEC acceptance in UTC, converted to Eastern time for the reviewed January–March 2023 and 2025 intervals only. The calendar includes the January 9, 2025 closure. Require 30 minutes to a regular 09:30 open, including the cutoff. Pre-open events can enter that day. At or after the bell use the next session. Hold N sessions from that open. A gap is measured from the previous regular close to the first eligible open, and can include unrelated news or an extra session.
- Match the latest preceding Item 2.02 and fourth-quarter exhibit, indexed separately from the 10-K. No claim of first dissemination or that the exact balance was novel. Annual cash and flow use current and prior values in the same filing accession. Subsequent reports are used only for retrospective action checks.
- Use as-traded bars. Check the Q1 filings for splits and the linked issuer records for dividends. No split identified in the tested intervals. Apply normal [ex-date mechanics](https://www.finra.org/rules-guidance/rulebooks/finra-rules/11140) using business-day record dates for small ordinary distributions. Credit the gross receivable when entry precedes the ex date and exit is on or after it. No reinvestment or cost on the receivable. Action assumptions are curated, not a comprehensive exchange corporate action feed.
- [Market History terms §5](https://getmarkethistory.com/docs/terms) permit internal analysis and derived results. Never commit or export the raw archives, headers, or credentials. The release records hashes, provider IDs and limited derived ratios for specific events. Trades and spread observations were not independently verified.

## Reproduce

    python timing.py
    python -m unittest discover -s tests
    python timing.py /archive/annual /archive/capital /archive/timing /private/bars

The default prints the two primary results. The last command checks all evidence against the pin. Use original snapshots. Revised bytes must fail and require independent review. The annual directory contains SYMBOLsub and SYMBOLfacts (AA for AAL). The capital directory contains SYMBOL24 original 10-Ks. The timing directory contains SYMBOL8-KYYYY-MM-DD and its .release exhibit, SYMBOL10-QYYYY-MM-DD, SYMBOL10-KYYYY-MM-DD, and for the two cases SYMBOLsub and SYMBOLaccession. The private directory holds raw JSONL by symbol and SYMBOL.hdr response metadata as JSON. Only x-hours, x-session, x-format, x-feed and x-row-count are required. Preserve the feed and SEC receipts offline on designated data storage. Respect the current feed rate and access terms. The pinned URLs are in the export. Later public downloads may no longer reproduce the source vintages.
