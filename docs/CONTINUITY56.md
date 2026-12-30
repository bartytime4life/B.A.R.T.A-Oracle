# Phase 56 · Station collection and verification

Oracle remains **ABSTAIN**. The [registered protocol](FORWARD55-PROTOCOL.md) and the existing public journal format are unchanged. No model has new execution authority.

## Operator checklist

Start in the Oracle checkout on Linux. Use the same ledger directory as the launcher. If the launcher uses a custom location, repeat its explicit `--home` with each journal command. Stop any old scheduler before switching versions. Save open work, close the server through its shutdown control, and confirm the working tree is clean before updating. A closed browser tab can leave the server running.

```sh
sh Start-Kalshi.sh --status
sh Start-Kalshi.sh --stop
git pull --ff-only origin main
/usr/bin/python3 -I -B scripts/desktop_check.py
/usr/bin/python3 -E -s -B field55.py status
sh Start-Oracle.command
```

Use the update command on `main` after review and merge. The last command runs the research app with private access off. Press Ctrl+C in its terminal to stop. Use **Forecasts → Forecast center**. On a machine with an existing public journal, run `/usr/bin/python3 -E -s -B field55.py verify` to check both integrity and replay. An empty installation has no journal to replay until its first collection.

The desktop check compares the shortcut command and ledger selection, checks whether the selected ledger directory exists and is accessible, checks private file metadata, and asks the desktop password service for item status. It never opens a credential file, loads a secret, asks to unlock the keyring or contacts the exchange. “Unavailable” means unknown. “Absent” applies only to the indicated location. The check makes no changes. A writable mount root does not establish a backup location or a successful restore. Verify the intended private directory, available space, ownership and restore destination before any archive transfer.

## One public check

Choose **Check weather once** or run the following command. No desktop session, account, model server or browser is required.

```sh
/usr/bin/python3 -E -s -B field55.py collect --weather-only
```

NWS point forecasts, the station climate summary and hourly observations are the only three feeds in this mode. The first qualifying forecast for each lead locks automatically. Repeating the command during cooldown sends no new request for those feeds. Use **Check all public sources once** for a separate manual economic refresh. A refused response stays visible. Do not substitute a later release or infer an unknown publication time.

The **Today** and **Health** panels show Eastern registration windows and overnight coverage as of the last refresh. The primary window is 14:00 to strictly before 18:00 Eastern on the day before the target. Morning is exploratory. For each target, begin checking before the midnight that ends the target day and continue through the first full next-day station report. The first successful check must precede midnight and each gap must be at most 65 minutes. The full report must arrive within 65 minutes of issuance. No catch-up request can repair a gap. Missing coverage, a changed high or a correction prevents scoring. A scheduled or locked window conveys no assessment of accuracy.

Recurring operation requires separate explicit consent through Health or the [operator commands](FORWARD55.md). Newly created timers and foreground watches request weather only. A timer already created with a previous version retains its original command. Stop it and inspect status before requesting the narrower scope. A sleeping or disconnected PC can miss windows. The terminal watch reports separately from the Linux timer. Stop the watch with Ctrl+C.

## Journal and replay

The collector commits the NWS transaction before starting a separate economic transaction. An interruption rolls back only the unfinished group. The original sequence and hash chain continue across both groups. Each successful response has a UTC check time, including duplicate and partial products. The older format retains run completion as the only available time. Failed checks do not bridge an overnight gap. Window deadlines are Eastern civil times. Elapsed gaps are computed in UTC through both daylight-saving transitions.

Verification reads the chain, reconstructs each lock using the latest preceding station input at its recorded registration time, and replays outcomes using the evidence available at each decision. Independent tests compare calibration bins, score intervals, clipped log loss, Brier differences, seasonal counts, drift and stability. An additional numerical implementation checks the historical model fits and derived probabilities. Run it only in an existing environment with NumPy and SciPy.

```sh
python3 -m unittest discover -s tests -p 'test_forward_statistics56.py'
python3 scripts/verify_forward55.py
```

The checks verify internal consistency. They cannot prove remote publication, an honest wall clock or the absence of truncated history. Keep a private receipt tip and use the [backup and restore procedure](FORWARD55.md#receipt-design-and-recovery) to restore into an unused private directory. Re-run verify with the saved tip there. Never commit the journal, backups, diagnostic output or personal identifiers.

## Economic evidence

The [Federal Reserve Board H.15 release](https://www.federalreserve.gov/releases/h15/) provides dated daily effective funds rates and bank prime rates. The [Treasury curve](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve) supplies recent 3-month, 2-year and 10-year par yields from the current monthly feed. A missing optional prime row cannot displace an effective rate. Duplicate dates are rejected. No imputation, trading signal or fit uses these observations.

The [fixed comparison](../evidence/rates56.json) contains the five observation dates published in the Board's December 23, 2026 edition. The final three columns are nominal Treasury constant maturities. The public source rotates. The digest identifies the extracted facts only. The historical receipt time and precise publication clock are unknown. See [Board usage terms](https://www.federalreserve.gov/disclaimer.htm). These context rows remain separate from prospective registrations, policy targets, economic surprise estimates and sealed studies.
