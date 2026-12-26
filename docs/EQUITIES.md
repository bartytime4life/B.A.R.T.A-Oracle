# Historical equity replay

See [U.S. history](US-HISTORY.md) for the multi-stock adapter, half-cent dividend treatment and terminal holding schema.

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

Payment dates and effective action dates must exist in the input. Fractional shares, simultaneous dividend and split events, special entitlements and cash-in-lieu require separate terms and are unsupported. There is no automatic feed refresh. Equity history has no path into the fictional paper ledger or any broker.

## NVIDIA cross-check

Select NVIDIA to replay five June 2024 closes. The [issuer release](https://nvidianews.nvidia.com/news/nvidia-announces-financial-results-for-first-quarter-fiscal-2025) specifies the ten-for-one split and dividend. The [historical price and action series](https://finance.yahoo.com/quote/NVDA/history/) was checked December 26, 2026. To reconstruct raw cents, multiply the June 5 and 7 split-normalized closes by ten before rounding. Trading on the new basis began June 10. The June 11 ex-date credits one cent per new share, paid June 28. One original share held throughout finishes at ten shares worth $1,235.40 plus $0.10 cash. Neither selected window supports strategy evaluation because both lack continuous daily execution data.

## Daily experiments

After loading the converter output, select **Open in strategy lab**. Choose Hold for a short accounting check. The lab takes the first 80% for development and requires at least 160 bars plus adequate warmup for the validation report. The trial journal groups experiments by a SHA-256 digest of serialized bars and rows. Keep your input files for replay. The journal does not archive those files. Seeing the full series in holding replay compromises any claim of a blind holdout.

Both rule and passive runs start each scored fold in cash. The engine applies splits to existing positions before the open, scales pending quantities and prior volume into new units, then accrues dividends for prior holders. It assumes payments are available at the payment-date open. Unpaid claims count toward equity but cannot fund orders. A sale on the ex-date preserves the claim. No automatic reinvestment. The event table shows the strategy's splits and cash movements.

For signals, each prior level is multiplied by (today's raw close times the split ratio plus the dividend) divided by the prior raw close. Logistic labels compare the corresponding open values. Execution uses raw opens. Market replay candles and manual direction questions use raw prices. File integrity depends on operator verification of trading sessions, raw units, ex-dates, payment timing and data rights. These experiments cannot establish a tradable edge or a survivorship-free universe.
