# Security history and original filings

Open **Data discovery → Security history**. This panel has its own end-of-day cutoff in US Eastern time. The adjacent EquitAI explorer and retrospective review use separate dates. The export contains the full evidence inventory and must never be treated as a historical feature table. For a filtered result use the command below. All operations are offline.

```sh
python vintages.py --issue 0001418091-common --as-of 2022-10-28 --shares 3
python vintages.py --issue 0000886158-common --as-of 2023-09-28
python vintages.py --issue 0000886158-common --as-of 2023-09-29
python vintages.py --issue 0000320193-common --as-of 2023-11-03 --archive "${ORACLE_ARCHIVE:?set a private archive directory}/us/2026-12-26" --through 2026-12-24
```

The last command uses the private raw directory from [US history](US-HISTORY.md). In the browser load the corresponding generated JSON in Equity history first. Archive output is operator-supplied and untrusted. Source hashes are receipts, not signatures. The raw-folder CLI rebuilds and checks the calendar and actions. The browser additionally checks the issue against the expected symbol. Both use exact session matches. No weekend carry or adjusted close.

## Rights and limits reviewed December 26, 2026

- [SEC reuse guidance](https://www.sec.gov/files/about/webmaster-faq.htm) covers EDGAR public filing content. The [inventory](../evidence/vintages.json) contains selected facts and links. SEC filings supply twelve isolated historical price observations here. Prices enter this panel on publication, even if the measured session was months earlier.
- [OpenFIGI](https://www.openfigi.com/about/benefits) allows use and distribution of identifiers. Reviewed US composites for [Apple](https://www.openfigi.com/id/BBG000B9XSK7), [Microsoft](https://www.openfigi.com/id/BBG000BPH459), [Amazon](https://www.openfigi.com/id/BBG000BVPV84), [Tesla](https://www.openfigi.com/id/BBG000N9MNX3) and [original Bed Bath & Beyond](https://www.openfigi.com/id/BBG000CSZKG4). A US composite groups US venues. CIK identifies the filing entity. Oracle's twelve local keys refer only to these reviewed common issues. Never infer a successor mapping from ticker or CIK. TWTR and SIVB external FIGIs remain unresolved. The mapping is retrospective.
- The optional public EODHD examples are for [private personal research](https://eodhd.com/help/personal-use). No daily feed or provider files are redistributed. A validated local sample covered 3,013 sessions each for AAPL, MSFT, AMZN and TSLA, January 2, 2015 through December 24, 2026. This current-vintage survivor sample cannot support universe selection. The four daily histories do not cover the two exits.

## Reproduction and rejection rules

Obtain the eight original inline XBRL documents using the exact primary URLs in the inventory. Save the unchanged bytes as the accession with hyphens plus `.htm` in a separate folder. Respect [SEC fair access](https://www.sec.gov/about/developer-resources). Run `python vintages.py --verify-originals /path/to/folder`. Verification compares hashes before parsing, matches consolidated instant contexts by CIK and period, applies USD scales and compares the extracted totals. Only the eight reviewed filings are supported. Preserve any revision separately for fresh review.

Eight original 10-K and 10-Q documents yielded eight asset totals and seven liability totals. Amazon's missing standard liability tag remains unavailable. Each was checked against [Company Facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) for the same accession, period, filing date, USD unit, concept and value. This is a second representation of the same filing. The cutoff uses the later of acceptance day and filing day. These observations are too sparse for a continuous fundamentals backtest.

[Twitter's proxy](https://www.sec.gov/Archives/edgar/data/1418091/000119312522202163/d283119ddefm14a.htm) supplies two NYSE closes. Its [NYSE notice](https://www.sec.gov/Archives/edgar/data/876661/000087666122000890/ruleprovisionnotice.htm) supports $54.20 gross per eligible common share effective October 27, available October 28, 2022. A personal payment date and net withholding are unknown.

[Bed Bath & Beyond's prospectus](https://www.sec.gov/Archives/edgar/data/886158/000119312523084693/d468823d424b5.htm) supplies a March 27, 2023 Nasdaq last sale. The [September 29 cancellation](https://www.sec.gov/Archives/edgar/data/886158/000119312523247428/d579010d8k.htm) supports zero common equity recovery. The earlier suspension and removal do not establish zero. No settlement posting, automatic EquitAI join, ranking, trading or new brokerage access.

## Expanded exit review

Eight gross outcomes are now pinned. Use Security history to inspect the individual issues or expand All reviewed exits. Dates below are the corporate event and the SEC filing date. Neither establishes the exchange removal date, last tradable session or payment in an account.

| Original common shares | Effective | Filed | Gross USD per eligible share |
|---|---|---|---:|
| [Tiffany](https://www.sec.gov/Archives/edgar/data/98246/000119312521004213/d301758d8k.htm) | 2021-01-07 | 2021-01-07 | 131.50 |
| [J.C. Penney](https://www.sec.gov/Archives/edgar/data/1166126/000119312521023867/d123081d8k.htm) | 2021-01-30 | 2021-02-01 | 0 |
| [Chesapeake pre-emergence](https://www.sec.gov/Archives/edgar/data/895126/000089512621000033/chk-20210209.htm) | 2021-02-09 | 2021-02-09 | 0 |
| [Cerner](https://www.sec.gov/Archives/edgar/data/804753/000119312522169841/d223229d8k.htm) | 2022-06-08 | 2022-06-08 | 95.00 |
| [Activision Blizzard](https://www.sec.gov/Archives/edgar/data/718877/000110465923108985/tm2328253d1_8k.htm) | 2023-10-13 | 2023-10-13 | 95.00 |
| [SVB Financial Group](https://www.sec.gov/Archives/edgar/data/719739/000119312524254186/d904756d8k.htm) | 2024-11-07 | 2024-11-08 | 0 |

Run `python vintages.py --issue 0001166126-common-legacy --as-of 2021-01-30` and compare February 1. The event is unavailable until the filing date. These legacy keys identify the original issue only. No external FIGI has been assigned in this registry for the five additions. A later listing with the same ticker or CIK must be reviewed separately.

The browser blocks single-stock imports claiming an exit without independently reviewed terms and session boundaries. Only the documented Twitter example currently has both. Known legacy symbols without resolved sessions and selected aliases are blocked even if the import omits the exit. This limited list cannot detect every unreported exit. Imported prices remain operator supplied.

## Retrospective cohort audit

For each of the 72 EquitAI snapshots, keep all starting ticker strings. Partition them by presence at the final snapshot. Separately count any absence followed by reappearance. Reappearance may reflect ticker reuse. These diagnostic counts must never be used to choose securities. January 2018 has 912 names including 226 absent in December 2023. Membership, recovery and price coverage remain incomplete. Ranking stays denied. No new full price paths are supplied.

## Historical price evidence

Select Data discovery → Security history, set the cutoff to November 8, 2024 and open Historical price evidence. The panel contains 12 observations across eight original issues. The nine additions cover Cerner (three Nasdaq closes), Tiffany (two NYSE closes), Activision Blizzard (one year-end close), J.C. Penney (one issuance priced at the close per Form 4 footnote 2), SVB Financial Group (one closing value reported by Citi) and the former Chesapeake common shares.

The Chesapeake report gives $568 for February 1, 2019 after retrospective adjustment for the April 14, 2020 one-for-200 reverse split. The derived pre-split equivalent is $2.84. The inventory preserves both values and the conversion factor. Do not apply a second adjustment. The Citi observation refers to SIVB common shares, not the structured note's price. The underlying observations are distinct from merger consideration, terminal proceeds and last trading dates.

Each price row links to the EDGAR source. The filing date limits visibility in the historical view. The complete export contains retrospective information. For the nine new observations and the SVB outcome, save the seven original SEC documents in the inventory's documents list using their exact file names. Run `python vintages.py --verify-sources /path/to/folder` to check sizes and SHA-256 hashes offline. This compares original bytes only. Values were reviewed against the documents manually. The separate --verify-originals command concerns the eight balance sheet filings.

SVB Financial Group's common interests received no distribution under the confirmed plan. The [filing index](https://www.sec.gov/Archives/edgar/data/719739/000119312524254186/0001193125-24-254186-index.htm) establishes November 8 availability. Use `python vintages.py --issue 0000719739-common --as-of 2024-11-07` and compare November 8. Neither the bank closure nor the suspension determines this amount.

[FDIC receivership distributions](https://closedbanks.fdic.gov/dividends/) require claimant-specific evidence. First Republic (10543) and Signature Bank (10540) remain unresolved. No creditor amount or absence of a payment record is treated as shareholder recovery. Complete daily histories, all cash flows and contemporaneous membership remain missing. The price table is excluded from return simulations.

## Daily close windows

Open Data discovery → Daily closes. The separate retrospective panel does not follow the score or security history date picker. It uses original issues and source-specific publication dates. All fields are for research only. Exports include the full selected window.

| Original issue | Sessions | Direct close source | Reported terms per eligible original share |
|---|---:|---|---|
| 0001279363-WCG | 10 | [WellCare Table 1](https://www.sec.gov/divisions/enforce/claims/docs/wellcare-distribution-plan-072721.pdf#page=32), October 25 to November 7, 2007 | [$120 and 3.38 Centene shares](https://www.sec.gov/Archives/edgar/data/1071739/000114036120004084/ex99_1.htm) |
| 0000872821-WL | 62 | [Wilmington Trust lookback](https://www.sec.gov/divisions/enforce/claims/docs/34-89758-plan-of-distribution.pdf#page=18), November 1, 2010 to January 28, 2011 | [0.051372 M&T shares subject to allocation](https://www.sec.gov/Archives/edgar/data/36270/000120919111031016/doc3.xml), with a [corrected filing date](#correction-made-january-1-2027) |
| 0000023082-CSC | 61 | [Computer Sciences proposed plan](https://www.sec.gov/files/litigation/admin/2017/34-80233-dp.pdf#page=27), December 27, 2011 to March 23, 2012 | [One DXC share](https://www.sec.gov/Archives/edgar/data/1688568/000119312517223154/d379244ds4a.htm) |

These tables are numeric observations extracted from Commission distribution plans under the [SEC public reuse policy](https://www.sec.gov/about/webmaster-frequently-asked-questions). No external vendor database is included. The plans postdate every observation. No execution, daily total returns, successor valuation, fractions, tax assumption or account credit is modeled. The windows are selected around enforcement events and end before the mergers. Do not use this sample for investment inference.

The [manifest](../evidence/daily-windows.json) stores date, closing cents and cumulative average cents per row. Every expected weekday except the six stated market closures must appear exactly once. Recalculated running means must match to half a cent. This tests extraction consistency, not independent market accuracy. Prices and merger information become visible separately in the CLI using the selected source dates.

```sh
python daily_windows.py --issue 0000872821-WL --as-of 2020-09-03
python daily_windows.py --verify /path/to/originals
```

### Correction made January 1, 2027

| Company | Recorded | Corrected | Source |
|---|---|---|---|
| Wilmington Trust, filing date of the merger terms | 2011-05-25 | 2011-05-19 | [M&T 8-K](https://www.sec.gov/Archives/edgar/data/36270/000095012311052112/l42734e8vk.htm), [index](https://www.sec.gov/Archives/edgar/data/36270/000095012311052112/0000950123-11-052112-index.htm) |

The first record cited a director's ownership report of May 25. M&T's own report of the completed merger came six days earlier and gives the same ratio, plus cash for fractions of a share. A reader pointed this out in [#109](https://github.com/bartytime4life/B.A.R.T.A-Oracle/issues/109). The manifest keeps the original date, and `daily_windows.py` applies the correction when it reads the file. It must match the original value, or loading fails. Prices, averages and the merger's effective date do not change.

For optional offline reproduction, save the three unmodified SEC PDFs as well.pdf, wlt.pdf and dp1.pdf respectively. Verification checks the pinned hashes before using Poppler pdftotext with layout preservation. No Poppler dependency for the dashboard or normal CLI.

[Clovis Oncology Table A](https://www.sec.gov/divisions/enforce/claims/docs/clovis-approved-distribution-plan-051921.pdf#page=30) supplies 61 cumulative averages. The separate audit models whole-cent closes and rounding to the nearest cent. On session n, the deviation of the difference between rounded cumulative sums from the actual close can be at most (n − 0.5) cents. Integer bounds therefore allow n minus one cents on either side. No average or inferred close enters a daily price window. The [July 2023 filing](https://www.sec.gov/Archives/edgar/data/1466301/000119312523185076/d514612d8k.htm) states no distribution at that time. No final payout inferred. First Republic and Signature Bank also remain unresolved.

## Final listed sessions · reviewed December 26, 2026

[Market History data license](https://getmarkethistory.com/docs/terms) permits internal storage and analysis. Do not redistribute the bars. The repository ships only hashes, session counts, dates, peak-to-trough closing drawdowns and links to exit evidence in terminal.py. The [US stocks API](https://getmarkethistory.com/data/stocks/us/) has a rolling free window. Download before January 2027 if possible. No account, paid fallback or background traffic.

From the repository run the following once, replacing the example path with a new private directory on the data drive. Keep the original bytes in private backups. Allow about two minutes. Requests are sequential with a 31 second pause. A provider error stops the batch. Completed files remain in place. Use a new directory for any retry after the provider's cooldown.

    python terminal.py --download "${ORACLE_ARCHIVE:?set a private archive directory}/exits-2025"
    python terminal.py --verify "${ORACLE_ARCHIVE:?set a private archive directory}/exits-2025"

Open Data discovery → Final listed sessions. Select one original JSONL. SHA-256 must match a reviewed file exactly. Changed or truncated releases need a fresh review. Clearing the chart discards its in-memory series. Set ORACLE_TERMINAL to one verified path to include the chart in browser smoke tests.

Two downloads matched byte for byte for each issue. All series start Jan 2, 2025. From each suspension date, step back to the preceding session using the US calendar including the Jan 9 closure. Require one regular consolidated daily bar for every session in order, New York midnight timestamp, consistent provider ID and alias, positive trade count and volume, valid OHLC and no gap markers. A matched hash establishes reproducibility within one provider, not independent confirmation of every price. Provider IDs are scoped to these windows. IRBTQ and NKLAQ are retrospective provider aliases for requests under IRBT and NKLA. Do not assign those aliases to historical orders.

| Original issue | Sessions | Last listed observation | Treatment per eligible common share |
|---|---:|---|---|
| IRBT | 243 | Dec 19 | No recovery under plan. Reorganized shares are separate. |
| NKLA | 36 | Feb 25 | [FINRA](https://www.finra.org/sites/default/files/2025-12/UPC-125-2025-NKLAQ.pdf) confirms no equity distribution. [OCC](https://infomemo.theocc.com/infomemos?number=58050) references a different date. No settlement timestamp assigned. |
| X | 114 | Jun 17 | USD 55 gross cash |
| HES | 134 | Jul 17 | 1.025 CVX shares. No fractional cash estimate. |

Retrospective research only. No hypothetical bars during suspension, subsequent OTC history, verified broker receipts, dividend adjustments, new strategy inputs or ranking authority. Outcomes must never be projected backward to the last close. The earlier unresolved FRC, SBNY and Clovis cases stay open. The four cases are deliberately selected by outcome and cannot validate a strategy.

## Earlier and OTC observations · December 26, 2026

The [SEC archive](https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data) supplies prior-day prices on settlement failure records. [Data.gov](https://catalog.data.gov/dataset/fails-to-deliver-data) points to [government copyright guidance](https://www.usa.gov/government-copyright). This release uses selected numerical facts for research. No vendor files, CUSIP directory, protected descriptions or implied blanket license for third-party content. Market History remains separate under its internal-use terms.

82 half-month files from September 2022 through January 2026 yielded 2,299 reviewed settlement balances across 14 symbol windows. The published sample stores the settlement date, prior close in integer cents or null, outstanding failed quantity and source file suffix. 2,100 price fields passed, including 1,685 before Dec 26, 2024. 502 OTC prices are a subset of the 2,100. Never add these to overlapping bars or infer zero from absence. SEC files are released with a lag. Publication vintages are unavailable here. This sample must stay outside point-in-time simulations.

| OTC symbol and transition evidence | Prices | Withheld |
|---|---:|---:|
| [IRBTQ](https://infomemo.theocc.com/infomemos?number=57986) | 19 | 0 |
| [NKLAQ](https://infomemo.theocc.com/infomemos?number=56113) | 109 | 26 |
| [FRCB](https://infomemo.theocc.com/infomemos?number=52352) | 232 | 172 |
| [CLVSQ](https://infomemo.theocc.com/infomemos?number=51627) | 40 | 1 |
| [BBBYQ](https://infomemo.theocc.com/infomemos?number=52354) | 102 | 0 |

The OTC window begins at the documented transition after exchange suspension. Formal removal can follow later. Match symbol and issue fingerprint, then apply date limits. No post-cancellation observations, new BBBY, unverified SBNY OTC mapping or [pre-split NKLA](https://www.sec.gov/Archives/edgar/data/1731289/000173128924000221/nkla-20240630.htm). Stop NKLAQ before the earliest disputed effective date. The previous US exchange session is an inferred reference date. Omit Jan 9–10, 2025 settlement records due to the exchange closure. Withhold absent prices and values at or below a cent. A balance is cumulative outstanding fails, never evidence of trading volume, misconduct, fill availability or final proceeds.

### Reproduction

Use private storage outside the repository. Fetching is optional and sends the supplied contact in the SEC user agent. The first command requests missing files sequentially, stops on errors or revisions, and reuses matching files. Without --download all verification runs offline.

    python settlements.py "${ORACLE_ARCHIVE:?set a private archive directory}/sec-fails" --download "Your Name your-email@example.org"
    python settlements.py "${ORACLE_ARCHIVE:?set a private archive directory}/sec-fails" --compare "${ORACLE_ARCHIVE:?set a private archive directory}/exits-2025"
    python terminal.py --earlier --download "${ORACLE_ARCHIVE:?set a private archive directory}/bridge"
    python terminal.py --earlier --verify "${ORACLE_ARCHIVE:?set a private archive directory}/bridge"

The final two commands use a separate Market History directory. The free window rolls forward and may no longer cover Dec 26, 2024. Preserve originals. Six sessions per issue include four additional December dates and two January overlap dates. The eight overlapping records matched the prior downloads byte for byte after splitting lines. Count 543 unique listed bars across the four cases. The preview accepts either archive file individually.

Cross-source audit using decimal prices, threshold strictly greater than one cent. IRBT 20/153, NKLA 3/34, X 30/58 and HES 23/33 differed. No override or interpolation. Timing, price conventions and reporting differences need further investigation.

### Remaining recovery review

- [First Republic, FDIC fund 10543](https://www.fdic.gov/bank-failures/10543-first-republic-bank-san-francisco-ca-annual.pdf), Dec 31, 2025 unaudited net equity negative USD 16,145,307,386.
- [Signature, FDIC fund 10540](https://www.fdic.gov/system/files/2024-08/10540-6-30-2024-balance-sheet.pdf), Jun 30, 2024 unaudited deficit USD 555,075,532.
- Neither dated deficit proves the final amount paid per share. Require shareholder-specific distribution or final receivership evidence. [FDIC claims](https://closedbanks.fdic.gov/dividends/) remain separate.
- [Clovis effective filing](https://www.sec.gov/Archives/edgar/data/1466301/000119312523185076/d514612d8k.htm) confirms cancellation and no immediate distribution. The trustee could issue contingent rights for April 18, 2023 holders if residual value exceeded USD 250,000 after all claims were paid. Issuance, final proceeds and dates remain unverified. No recovery posted.

## OTC coverage and closing conventions · December 26, 2026

This update supersedes the sample counts above. The same 82 government archives reproduce 2,371 balances and 2,172 retained prices. Of these, 574 are OTC observations, 1,709 precede Dec 26, 2024 and some meet both conditions. Coverage is measured on the project's US exchange calendar as a proxy, within each bounded review period. Last possible reference date is Jan 29, 2026 because the last settlement in scope is Jan 30. A run ends at every absent or withheld price. No forward fills, OTC trade confirmations, volume estimates, executable quotes, interpolations or new strategy permissions.

| Issue | Priced / expected | Longest run | Reference dates |
|---|---:|---:|---|
| BBBYQ | 102 / 103 | 85 | May 30 – Sep 28, 2023 |
| FRCB | 232 / 688 | 67 | May 3 – Aug 8, 2023 |
| SAVEQ | 72 / 75 | 33 | Jan 23 – Mar 11, 2025 |
| CLVSQ | 40 / 135 | 14 | Dec 21, 2022 – Jan 11, 2023 |
| NKLAQ | 109 / 201 | 13 | Jul 15 – 31, 2025 |
| IRBTQ | 19 / 21 | 11 | Dec 22, 2025 – Jan 7, 2026 |

[OCC 55567](https://infomemo.theocc.com/infomemos?number=55567) and [Spirit's filing](https://www.sec.gov/Archives/edgar/data/1498710/000149871025000030/save-20250331.htm) establish the transition to SAVEQ and cancellation of former common. [Plan terms](https://www.sec.gov/Archives/edgar/data/1498710/000095010324016405/dp220813_8k.htm) specify no distribution on that interest. The window excludes March 12 emergence and later balances. Dec 12 and Jan 22 lack a price observation and Jan 8 is excluded due to the settlement calendar exception. No successor join. The three unresolved cases above retain unknown terminal values.

### Listed comparison

[Market History](https://getmarkethistory.com/docs/auction-close) defines the bar close as the end of the last regular minute. It reports the listing market auction separately. [SEC](https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data) describes a prior close and cautions about disagreement. No assumption that SEC used the auction. The separate auction service required authorization, so no additional charges or key enrollment. Run the --compare command above to reproduce evidence/comparison.json. The audit stores aggregate counts and dates only. Absolute delta in cents uses exact decimals.

- 49 equal, 67 nonzero through 0.5 cents, 86 over 0.5 through 1 cent, 76 over 1 cent.
- Differences within half a cent are compatible with rounding. Compatibility cannot identify the originating print.
- Only compare matching price definitions for performance. Retain each source separately. An independent same-session official closing print with license and issue evidence is required before identifying a definitive discrepancy cause.

[Stock Analysis](https://stockanalysis.com/terms-of-use/) excludes automated collection. Publicly visible quotes were not imported to fill gaps. The prior SEC fact and private Market History boundaries apply. No source is approved as a complete life-of-security OTC feed.

## December 26 close review and added OTC histories

This revision supersedes earlier counts. The same 82 SEC archives reproduce 2,955 balances, 2,738 usable prices, 2,275 before Dec 26, 2024 and 1,140 OTC references across twelve windows. Categories overlap. [SEC methodology](https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data) and [federal dataset entry](https://catalog.data.gov/dataset/fails-to-deliver-data) apply. No continuous lifetime coverage is implied. The longest additional window spans 35 consecutive reference sessions. No reorganization joins, inferred fills, price corrections, payout postings or strategy access.

| OTC transition | Prices / expected | Longest run | Legacy equity evidence |
|---|---:|---:|---|
| [Revlon](https://infomemo.theocc.com/infomemos?number=51222) | 104 / 131 | 19 | [No distribution to public equity](https://www.finra.org/sites/default/files/2023-05/UPC-16-2023-%20REVRQ.pdf) |
| [Party City](https://infomemo.theocc.com/infomemos?number=51793) | 66 / 166 | 15 | [Old interests cancelled without distribution](https://www.finra.org/sites/default/files/2023-10/UPC-46-2023-PRTYQ.pdf) |
| [Proterra](https://infomemo.theocc.com/infomemos?number=53049) | 100 / 143 | 35 | [TopCo interests cancelled without compensation](https://www.finra.org/sites/default/files/2024-03/UPC-11-2024-%28PTRAQ%29.pdf) |
| [WeWork](https://infomemo.theocc.com/infomemos?number=53516) | 74 / 147 | 14 | [Parent cancellation with exception](https://www.finra.org/sites/default/files/2024-06/UPC-38-2024-WEWKQ%20WEWOQ.pdf). Ultimate amount unknown. |
| [Rite Aid](https://infomemo.theocc.com/infomemos?number=53383) | 107 / 219 | 14 | [No existing equity recovery](https://www.finra.org/sites/default/files/2024-09/UPC-61-2024-RADCQ.pdf). Stop before Aug 30, 2024. [OCC](https://infomemo.theocc.com/infomemos?number=55130) cites Sep 3. |
| [Core Scientific](https://infomemo.theocc.com/infomemos?number=51705) | 115 / 264 | 14 | [Initial common and two warrant ratios](https://www.finra.org/sites/default/files/2024-01/UPC-03-2024%20CORZQ%20CRZWQ%20%28003%29.pdf). [OCC](https://infomemo.theocc.com/infomemos?number=57058) reports fractional conventions and a later distribution. No lifetime value assigned. |

Party City starts Feb 14, 2023 per the [issuer](https://www.sec.gov/Archives/edgar/data/1592058/000095017024037962/ck0001592058-20221231.htm). The Jan 19 OCC transition alone does not establish trading in the intervening weeks. Core Scientific's old warrants are excluded. [Clovis unsecured note rights](https://www.finra.org/sites/default/files/2023-07/UPC-27-2023-CLVSQ.pdf) do not establish shareholder recovery. The Clovis, First Republic and Signature holds above remain in force.

### Adjudication of the 76 differences

For each original exception, compare the unadjusted Close on the inferred reference session with the SEC cents, never the later settlement date. ChartExchange public histories provided a second published reference. No ChartExchange feed or quotes are distributed. Review labels, dates and links are pinned in evidence/close-review.json. Original archives, exceptions and both measurement definitions remain intact.

| History | Exact | Within half cent, excluding exact |
|---|---:|---:|
| [U.S. Steel](https://chartexchange.com/symbol/nyse-x/historical/) | 30 | 0 |
| [Hess](https://chartexchange.com/symbol/nyse-hes/historical/) | 23 | 0 |
| [iRobot](https://chartexchange.com/symbol/nasdaq-irbt/historical/) | 19 | 1 |
| [Nikola](https://chartexchange.com/symbol/nasdaq-nkla/historical/) | 0 | 3 |

All 76 are corroborated at cent precision for retrospective daily-close research. These checks do not license a new dataset, establish independent upstream feeds or verify an official auction execution. The regular-minute series is retained for its own definition. See [provider methodology](https://getmarkethistory.com/docs/auction-close) and [reference publisher policies](https://chartexchange.com/policies/).

To replay against an authorized local reference file, append --references /private/closes.csv to the settlements.py command. Use UTF-8 with header symbol,session,close_usd and exactly the 76 original issue/date keys shown under Listed price comparison. Use ISO dates and positive unadjusted USD decimals. Half-cent ties, label changes, missing or duplicate records fail review. Rechecks never write prices, modify the pinned decisions or grant trading eligibility.

## November 2026 archive expansion

This snapshot supersedes prior totals. Run `python settlements.py /private/sec --compare /private/tapes` with the pinned [SEC archives](https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data) and the authorized local tapes described above. September 2022 through November 2026 covers 102 half-month files. Of 3,755 balances, 276 have no usable reference. Of 3,479 usable references, 2,806 predate December 26, 2024 and 1,881 cover 19 OTC symbols. These subsets overlap. Keep inputs private. The federal data review covers this limited research extract only.

Each missing or withheld reference breaks continuity. Expected sessions use the exchange calendar proxy. A previous-session reference associated with a settlement failure cannot establish an OTC execution or availability on that date. The seven additions contribute 741 references.

| Legacy symbol | Observed / expected | Longest run | Window or recovery evidence |
|---|---:|---:|---|
| ENDPQ | 112 / 411 | 25 | [OCC 50936](https://infomemo.theocc.com/infomemos?number=50936) predates archive start. Creditor treatment leaves equity unresolved. |
| SRNEQ | 104 / 286 | 7 | [OCC 51992](https://infomemo.theocc.com/infomemos?number=51992) to the April 2024 ticker reversion. |
| YELLQ | 117 / 720 | 21 | [Issuer](https://investors.myyellow.com/stock-information) through June 30 before [plan effectiveness](https://document.epiq11.com/document/getdocumentsbydocket/?docketId=1255777&docketNumber=9219&projectCode=YRC&source=DM). Class 8 residual cash depends on senior claims. |
| AUDAQ | 63 / 182 | 10 | [Issuer disclosure](https://www.sec.gov/Archives/edgar/data/1067837/000162828024036469/aud-20240630.htm). September 30, 2024 cancellation without distribution overrides later settlement activity. |
| GOLLQ | 72 / 340 | 11 | [OCC 54016](https://infomemo.theocc.com/infomemos?number=54016). No assumed ADS conversion. |
| BIGGQ | 67 / 181 | 10 | [OCC 55162](https://infomemo.theocc.com/infomemos?number=55162). May 30, 2025 is a review boundary only. |
| SICPQ | 206 / 382 | 10 | [OCC 55210](https://infomemo.theocc.com/infomemos?number=55210). Reinstated common interests have no assigned cash value here. |

See evidence/close-review.json for plan links. Unknown proceeds stay null, including unresolved bank, WeWork and Clovis cases. No portfolio postings.

### Official closing print review

Run `python auctions.py` for the 53 NYSE and 23 Nasdaq exceptions. No authenticated auction prints were obtained. Neither the [NYSE display](https://www.nyse.com/nyse-auction-data) nor a secondary daily close establishes an execution for these cases.

For an authorized local export run `python auctions.py /private/normalized.jsonl`. Use UTF-8 JSON Lines up to 256000 bytes. Supply original symbol, day (YYYY-MM-DD), price (unadjusted USD decimal), size (positive integer shares), venue (XNYS or XNAS), condition (closing_print) and printed_at (ISO UTC with Z). Map only documented auction executions. Keep original records, rights and condition mapping for separate inspection. This 2025 full-session screen accepts 16:00 to before 16:15 Eastern. Investigate delayed prints separately. The digest and comparisons support manual review only. Even exact matches cannot authenticate the source, change official verification status or enable trading.

### Retail equity cancellations reviewed December 26, 2026

The current 102-archive release contains 3,863 settlement balances, 307 withheld prices and 3,556 usable references including 1,958 across 22 OTC symbols. Of all usable references, 2,874 predate December 26, 2024. The three additions below are retrospective and selected for known distress. They cannot represent an unbiased investment universe.

| Legacy issue | Review start | Priced / proxy sessions | Longest run | Equity evidence |
|---|---|---:|---:|---|
| JOANQ | 2024-03-28 | 11 / 22 | 10 | [FINRA April 30](https://www.finra.org/sites/default/files/2024-04/UPC-20-2024-JOANQ.pdf) |
| EXPRQ | 2024-04-25 | 57 / 172 | 8 | [FINRA January 2](https://www.finra.org/sites/default/files/2025-01/UPC-01-2025%20-%20EXPRQ.pdf) |
| TCSGQ | 2024-12-26 | 9 / 20 | 4 | [FINRA January 28](https://www.finra.org/sites/default/files/2025-01/UPC-12-2025-TCSGQ.pdf) |

[Joann's symbol change](https://infomemo.theocc.com/infomemos?number=54390) starts its window. The other two begin conservatively on the first settlement date observed under each new symbol, excluding the preceding reference. All three plans specify zero for old equity. FINRA reports December 31, 2024 effectiveness for Express. [OCC](https://infomemo.theocc.com/infomemos?number=55843) reports January 2, 2025. Price references stop before the earlier date. Notice dates are recorded separately. These outcomes cannot be used as trading signals or ledger postings.

Endo's January proposal and subsequent cancellation disclosure are linked separately in the evidence panel. Neither proves the final Class 15 allocation alone. WeWork's Class 12 exception remains open. No official auction prints were added.

### OTC window audit

The December 26, 2026 snapshot has 5,218 symbol-sessions inside the 22 reviewed OTC periods. Of these, 1,958 have usable references, 307 have a balance with the price withheld and 2,953 have no eligible record. These are proxy sessions within bounded research periods. The [SEC source](https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data) describes outstanding failures. A missing reference cannot establish that trading stopped. January 8, 2025 stays absent because the importer excludes January 9 and 10 settlement records around the market closure.

| Consecutive sessions requested | At least one complete interval | Interrupted | Review period too short |
|---|---:|---:|---:|
| 5 | 21 | 1 | 0 |
| 20 | 6 | 16 | 0 |
| 60 | 2 | 17 | 3 |
| 120 | 0 | 17 | 5 |

The dashboard counts overlapping windows. For each horizon, cumulative missing counts give the gap count at every possible start. The earliest minimum wins ties. Short periods have no candidate or missing count. The export includes the SHA-256 of evidence/settlements.json, the horizon and missing ranges clipped to each chosen interval. Full-period counts and longest runs stay separate. Inspect the symbol for all gaps. No private tapes, account data or price rows are included.

For example, SAVEQ lacks December 12, January 8 and January 22 in its November 19, 2024 through February 18, 2025 interval. Independently verify any missing price and reuse rights before considering a revision. Picking the most complete interval introduces selection bias. These comparisons prioritize source research only. No fills, strategy inputs or order permissions result.

### Seven original OTC gaps reviewed December 26, 2026

This correction supersedes the January 8 exclusion above. [NSCC A9538](https://www.dtcc.com/Globals/PDFs/2025/January/03/a9538) documents an open settlement system during the January 9 equity closure. The [SEC methodology](https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data) identifies the price as the previous day's close. The pinned [January file](https://www.sec.gov/files/data/fails-deliver-data/cnsfails202501a.zip) supports a January 8 SAVEQ reference of 50 cents. January 10 remains excluded. The frozen listed comparison stays unchanged.

| Issue | Reference session | Evidence check | Decision |
|---|---|---|---|
| SAVEQ | 2024-12-12 | Dec 13 file date, conflicting public displays | Open |
| SAVEQ | 2025-01-08 | Jan 9 settlement, two displays consistent at cent precision | SEC reference only |
| SAVEQ | 2025-01-22 | Jan 23 file date, displays agree, upstream independence unknown | Open |
| PTRAQ | 2023-10-06 | [Oct 9 had no settlement](https://www.dtcc.com/-/media/Files/pdf/2023/9/13/a9338.pdf). Oct 10 references Oct 9. | Open |
| PTRAQ | 2023-10-13 | Oct 16 file date, single display | Open |
| PTRAQ | 2023-10-19 | Oct 20 file date, single display | Open |
| PTRAQ | 2023-11-09 | Nov 10 file date, single display | Open |

Comparison links are in Data discovery → Earlier prices & OTC evidence. The 60-session export preserves the original seven questions, settlement archive hashes and current decisions. No third-party quote tables or sub-cent vendor prices are included. [ChartExchange](https://chartexchange.com/policies/) provides no clear dataset reuse grant and [Quiver](https://www.quiverquant.com/termsofservice/) restricts storage and republication. The [SEC permissions FAQ](https://www.sec.gov/about/webmaster-frequently-asked-questions) describes government-created content. Treat these isolated SEC facts as retrospective references only.

Across the four eligible January 9 OTC records, SAVEQ, BIGGQ and TCSGQ add prices. FRCB adds a withheld record. Totals are 3,867 balances, 3,559 usable references, 1,961 OTC prices, 308 withheld and 2,949 absent proxy sessions in the OTC review. Five-session coverage rises to 22 symbols. The 20, 60 and 120-session totals are unchanged. No price was carried forward, averaged or inferred from a percentage change.

### Two settlement notices are gone · January 1, 2027

NSCC notices A9338 and A9538 are cited above and in `settlements.py`. Both addresses returned HTTP 404 on December 30, 2026. Neither could be opened on January 1, 2027, searches found no other copy, and the Internet Archive's index lists none. Treat both as unavailable. The citations stay as they were.

The two dates do not rest on them alone:

| Date | Settlement | Other evidence |
|---|---|---|
| October 9, 2023, Columbus Day | No | [FINRA's 2023 schedule](https://www.finra.org/rules-guidance/notices/information-notice-111822) says Columbus Day is not a settlement date and moves trades of October 5 and 6 to October 10 and 11. DTCC [called it a bank holiday](https://www.dtcc.com/-/media/Files/pdf/2023/9/22/a9341.pdf) with equity markets open. The SEC file has no rows for it. |
| January 9, 2025, National Day of Mourning | Yes | DTCC said DTC, NSCC and FICC would [run settlement as usual](https://www.dtcc.com/-/media/Files/pdf/2024/12/31/National-Day-of-Mourning-for-US-President-Jimmy-Carter.pdf) with equity markets closed. [OCC](https://infomemo.theocc.com/infomemos?number=55826) said the same of DTC and NSCC. |

Both dates are confirmed. No price, count or decision changes.

### Recheck the six unresolved prices offline

Run `python settlements.py /path/to/sec --audit-otc` against local SEC archives 202310a, 202310b, 202311a, 202412a, 202501a and 202501b using the original cnsfails filenames. This command checks the original seven questions, with SAVEQ January 8 as a positive control. It verifies archive digests, then searches the raw records by both security fingerprint and ticker before the regular importer filters anything. A changed identifier, renamed symbol, duplicate, price change, wrong count or missing archive stops the replay. The receipt contains no raw security identifiers. Only a successful local replay sets rawReplay to true. The dashboard shows the previously reviewed counts.

| Reference | Issue | File date checked | All rows on file date | Matching issue or symbol |
|---|---|---|---:|---:|
| 2024-12-12 | SAVEQ | 2024-12-13 | 4,993 | 0 |
| 2025-01-22 | SAVEQ | 2025-01-23 | 5,141 | 0 |
| 2023-10-06 | PTRAQ | 2023-10-09 | 0 | No settlement |
| 2023-10-13 | PTRAQ | 2023-10-16 | 4,781 | 0 |
| 2023-10-19 | PTRAQ | 2023-10-20 | 4,590 | 0 |
| 2023-11-09 | PTRAQ | 2023-11-10 | 5,575 | 0 |

These are counts across all securities, not trade counts. The [SEC files](https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data) cannot supply these prices. [Market History](https://getmarkethistory.com/docs/guides/historical-stock-market-data) excludes OTC equities. [FINRA short-sale files](https://www.finra.org/sites/default/files/2019-07/information-notice-051019.pdf) do not provide the OTC closing price. For future checks use the dated last sale field defined in the [OTC Markets specification](https://www.otcmarkets.com/files/EOD_Pricing_Specification.pdf), with evidence of usage rights. A prior close can carry forward from another date. Keep unresolved quotes outside the price series.
