# Start and stop Oracle

Use a fresh, empty directory outside Git. A regular launch may reuse an existing ledger. For this exercise use an explicit disposable home. Keep the entire checkout together. Python 3.12+ with SQLite is enough for the standard app.

| Platform | Normal launch | Fresh practice run from the checkout |
| --- | --- | --- |
| Windows | Start-Oracle.cmd | `py -3 oracle.py --home "$env:TEMP\oracle-practice-01"` in PowerShell |
| macOS | Start-Oracle.command | `python3 oracle.py --home "$(mktemp -d)"` |
| Linux | `sh Start-Oracle.command` | `python3 oracle.py --home "$(mktemp -d)"` |

Choose an unused name on Windows. Linux loopback behavior was checked locally. Windows, Mac and actual phone interaction still need a device pass. The optional Linux desktop launcher enables additional services. Skip it for this exercise.

For a repeatable Linux exercise keep the temporary path in the same terminal. Reuse the second command after shutdown.

```sh
practice="$(mktemp -d)" || exit 1
python3 oracle.py --home "$practice" --no-browser
```

## Five-minute check

1. Start the fresh local app. Look for **Local database** and **Real orders off**. If the browser stays closed, stop with Ctrl+C and repeat with `--no-browser`. Open the printed link privately on the same computer. Never paste it into a report.
2. Open **Paper desk**. Expect 10,000 in fictional starting cash and zero shares. If either differs, stop and select a new empty home.
3. Choose **Buy**, enter **20** whole shares, give the reason “Check the position cap” and exit condition “End of exercise”. Select **Preview simulation**. Twenty shares exceed the 20% cap. A refusal should leave holdings unchanged.
4. Change the quantity to **1**. Preview, then choose **Confirm paper fill** within 60 seconds. The fictional mark is $131.35 and the charge is $0.14. Cash is $9,868.51. Add back the share and equity is $9,999.86. If a preview expires, review a new one.
5. Choose **Emergency stop**. Look for **Resume simulation** and a disabled preview. Retain the stop. This control applies to LAB only. Use **Data & integrity** to verify the journal and save a backup. [Check recovery](Recovery.md) before relying on it.
6. Stop the foreground process with Ctrl+C. Closing a tab leaves it running. Reopen the same practice home to check the stop and share count. A fresh temporary directory starts a different history.

The [loopback test](../../tests/test_server.py) checks confirmation, stale approval, refusal and backup. The [core tests](../../tests/test_core.py) check persistent stops and restoration. The browser fixture uses disposable data. Verify the restored copy before relying on a backup.

## Offline reader

Run `python3 build_preview.py ../Oracle-Preview.html` with a new output name. Open it in a browser with JavaScript enabled. Expect **Offline preview**. It has no local ledger connection. Export session notes before reloading. A phone file viewer may suppress scripts. Keep the Python server on loopback.

If a study says unavailable, restore the matching checkout and its public evidence together. Do not replace missing evidence with guessed values. If startup reports two ledgers, use an explicit verified home. [More troubleshooting](Recovery.md) · [Managed stocks](Stocks.md)
