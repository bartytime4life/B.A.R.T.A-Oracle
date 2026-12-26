# Historical equity replay

In Equity history, select a close and share count. Replay uses whole shares, exact integer USD cents and no financing, costs, reinvestment or taxes. The series has selected dates, so its lines do not imply uninterrupted daily coverage. The example buys one share for $435.75 at the August 3, 2020 close. On August 7 an eligible holder accrues 82 cents. The August 13 payment transfers that receivable to cash. On August 31 one share becomes four. At $129.04 each, the four shares plus cash equal $516.98. An August 7 close buyer receives no dividend. This is an accounting check on historical observations, with no order or recommendation.

Evidence checked December 26, 2026

- [Apple announcement](https://www.apple.com/newsroom/2020/07/apple-reports-third-quarter-results/) and [issuer history](https://investor.apple.com/dividend-history/default.aspx) confirm original dividend, record and payment dates and the split. Record date August 10 differs from the ex-date.
- Seven [raw closing prices](https://www.statmuse.com/money/ask/apple-stock-price-june-2020-to-aug-2020-unadjusted) matched [Yahoo Finance historical data](https://finance.yahoo.com/quote/AAPL/history/) after multiplying the pre-split close field by four and rounding to cents. The Yahoo event timestamp identifies August 7. The split-normalized amount of $0.205 equals $0.82 before the split. Neither adjusted close nor an additional dividend adjustment enters the calculation. The app ships a limited private research example. Review provider rights before expanding coverage or sharing.

## Import another security

Use only authorized raw USD price history. Preserve the original exports. The software cannot detect a mislabeled adjusted feed, omitted action, missing company, symbol change or delisting. Use a single continuous issuer per file. Never supply account data.

The price CSV has the exact header `date,open,high,low,close,volume`. The actions CSV uses this format, with ex-date for dividends and first post-split trading date for splits.

```csv
date,dividend_cents,payment_date,new_shares,old_shares
2020-08-07,82,2020-08-13,1,1
2020-08-31,0,,4,1
```

Run the offline converter from the source directory. Supply an unused output path and replace the source label with the actual vendor, vintage and rights.

```sh
python3 equities.py AAPL prices.csv actions.csv holding.json --raw-usd --source "Vendor, vintage and usage rights"
```

Select the resulting file in Equity history. Loading remains in memory. Export JSON to retain the inputs, file digests, selected entry and replay. The downloadable example shows the expected JSON shape. Each array starts with ISO date and raw closing cents. Optional fields are dividend cents, payment date or null, split numerator and denominator.

Payment dates and effective action dates must exist in the input. Fractional shares, simultaneous dividend and split events, special entitlements and cash-in-lieu require separate terms and are unsupported. There is no automatic feed refresh. Equity history is isolated from the price-only strategy lab, the fictional LAB ledger and all broker modes.
