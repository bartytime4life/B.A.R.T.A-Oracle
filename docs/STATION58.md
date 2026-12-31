# Central Park station operator guide

The [registered study](FORWARD55-PROTOCOL.md) remains frozen. The primary question is whether the daily maximum strictly exceeds 60°F. A morning lock is exploratory. **ABSTAIN** applies across every view.

## Daily controls

Run from a reviewed Linux checkout. From another folder supply the absolute path to Station.sh. Use the original desktop user and the same approved ledger location throughout. The monitor and its backups handle public weather receipts only. Keep the workspace, its backups and all personal records outside Git.

| Action | Command |
| --- | --- |
| Local menu with Zenity | `sh Station.sh menu` |
| Next opportunity and feed cooldowns | `sh Station.sh next` |
| Machine-readable status | `sh Station.sh json` |
| One public NWS check | `sh Station.sh weather` |
| Inspect launcher, storage and credential metadata | `sh Station.sh health` |
| Replay locks and outcomes | `sh Station.sh verify` |
| Create and check a public journal copy | `sh Station.sh backup` |
| Check latest copy against current journal | `sh Station.sh recovery` |
| Open paper dashboard | `sh Station.sh open` |
| Check or stop existing desktop server | `sh Station.sh desktop-status` or `sh Station.sh desktop-stop` |
| Stop user timer | `sh Station.sh timer-off` |
| Check merged main without installing | `sh Station.sh check-update` |

Close the dashboard tab without affecting the server or timer. Use the dashboard shutdown control for a desktop server. For a foreground paper server press Ctrl+C in its terminal. Reopen only after shutdown. The exclusive ledger lock protects against a second instance. Neither shutdown stops an independent timer. A foreground weather watch requires Ctrl+C in its own terminal.

## Timing and approval

Only enable recurring collection after explicit approval. Use Forecast center → Health to select plain checks or generic local notifications. The optional session timer uses systemd at minutes 10 and 40, with up to 30 seconds of timer accuracy. Check the unit again after login. The timer can outlive a browser tab. Its lifetime depends on the user service manager. A persistent unit could resume at each login and a persistent calendar timer could fire once for missed work. Neither is installed by this change. Never use an automatically resumed request as a past forecast.

In the installed app, turning the checks on copies the running version into `weather/` beside the version folders, and the timer runs from that copy. Update, Go back and a repair never touch it, so the checks go on with the program they were started with. The next time you turn them on, they use the version that is running then. A checkout is not copied: there the timer runs from the checkout itself.

A confirmed menu restart uses try-restart on the active timer. A disabled unit stays off. An unavailable manager gives an unknown result. Check it in the desktop session. Check timer state and terminal watch before changing schedule. The existing watcher and timer registration share a lock. The journal writer takes a separate exclusive lock. A stopped timer can leave a current check finishing.

The registered morning window runs from 04:00 to before 12:00 Eastern and the afternoon from 14:00 to before 18:00 Eastern. The terminal shows Central time, the dashboard shows station dates and device-local clocks. Feed readiness concerns the minimum wait between requests. Each forecast requires a valid edition issued and received within its own window. No manual override or backfill is available.

Before midnight Eastern ending the target day, obtain a successful climate check. Allow no gap above 65 minutes until the complete next-day climate report. An incomplete report never settles a case. An interruption can permanently exclude a day. Review corrections and disputes separately. A long interval on the general monitor can also reflect a deliberate pause, so inspect the actual climate coverage.

Eligible weather checks observe a 15-minute minimum and provider Retry-After delays. Transient weather gateway failures allow up to three attempts with one and two second waits. Timeouts have at most two attempts. Requests with a supplied delay or denial are never immediately retried. A failed attempt cannot update the last successful response time. A rejected reply is stored with the check that failed, in fixed words, and never with the reply itself. The Weather Service sometimes publishes an hourly reading with no temperature. Oracle refuses it and does not fill it in. Hourly readings are context only and never lock or settle a forecast. Rejections recorded before this change have no reason. An interrupted transaction rolls back unfinished work. Compare completed receipts and missed windows on return.

## Recovery and updates

Backups are owner-only and on the same volume. A recognized filename appears only after the copy has been reopened and its receipt chain replayed. Recovery verifies that the copy matches a prefix of the current journal. Compare its age and the number of newer entries. Keep a separately verified offline copy on approved storage for drive failure. A missing label, ambiguous volume or missing permission leaves external storage unverified. Do not create a directory to imitate a volume.

After seven days the planning projection uses the entire journal size divided by elapsed observation days. This includes SQLite overhead and possibly other public feeds. It excludes future backups. Treat it as a rough capacity estimate. Below 1 GiB the station warns. Below 128 MiB collection pauses.

Before applying an update, verify the review and CI for the exact main revision, stop the timer, watch and dashboard, and back up the journal. Run `sh Station.sh update REVIEWED_SHA` with that complete revision. This requires clean main, the approved origin, a fast-forward and no active collector or ledger holder. A changed target requires another review. After interruption check Git status, installed revision and the backup before retrying. Never discard local changes. Verify the journal before opening the dashboard. For a separate restore into an unused directory see [station recovery](CONTINUITY56.md).

## Research review

Use `node scripts/replay57.cjs`, then run `python3 scripts/verify_forward55.py` and `python3 scripts/audit58.py` in a local SciPy environment with Node available. The last pass compares independent seasonal and paired results, stability, drift, effective counts and Wilson calibration intervals. Rolling plots show 30 observations from the selected series. Their overlap precludes interpreting points as independent tests. Only the registered primary contrast can reach formal review after the required coverage and a separate replication. All historical exercises remain exploratory.

The [EIA weekly edition](https://www.eia.gov/petroleum/gasdiesel/) supplies three weeks of regular gasoline and highway diesel prices. [Reuse terms](https://www.eia.gov/about/copyrights_reuse.php) apply. The rotating page can change. The edition, units, reviewed date and digest are preserved. Exact original receipt times are unknown. No forecast consumes those numbers.

Candidate sources for independent studies include the [NCEI gridded forecast archive](https://www.ncei.noaa.gov/products/weather-climate-models/national-digital-forecast-database), [Central Park historical summaries](https://www.weather.gov/okx/centralparkhistorical) and [BLS archived releases](https://www.bls.gov/bls/news-release/cpi.htm). Grid forecasts and historical summaries cannot replace point product receipts or the first applicable CLINYC. Verify vintage, publication clocks and rights for each economic series, including series served through FRED or ALFRED. The existing local Qwen option may rank predefined public questions. It receives no journal, secret, balance or tool access. The deterministic replay remains authoritative when inference is unavailable.
