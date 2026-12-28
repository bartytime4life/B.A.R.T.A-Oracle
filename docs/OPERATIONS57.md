# Phase 57 · Forecast operations

Research remains **ABSTAIN**. Enable recurring operation only with the operator's explicit approval. The [registered protocol](FORWARD55-PROTOCOL.md) and earlier [station recovery instructions](CONTINUITY56.md) remain in force. The progress display is descriptive. It does not confer execution authority.

## Evidence flow

```mermaid
flowchart TD
  A["Manual NWS check or approved timer"] --> B["Check time and exclusive writer"]
  B --> C["Record source edition and UTC receipt"]
  C --> D["First eligible lock for each lead"]
  C --> E["Check coverage and full climate report"]
  D --> F["Append-only journal"]
  E --> F
  F --> G["Replay and separate both 365-day blocks"]
  G --> H["Human review · ABSTAIN"]
  J["Public first releases and projections"] --> K["Context only"]
  L["Public historical comparison"] --> M["Optional local question ranking"]
```

## Linux checks

Use the same checkout and private home as the launcher. Close the prior server before switching versions. Keep the installation on a clean reviewed revision. Do not upgrade in the middle of a collection. Stop the optional timer first. Preserve the journal and its last verified backup outside Git.

```sh
/usr/bin/python3 -I -B scripts/desktop_check.py
/usr/bin/python3 -E -s -B field55.py status
/usr/bin/python3 -E -s -B field55.py verify
/usr/bin/python3 -E -s -B field55.py collect --weather-only
```

The final command is one public check. An eligible new forecast becomes permanent. A timer or watch requires explicit confirmation. Health offers separate consent for generic desktop alerts. Inspect user timer status after login and resume. If the desktop service is unavailable its state is unknown. An explicit negative time synchronization signal stops a new collection. Unknown synchronization remains visible. An elapsed-time mismatch exceeding five seconds rolls back the affected group. No simulated clock can create a genuine forecast.

Next-day weather is recorded during 04:00–12:00 Eastern for exploration and 14:00–18:00 Eastern for the primary test. The closing instants are excluded. The unique primary event is the daily maximum strictly above 60°F. Closed windows are counted from the first monitored run. Absence of a recorded request is distinguishable from unsuccessful requests. Check before midnight ending the target day and keep gaps within 65 minutes until the first complete climate report. Sleep can cause irrecoverable missing evidence.

## Evaluation

Count the first 365 qualifying afternoon dates and the following 365 separately. Include both Yes and No outcomes. Require at least 40 of each and 45 per season in each block. Do not replace a failed block with a favorable rolling interval. Preserve disputed outcomes and invalidate any earlier analysis affected by a correction. Record any change to cohort membership for review. Never tune on interim results.

The screen requires a Brier improvement of at least 0.01 and negative upper bounds on paired Brier and log loss differences against both seasonal and pooled benchmarks. Review and independent replication are mandatory. The other thresholds and lead are descriptive. Drift warrants investigation only.

## Independent reproduction

Run `node scripts/replay57.cjs` from the checkout. The second implementation reads only the historical public weather and macro files. It uses a separate solver and triangular covariance via overlapping window totals. It evaluates only the two existing CPI development panels and the historical weather exercise. The raw threshold is a classification comparator. Use the same-month frequency as the probability comparator. Use `python3 scripts/verify_forward55.py` for the separate SciPy check.

## Dated macroeconomic context

[Supplemental figures](../evidence/details57.json) share the exact release identities and publication dates in [the context registry](../evidence/forward55-context.json). They include 12-month CPI and PPI comparisons, fuel and nonfuel imports, wage changes, and policymakers' projections. No historical local receipt clock was available. The extracted facts have a separate digest. Treat annual figures, monthly changes and projections distinctly. The public agency sources are the [BLS](https://www.bls.gov/opub/copyright-information.htm) and the [Federal Reserve Board](https://www.federalreserve.gov/disclaimer.htm).

Use dated release archives if available. The [public time series service](https://www.bls.gov/developers/api_signature.htm) can supply current series for cross-checking but cannot prove first publication. Never replace a missing original edition with a current series. Do not bypass a denial or register an account automatically.

The expansion indicators in News, carrier-specific histories in Physical economy and the separate investment-to-revenue study remain outside these experiments. The latter requires its own evidence receipt before analysis. No business filing or forecast journal is sent to a language model.
