# Back up the right history

Use encrypted private storage. Keep one writer per home. Check the intended DATA14TB mount, label, free space, ownership and backup destination before writing research archives. If the volume is missing, stop. Never assume an existing directory proves a mount. Keep live SQLite files off network shares and synchronized folders.

![Choose the correct store, verify its backup, restore into a new folder and compare the history.](art/recovery.svg)

| History | Save | Rehearse recovery |
| --- | --- | --- |
| LAB, imports and manual forecast journal | Main backup for `oracle.sqlite3` | [Verify file digest and head, restore to a new file and verify again](../STORAGE.md) |
| Managed practice | **Back up this account** | Restore a copy as `stock-practice.sqlite3` in an unused home |
| Managed market prices | Back up separately in that account | Match Managed-real to `stock-real-prices.sqlite3`. [Account records](../MANAGED.md#records-and-backups) |
| Kalshi paper | **Back up paper orders** | Keep `kalshi-paper.sqlite3` distinct. [Contract records](../KALSHI-PAPER.md#records-and-backups) |
| Public weather receipts | Station journal backup | [Verify the tip and restore into a new private home](../FORWARD55.md#receipt-design-and-recovery) |
| Offline reader | Export before leaving | An export cannot restore a database |

## Safe rehearsal

Use a fictional ledger. Save a receipt separately, close the writer, verify a copy and restore only into an unused directory. Point a separate launch at that directory. Check the share count, stop, cash and latest record against the receipt. Keep both copies if anything differs. Never replay a pending approval. For an automated rehearsal use the [core tests](../../tests/test_core.py).

## Troubleshooting

- **A new empty book appears.** Stop. Check the explicit home, then ORACLE_HOME and the Linux workspace selection described in [Storage](../STORAGE.md). Do not merge histories.
- **The application is already running.** Close the existing standard process with Ctrl+C or use **Shut down Oracle** on Linux desktop. Closing the tab leaves the server active.
- **A weather interval is missing.** Review [Health and continuity](../CONTINUITY56.md) and [sample coverage](../OPERATIONS57.md). A timer can outlive the dashboard. Leave collection off until explicitly approved. Preserve missed windows.
- **A provider is unavailable.** Stay in practice mode. Verify the evidence date. Never interpret a missing balance, quote or outcome as zero. Keep account checks local and separately authorized.

[Station menu and recovery](../STATION58.md) · [Architecture](Architecture.md) · [Start](Start.md)
