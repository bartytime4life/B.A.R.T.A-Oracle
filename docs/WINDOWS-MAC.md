# Installing on Windows and Mac

The click installer is for Ubuntu only. On Windows and Mac, Oracle runs [from a checkout](guide/Start.md#for-developers), without saved keys, real prices or weekly work. This page says what a click installer would take. Prices were checked on December 31, 2026. Nothing has been bought, and none of this has been tried.

## What has to be built first

| Part | On Ubuntu now | Needed on Windows and Mac |
| --- | --- | --- |
| Saved keys | Desktop password store | Windows Credential Manager and the Mac Keychain, tracked in [issue 119](https://github.com/bartytime4life/B.A.R.T.A-Oracle/issues/119) |
| One Oracle at a time, reopening, closing | Linux-only code | A version for each system |
| Installer | One `.deb` file | An installer or Store package on Windows, an app on Mac. Both would have to bring Python along. |
| Switching versions, going back, uninstalling | Done | The same steps, with other file locks and folders |

## What it costs to avoid warnings

Both systems warn about, or block, programs from makers they don't know.

| Choice | Cost | What people see |
| --- | --- | --- |
| Windows, Microsoft Store package | Free | No warning. Microsoft reviews and signs it. |
| Windows, Azure Artifact Signing | About $10 a month. Individuals only in the US and Canada. | Warnings at first, until enough people have used it |
| Windows, no signature | Free | A strong warning, and some computers refuse it |
| Mac, Apple Developer Program | [$99 a year](https://developer.apple.com/programs/) | A normal first opening, after Apple has scanned the app |
| Mac, no signature | Free | The Mac refuses. You then allow it under **System Settings > Privacy & Security > Open Anyway**. |

Sources: [Microsoft on signing](https://learn.microsoft.com/windows/apps/package-and-deploy/code-signing-options), [Apple on Developer ID](https://developer.apple.com/support/developer-id), [Apple on opening apps](https://support.apple.com/102445).

## Suggested order

1. Finish the key stores in issue 119. Without them, neither system can use real prices.
2. Build the Windows version as a Store package, because it is free and shows no warning.
3. Decide on the Mac after that. A useful installer there costs $99 a year.
