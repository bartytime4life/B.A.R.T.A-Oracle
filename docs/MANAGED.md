# Managed account

Set up a pretend account that Oracle will learn to manage. **Oracle cannot place a real order.** See the [direction](DIRECTION.md) for what comes next.

## Set it up

Open **Managed account** and choose:

| Setting | What it does |
|---|---|
| Pretend amount | $1,000 to $1,000,000. Use an invented number, not your real balance. |
| Goal | Growth, balanced, or safety first |
| Years until you need it | A shorter time means less in stock funds |
| Largest loss you could accept | Limits how much may go into funds that can fall a long way |
| Always keep in cash | Orders may not use this part |
| Allowed investments | US large companies, companies outside the US, US bonds |

Only you can set these. They stay fixed while the account runs, because changing them midway would make the results impossible to compare. **Start over** closes the account and begins a new one. The closed account and its result stay on the page.

The largest acceptable loss is a planning limit, not a promise. Oracle assumes a very bad market could cut US stock funds by 55%, funds outside the US by 60% and US bond funds by 20%. These are its own round numbers. A real fall could be worse.

**Stop account** blocks new activity. Only you can resume it.

## Records and backups

Records are saved in `stock-practice.sqlite3`, in the same [folder as the main ledger](STORAGE.md#start-and-stop), and apart from the LAB desk and Kalshi paper orders. The file is created when you first open the page. It is not encrypted. Every record is linked to the one before it and checked each time. This finds accidental edits, but the computer's owner could still rewrite the file.

**Back up this account** saves a checked copy in the `backups` folder. To restore, stop Oracle, move the current file aside, and copy the backup into its place as `stock-practice.sqlite3`.

## Test it

```sh
python3 -W error -m unittest discover -s tests -p 'test_stock*.py'
python3 tests/ui_smoke.py
```
