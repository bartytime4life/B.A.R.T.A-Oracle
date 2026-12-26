# Security history and original filings

Open **Data discovery → Security history**. This panel has its own end-of-day cutoff in US Eastern time. The adjacent EquitAI explorer and retrospective review use separate dates. The export contains the full evidence inventory and must never be treated as a historical feature table. For a filtered result use the command below. All operations are offline.

```sh
python vintages.py --issue 0001418091-common --as-of 2022-10-28 --shares 3
python vintages.py --issue 0000886158-common --as-of 2023-09-28
python vintages.py --issue 0000886158-common --as-of 2023-09-29
python vintages.py --issue 0000320193-common --as-of 2023-11-03 --archive /mnt/DATA14TB/Oracle/us/2026-12-26 --through 2026-12-24
```

The last command uses the private raw directory from [US history](US-HISTORY.md). In the browser load the corresponding generated JSON in Equity history first. Archive output is operator-supplied and untrusted. Source hashes are receipts, not signatures. The raw-folder CLI rebuilds and checks the calendar and actions. The browser additionally checks the issue against the expected symbol. Both use exact session matches. No weekend carry or adjusted close.

## Rights and limits reviewed December 26, 2026

- [SEC reuse guidance](https://www.sec.gov/files/about/webmaster-faq.htm) covers EDGAR public filing content. The [inventory](../evidence/vintages.json) contains selected facts and links. SEC filings supply only three historical price points here. Prices enter this panel on publication, even if the measured session was months earlier.
- [OpenFIGI](https://www.openfigi.com/about/benefits) allows use and distribution of identifiers. Reviewed US composites for [Apple](https://www.openfigi.com/id/BBG000B9XSK7), [Microsoft](https://www.openfigi.com/id/BBG000BPH459), [Amazon](https://www.openfigi.com/id/BBG000BVPV84), [Tesla](https://www.openfigi.com/id/BBG000N9MNX3) and [original Bed Bath & Beyond](https://www.openfigi.com/id/BBG000CSZKG4). A US composite groups US venues. CIK identifies the filing entity. Oracle's seven local keys refer only to these reviewed common issues. Never infer a successor mapping from ticker or CIK. TWTR and SIVB external FIGIs remain unresolved. The mapping is retrospective.
- The optional public EODHD examples are for [private personal research](https://eodhd.com/help/personal-use). No daily feed or provider files are redistributed. A validated local sample covered 3,013 sessions each for AAPL, MSFT, AMZN and TSLA, January 2, 2015 through December 24, 2026. This current-vintage survivor sample cannot support universe selection. The four daily histories do not cover the two exits.

## Reproduction and rejection rules

Obtain the eight original inline XBRL documents using the exact primary URLs in the inventory. Save the unchanged bytes as the accession with hyphens plus `.htm` in a separate folder. Respect [SEC fair access](https://www.sec.gov/about/developer-resources). Run `python vintages.py --verify-originals /path/to/folder`. Verification compares hashes before parsing, matches consolidated instant contexts by CIK and period, applies USD scales and compares the extracted totals. Only the eight reviewed filings are supported. Preserve any revision separately for fresh review.

Eight original 10-K and 10-Q documents yielded eight asset totals and seven liability totals. Amazon's missing standard liability tag remains unavailable. Each was checked against [Company Facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) for the same accession, period, filing date, USD unit, concept and value. This is a second representation of the same filing. The cutoff uses the later of acceptance day and filing day. These observations are too sparse for a continuous fundamentals backtest.

[Twitter's proxy](https://www.sec.gov/Archives/edgar/data/1418091/000119312522202163/d283119ddefm14a.htm) supplies two NYSE closes. Its [NYSE notice](https://www.sec.gov/Archives/edgar/data/876661/000087666122000890/ruleprovisionnotice.htm) supports $54.20 gross per eligible common share effective October 27, available October 28, 2022. A personal payment date and net withholding are unknown.

[Bed Bath & Beyond's prospectus](https://www.sec.gov/Archives/edgar/data/886158/000119312523084693/d468823d424b5.htm) supplies a March 27, 2023 Nasdaq last sale. The [September 29 cancellation](https://www.sec.gov/Archives/edgar/data/886158/000119312523247428/d579010d8k.htm) supports zero common equity recovery. The earlier suspension and removal do not establish zero. Other results remain unknown. No settlement posting, automatic EquitAI join, ranking, trading or new brokerage access.
