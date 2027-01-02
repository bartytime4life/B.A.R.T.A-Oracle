# Install, start and stop Oracle

## Install with clicks

For Ubuntu 26.04 and similar desktops with Python 3.12 or newer. You need no terminal.

1. Open the [newest version](https://github.com/bartytime4life/B.A.R.T.A-Oracle/releases/latest) on GitHub and download the file that ends in `.deb`.
2. Open the downloaded file, press **Install** and enter your password. Ubuntu may warn that the file does not come from its own store.
3. Open **B.A.R.T.A Oracle** from the app menu. If Oracle finds records from before, it asks whether to use them. They stay in their folder.
4. The first page, **Decisions**, lists what is still missing, such as the two keys, Ollama or the AI model, with a button for each step you can do there.

This was tested on Ubuntu 24.04. Opening the file by double-click on a real Ubuntu 26.04 desktop is not tested yet, and sources disagree about it. Ubuntu's [notes for 26.04](https://documentation.ubuntu.com/release-notes/26.04/summary-for-lts-users/) say App Center can install such files. [One guide](https://linuxconfig.org/ubuntu-26-04-no-app-deb-files) reports the message "No app installed for Debian package files" instead. Both were read on January 1, 2027. If that happens, right-click the file and look for **App Center** under **Open With**. If nothing offers to install it, use the command under [For developers](#for-developers).

### Update

Once a day Oracle asks GitHub whether there is a newer version. It sends nothing about you. When there is one, **Decisions** shows what changed. Press **Update** or **Later**. Oracle downloads it, checks every file against this repository, tries it on a copy of your records, closes, and opens again. If the new version does not start, the old one comes back and says so. Nothing is ever installed without your press.

Update is off while the weekly work runs or is due that day, while an order waits, and while the AI answers. If a version would end the AI's locked test, Oracle says so and asks again.

The checks prove that a download is what is on this project's main branch. They do not protect against someone who takes over the project's GitHub account.

### Settings

| Button | What it does |
| --- | --- |
| **Check for updates** | Looks now instead of tomorrow |
| **Go back** | Returns to the version before. It is off if that one cannot read your records as they are now. |
| **Start at login** | Starts Oracle quietly, so the weekly work can run with no window open |
| **Uninstall** | Removes the program. **Keep my records** is already chosen. Deleting them takes a second answer and moves them to the Trash. Saved keys are a separate choice. Ollama and its models always stay. |

If the weather study runs from the installed app, uninstalling stops and explains why.

## For developers

Install a downloaded package from a terminal with `sudo apt install ./barta-oracle_1.N_all.deb`. Build one from a commit with `python3 packaging/build.py 1 HEAD /tmp/oracle`. The rest of this page runs Oracle from a checkout, which never updates itself.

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
