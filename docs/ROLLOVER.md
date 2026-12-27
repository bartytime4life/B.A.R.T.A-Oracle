# Capital review • 30C-2B-6 • 27 December 2026

**ABSTAIN.** This annual screen missed gains on every eligible warning. No evidence here supports adding the screen to an investment process. See the [frozen protocol](ROLLOVER-PROTOCOL.md) committed before inspecting issuer return graphs. The two years have different warning coverage, so no pooled comparison is released.

## What happened

With 25 basis points charged each way on switched capital, the equal-weight historical proxies were

| Return year | Eligible | Warnings | Hold | Exit | Half reduction | Equal cash |
|---|---:|---:|---:|---:|---:|---:|
|2013|3|0|73.57%|73.57%|73.57%|73.57%|
|2014|4|3|68.31%|15.65%|41.98%|16.70%|

For each existing holder, take the FY2011 or FY2012 year-end schedule from the original report filed by the following December. Compare the next two December wealth levels in the FY2014 issuer graph. The primary flag requires 30% of scheduled principal in the first two years from fiscal close. This deliberately delayed measure can include payments already made. It does not estimate exposure on the decision date. The secondary 20% first-year flag never fired among eligible observations. The delay and annual resolution cannot answer an immediate disclosure-date question.

A switched dollar ends at (1 − bp/10000)² including restoration. Unswitched dollars grow by the issuer graph ratio. Cash is idle. The equal-cash benchmark switches the same aggregate fraction across all names. In 2014 exit trailed hold by 52.66 points. Equal cash trailed hold by 51.61 points. Selection cost another 1.05 points. At 0, 10, 25 and 50 bp, exit returned 16.03%, 15.88%, 15.65% and 15.28%. Excluding JetBlue changes the selection difference to +0.57 points. Removing Avis leaves no unflagged comparator. No test of significance, default prediction, tax effects, fill prices or drawdown is supported.

## Evidence and limitations

Original December 2012, 2013 and 2014 total shareholder wealth levels are stored in hundredths. [Avis](https://www.sec.gov/Archives/edgar/data/723612/000072361215000047/car-20141231x10k.htm), [JetBlue](https://www.sec.gov/Archives/edgar/data/1158463/000115846315000013/a201410-k.htm) and [Old Dominion](https://www.sec.gov/Archives/edgar/data/878927/000087892715000006/a201410-k.htm) have numeric text. [United](https://www.sec.gov/Archives/edgar/data/100517/000119312515056493/g820060g49n42.jpg) has a small printed table. Its transcribed 2013 ratio agrees with the [prior graph](https://www.sec.gov/Archives/edgar/data/100517/000119312514060695/g624298g54e49.jpg) within one basis point. Treat the manual reading as lower confidence. Omitting United leaves a negative 0.46 point selection difference. Only public facts and links are distributed. No graph artwork or index series are republished.

Seven of sixteen candidate observations across four issuers qualify. Delta and YRC have unlabeled numeric endpoints on plots. Do not digitize pixels. AMR lacks the later bucket and reorganized. JetBlue lacks that bucket for 2011. Spirit disclosed no outstanding long-term debt, making concentration undefined. No missing observation is a zero return or an unflagged control. Requiring a later graph can exclude destructive outcomes. Rounded graph levels, survivor selection, a small industry cluster and repeated issuers severely limit inference. Only the experimental cohort through 2015 was used. No holdout evaluation or investment promotion.

## Nine schedule reviews

- Complete original tables recovered for American Airlines Group 2013 (group total $16.895bn, excluding separate subsidiary duplication), United 2014 ($11.533bn) and YRC 2011 ($1.3588bn including lease financing and pension deferrals). Totals agree with the six buckets.
- AMR 2011 and 2012 include disputed obligations. JetBlue 2011 uses first put dates. Five annual buckets are retained with unknown later amounts. Do not infer tails from book debt.
- Spirit 2011–13 explicitly reports no outstanding long-term debt. Its 2013 capital lease principal of $3.1m is recorded separately.

Old Dominion scheduled $39.354m, $38.978m and $35.715m for 2012–14 against subsequent aggregate long-term debt payments of $40.284m, $38.978m and $35.715m. Exclude separate revolver movements. Two aggregate matches cannot prove specific loan discharge. The $930,000 first difference remains unresolved.

[YRC FY2013](https://www.sec.gov/Archives/edgar/data/716006/000071600614000006/yrcw-201310k.htm) reported $402.9m due in 2014. The February 13 refinancing preceded the March 10 filing. [FY2014](https://www.sec.gov/Archives/edgar/data/716006/000071600615000013/yrcw-201410k.htm) identifies $324.9m ABL and $69.4m notes paid, leaving $8.6m of scheduled obligations unmatched. The $298.1m term loan due in 2015 was paid early. Including $183.5m Series A repayments leaves $16.8m unallocated from $892.7m full-year repayments. These two residuals have different scopes. Cash uses including accrued interest and $29.1m debt issuance costs are separate. The $700m replacement term loan had a LIBOR option with 100 bp floor and 725 bp margin. Do not infer rate elections.

## Replay and governance

Open Capital review in the app. The historical v3 Fed & refinancing view intentionally retains its original coverage. SQLite v4 adds rollover_review and capital_proxy without modifying historical gap records. Review detail is JSON with USD schedules, acceptance metadata, filing links and SHA-256. Annual results list hold, exit, half, matched, difference versus hold and difference versus matched in percent or points. Raw archive replay checks original SEC bytes and table signatures. Manual interpretation is recorded in code and is not automated semantic extraction.

- Run `python rollover.py --create new.sqlite` for a new offline database. Existing files are refused.
- Run `python rollover.py --verify SEC PRIOR ADDED` using the [v3 inputs](POLICY.md), plus the nine missing filings named by alias and fiscal year without extensions and United graph files UAL0.jpg and UALprior0.jpg from evidence/rollover.json. Respect SEC access limits. Keep originals on dedicated data storage. No credentials or fetches are required to run the dashboard.
- Run `python -m unittest discover -s tests` including the separate decimal wealth calculation, `node --test tests/*.cjs` and `python tests/ui_smoke.py`.

Next prioritize a preregistered, broader pre-2016 cohort with original subsequent-event disclosures, dated refinancing and shareholder recoveries. Verify executable prices, dividends, suspensions and losses before testing immediate exits. No model promotion. Live execution remains disabled.
