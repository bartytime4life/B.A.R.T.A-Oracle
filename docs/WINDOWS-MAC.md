# Installing on Windows and Mac

The click installer is for Ubuntu only. On Windows and Mac, Oracle runs [from a checkout](guide/Start.md#for-developers), without saved keys, real prices or weekly work. This page says what a click installer would take. Prices were checked on December 31, 2026. Nothing has been bought. Only the saved keys have been built.

## What has to be built first

| Part | On Ubuntu now | Needed on Windows and Mac |
| --- | --- | --- |
| Saved keys | Desktop password store | [Built](#saved-keys) for both, but no page opens it yet |
| One Oracle at a time, reopening, closing | Linux-only code | A version for each system. For Windows, Microsoft [suggests](https://learn.microsoft.com/windows/win32/api/synchapi/nf-synchapi-createmutexa) a locked file in the user's own folder, because another program can take a named lock first. Read January 1, 2027. |
| Installer | One `.deb` file | An installer or Store package on Windows, an app on Mac. Both would have to bring Python along. |
| Switching versions, going back, uninstalling | Done | The same steps, with other file locks and folders |

## Saved keys

[`system_stores.py`](../system_stores.py) keeps the Kalshi, Alpaca and EODHD keys in Windows Credential Manager or the macOS Keychain. You type a key only in a [separate window](../tk_key_window.py), never in the browser or a command.

- **A locked or missing store** gives a message and saves nothing. Windows and Mac have no private folder to fall back to. Windows opens its store when you sign in, so only a Mac can show it as locked.
- **Tests** add, read, replace and remove invented keys in the real stores of GitHub's Windows and Mac computers, and fill in the window there. Nobody has tried it by hand on their own computer yet.
- **Not connected yet.** The **Connections** page belongs to the desktop app, which still needs the second row of the table above. Until then, real prices stay off on Windows and Mac.
- **Limits.** Other programs you run may be able to read a saved key while you are signed in. After Python is replaced, a Mac may refuse to read the key. Oracle then asks you to replace it.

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

1. Connect the saved keys: one Oracle at a time, reopening and closing on each system.
2. Build the Windows version as a Store package, because it is free and shows no warning.
3. Decide on the Mac after that. A useful installer there costs $99 a year.
