# Quarterly credit watch

Use the historical workspace or run from the repository root with Python 3.12+.

    python quarterly.py --symbol YELL --as-of 2023-05-03
    python quarterly.py --as-of 2026-12-26 --submissions /path/to/indexes
    python quarterly.py --as-of 2026-12-26 --archive /path/to/originals

The first command replays reviewed evidence only. Omit the symbol for all four issuers. The second checks local SEC submissions files named YELLsub, JBHTsub, SAVEsub and PTRAsub. Use a new snapshot each quarter and after amendments. The third also reproduces the pinned release from the original indexes and primary document bytes named by each file field. Petition references reuse the annual evidence pin. New SEC indexes cannot reproduce an older receipt.

For an on-demand metadata check, set ORACLE_SEC_USER_AGENT locally with your real name or organization and contact email, then run with the desired UTC day and an external archive directory.

    python quarterly.py --as-of 2026-12-26 --refresh "${ORACLE_ARCHIVE:?set a private archive directory}"

This contacts [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) only on request. Keep raw archives and contact details outside Git. Follow [SEC access and reuse guidance](https://www.sec.gov/files/about/webmaster-faq.htm). The release contains selected factual observations, links, accessions and SHA-256 receipts. It does not distribute filing text.

The queue checks the recent submissions window from the first reviewed filing. Unmatched covered filings including amendments trigger ABSTAIN even if a later quarter was reviewed. They may be unrelated. An empty queue cannot certify full historical coverage. Inspect each accession, including exhibits, prior definitions and waiver scope. Add explicit parser checks and dated terms, replay the archive, review the changed facts and hashes, then update pins and tests through a PR. Refresh never updates the reviewed dashboard. No background job or trading path is installed.

## Interpretation

- Information enters at end of the later of filing day and UTC acceptance day. This is a daily reconstruction. A period end or retroactive amendment date does not backdate knowledge. Over 120 days since the latest reviewed filing forces abstention. An intervening 8-K can be newer than a balance. Check the measurement period separately.
- Yellow's trailing adjusted EBITDA minus the disclosed minimum is a signed comparison. Review waivers before interpreting it. The June 2023 quarter was filed after the petition. It cannot establish an earlier warning.
- Available ABL credit plus outstanding letters of credit approximates capacity net of other constraints. Changes can reflect draws, caps or reserves. Managed access is tracked separately. For J.B. Hunt the nominal unused amount subtracts reported drawings from the commitment. Neither measure establishes collateral value, drawable cash or covenant compliance.
- Spirit and Proterra have selected events only. Keep conditional triggers separate from debt principal maturities. Later reviewed amendments replace dates by label. Day bands are 30, 90, 180 and 365. An elapsed date calls for verification. Petition disclosure ends countdowns in this research view without inferring legal effects.
- ANSWER covers recorded facts only. INVESTIGATE flags changes. Missing ratios stay unknown. These selected cases cannot establish predictive performance or bankruptcy probabilities.
