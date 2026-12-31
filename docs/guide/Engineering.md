# Reproduce and maintain Oracle

Use a clean checkout, Python 3.12+ with SQLite and Node 22 or 24. The standard application needs no Node packages. [Full commands](Reference.md#rebuild-and-test) · [Verification history](../VERIFICATION.md) · [Current roadmap](../ROADMAP.md)

## Small checks first

Run from the repository root with disposable storage, no account connections and the optional model off.

```sh
python3 scripts/check_docs.py
python3 -W error -m unittest discover -s tests -p 'test_server.py'
python3 -W error -m unittest discover -s tests -p 'test_stock*.py'
node --test tests/*.cjs
```

The [main workflow](../../.github/workflows/check.yml) covers Linux and Windows plus browser fixtures. Check the [Mac workflow](../../.github/workflows/macos.yml) independently. Cancelled jobs have no passing result. The [publication check](../../check_public.py) inspects staged files locally and history in CI. Review author and committer metadata and the patch before any push.

## What changed

- **26 December 2026** · The original 0.1.0 evaluation covered local simulation, selected evidence and recovery. Its test totals are historical.
- **27–28 December** · The [roadmap](../ROADMAP.md) records later reconstruction and forecast studies. The older 433 unresolved cases are followed by [28 new labels](../STATEMENT16.md), leaving 405. A petition alone does not identify a shareholder payout.
- **30 December** · [Paper quotes](https://github.com/bartytime4life/B.A.R.T.A-Oracle/pull/136), [separate closing history](https://github.com/bartytime4life/B.A.R.T.A-Oracle/pull/137), [due-date scoring](https://github.com/bartytime4life/B.A.R.T.A-Oracle/pull/138) and [per-carrier holds](https://github.com/bartytime4life/B.A.R.T.A-Oracle/pull/139) are in the reviewed tree. These are source changes. Live readiness remains open.

The next changes added [Connections access](https://github.com/bartytime4life/B.A.R.T.A-Oracle/pull/140), the [account switch](https://github.com/bartytime4life/B.A.R.T.A-Oracle/pull/141), [public inputs](https://github.com/bartytime4life/B.A.R.T.A-Oracle/pull/142), [cost comparisons](https://github.com/bartytime4life/B.A.R.T.A-Oracle/pull/143) and [fixed announcement descriptions](https://github.com/bartytime4life/B.A.R.T.A-Oracle/pull/144).

## Capture the interface

Use the optional browser dependencies from the [test reference](Reference.md#rebuild-and-test). On a Linux QA machine with Chromium, choose a new private destination. The test uses disposable accounts and mocked market replies. Never capture the browser address bar or a personal profile.

```sh
shots="$(mktemp -d)" || exit 1
ORACLE_TEST_SHOTS="$shots" ORACLE_TEST_SCREENSHOTS="$shots" python3 tests/ui_smoke.py
```

| Capture | State to inspect | Refresh when |
| --- | --- | --- |
| launch.png | Local overview after the rates chart appears | Navigation or launch changes |
| managed-setup, waiting, plan, stopped | Setup, DEMO-US order, proposal and stop | Limits, labels or lifecycle change |
| keys, real | Empty Connections and synthetic quotes | Provider controls change |
| managed-filled, rejected, backup | One fill, remaining proposals rejected, backup confirmation | Order or storage changes |
| managed-forecasts, ready | Simulated analyst and benchmark results | Evidence, scores or charts change |
| paper, board, paper-settled | DEMO-1, 62% forecast, five of eight filled, final Yes | Fee, settlement or order rules change |
| news-light and news-dark | Fixture contrast and layout | Theme or table changes |

Managed and paper series include 390, 820 and 1360 pixel widths. Inspect at full resolution, crop to the task, strip metadata and provide alt text and fixture captions. Record a SHA-256 for each reviewed binary. Require human review before adding any digest to REVIEWED. Until then use the editable diagrams. A screenshot without evidence of its test state is insufficient.

## What loading every study costs

Measured on December 31, 2026 in Chromium 159 with `scripts/measure_reader.py` and a CPU slowdown, on one cloud computer. The preview was 8.5 MB, 7.4 MB of it study data. Each number is the middle of three loads. No real phone was used.

| Page | Until the first chart | Of that, study data | Memory after cleanup |
|---|---|---|---|
| Desktop, 1360 px | 0.30 s | 0.09 s | 2.8 MB |
| Phone-sized, 390 px | 0.29 s | 0.09 s | 2.8 MB |
| Phone-sized, processor slowed 6 times | 2.0 s | 0.6 s | not measured |

Loading a study only when its page opens could save at most the third column. That is too little for a second way of loading data that the offline preview, a single file, could not use. Measure again if the preview passes 20 MB.

## For every pull request

- [ ] Identify affected guides, in-app help, source links, exact button labels and example output. Rebuild generated assets from source.
- [ ] For data or policy changes preserve original protocols, excluded cases and failed results. State the applicable cohort, data rights and permissions.
- [ ] For interface changes refresh affected diagrams and captures. Inspect light and dark views, narrow layouts, keyboard focus and alt text.
- [ ] Run documentation checks, relevant tests, preview build and staged privacy review. Record failures and skips separately. Retest affected devices.
- [ ] Run `python3 scripts/export_wiki.py ../oracle-wiki-review` from the reviewed checkout with an unused destination. Pass `--revision` with the published source SHA to pin source links. This writes files only. Compare with its current remote history, preserve independent edits and record the reviewed revision. Verify rendered links after an authorized publication.

[Document directory](Directory.md) · [Architecture](Architecture.md)
