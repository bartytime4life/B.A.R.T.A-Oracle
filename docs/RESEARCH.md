# Research notebook · 26 December 2026

For subsequent tests, read the [study register](guide/Studies.md). The original experiment and verdict below are preserved.

## An experiment worth losing

Question · Does knowing whether the last 10-year Treasury par yield rose improve the probability assigned to a rise at the next observation?

The initial window included 58 dates from October through December 24. We subsequently expanded the retrospective analysis using the same rules to all 246 observations from January 2. For each target starting at date 13, use only earlier observations. A rise is a strictly higher reported par yield. Flat and lower observations count as zero. The comparison uses the same target and horizon for both models.

- Baseline probability is (past rises + 1) / (past changes + 2).
- The conditional model uses the same formula for past transitions whose first state matches the most recently observed direction. It estimates two transition probabilities with independent uniform Beta priors.
- Each outcome contributes (probability − binary outcome)². Lower mean error is better. Accuracy at a 0.5 threshold is secondary because it discards confidence.
- The target is a published yield, with no assumption of a tradable quote. A bond's holding-period return depends on its actual cash flows, prices and trading costs. No investable benchmark follows from the yield difference.

The conditional forecast scored **0.259404** and the frequency baseline **0.251037** on 46 outcomes. The difference of about 0.00837 favors the simpler baseline. The conditional threshold accuracy was 52.17%. A second calculation in Python reproduced both Brier scores. These are descriptive results on one short dated extract, subject to hindsight in the choice of idea, unknown revisions and dependent observations. Retain the baseline for comparison. There is insufficient evidence to use either forecast for allocation.

On the expanded window the conditional model scored **0.256987** against **0.253225** for past frequency across 234 outcomes. Both calculations again agreed with an independent implementation. The two windows overlap. Adding earlier data after seeing the original result is a sensitivity check only. Neither result is prospective.

A prospective repeat should freeze the target, data version, code, loss function and stopping rule before collecting the next unseen release. Timestamp every submitted probability before the next public observation. Retain missed publications as missing. Compare paired errors with intervals that respect serial dependence. Record any monitoring or repeated selection. Early termination only for integrity or operational failures, recorded separately from a research win.

## Wealth paths

The simulator is a sensitivity analysis. Defaults do not describe the owner's finances or represent expected returns. All fields are editable. Rates are annual decimals internally. Each path uses an independent sequence of pseudo-random normal shocks from the same seeded stream. For annual arithmetic growth assumption g, annual log volatility s, monthly shock Z, fee f and flat annual tax drag d, the monthly growth factor is

```text
exp((log(1+g) − s²/2)/12 + s Z / sqrt(12)) × (1−f)^(1/12) × (1−d)^(1/12)
```

Apply this to the invested balance, then add monthly deposits and subtract withdrawals. Track unpaid withdrawals at the zero floor. The noninvested cash reserve remains nominally fixed and unavailable for withdrawals. Divide the final total by (1 + inflation)^years to report purchasing power.

- The fan chart uses empirical 10th, median and 90th percentiles of real balances at each year. A percentile line can cross between different paths. The target frequency counts only terminal balances at or above the real goal.
- The nominal loss test compares ending total wealth against total deposits including initial cash, less **funded** withdrawals. A depleted path can also miss planned payments. Inspect both measures. A path can miss withdrawals and later recover.
- Fee drag compares paired paths with and without the fee in terminal purchasing power, including lost compounding. The tax field is a flat drag on all assets invested. It cannot represent actual basis, tax lots, dividends, gain realization or jurisdiction.
- For sequence stress, multiply the chosen month's invested return factor by 0.70 before that month's flow. Compare means at termination using identical shocks. Drawdowns and underwater months describe a unit invested continuously with no reserve or additional flows. The longest dip includes unfinished observations.
- Lognormal independent shocks omit volatility clustering, structural breaks, job loss, unstable correlations and unexpected tax or spending changes. A low simulated loss frequency cannot bound actual losses. Run stress assumptions before drawing conclusions. There is no personalization or recommendation.

## Evidence and the investment council

The council presents ten rule-based reviews of one Treasury source. Evidence counts once. The risk veto arises from missing execution and account evidence. The browser assistant uses local keyword routing for a few calculations. Its refusal to place orders is structural. The server exposes no live execution code. External texts, model output and imported labels never become API calls. Absence of verifiable account data means personal performance questions receive ABSTAIN.

The optional Qwen path is deliberately narrow. With a locally installed open-weight `qwen3:8b`, use the [Ollama local-only setting](https://docs.ollama.com/faq) and restart the Ollama service. Confirm its log shows cloud disabled and that the model is already installed. Keep the service on 127.0.0.1. Only then launch Oracle with the opt-in variable set in the app process.

Windows PowerShell

```powershell
$env:ORACLE_LOCAL_QWEN = '1'
py -3 oracle.py
Remove-Item Env:ORACLE_LOCAL_QWEN
```

Linux or macOS

```sh
ORACLE_LOCAL_QWEN=1 python3 oracle.py
```

Select **Request local Qwen review**. Oracle submits a fixed instruction, four candidate questions and a selected public 2Y, 10Y and 30Y yield observation to [Ollama generate](https://docs.ollama.com/api/generate) on loopback. It uses a [structured response](https://docs.ollama.com/capabilities/structured-outputs), a small context and zero keep-alive. The only accepted result is one prewritten question key. Oracle displays the corresponding text and records the evidence digest. The assistant never forwards free text, portfolio records or CSVs. The app cannot verify a local service's configuration or model provenance. A live model run is unverified. Disable the variable to revert to the deterministic path. Do not treat this selector as independent confirmation or a financial language model benchmark.

## Why the replay has a disclosure clock

The supplied [Reddit reference](https://www.reddit.com/r/TrumpsTrades/comments/1yoxagt/) prompted an experiment about delayed public information. A discussion post supplies an idea only. The [House Ethics calculator](https://ethics.house.gov/periodic-transaction-report-calculator/) distinguishes awareness from transaction dates and describes deadlines for covered transactions. The [Clerk's disclosure notice](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewSearch) lists restrictions including commercial use. This build contains no member reports, names or copy-trading signal. Resolve permitted uses before any proposed integration.

In the fictional example, place the event at a selected close. Make it visible after a configurable number of synthetic sessions. The first hypothetical copy pays the following open. Both comparisons exit at the same close 20 sessions after disclosure and pay 10 basis points on each side. The original close is a hindsight reference. No original fill or exact public trade price is presumed. Even a zero reporting delay retains an overnight gap. The exercise shows the combined effect of unequal holding periods and delayed access, without inferring a causal effect.

## Research behind the safeguards

- [Harvey, Liu and Zhu, *… and the Cross-Section of Expected Returns*](https://www.nber.org/papers/w20592) motivates tracking unsuccessful attempts and adjusting multiple comparisons. The app's five-rule family does not cover arbitrary later parameter searches.
- [NBER working paper 35431 on agentic asset-pricing systems](https://www.nber.org/papers/w35431) discusses pretrained knowledge contamination and the difference between explaining a contemporaneous outcome and forecasting it. Oracle keeps language models out of historical decision scoring.
- [USDA Wheat Outlook, March 11, 2022](https://ers.usda.gov/publications/103489) and [USDA ERS on farm-to-retail pricing, July 10, 2023](https://ers.usda.gov/amber-waves/2023/july/ers-data-products-show-food-at-home-price-inflation-from-producers-to-consumers) inform the Kansas map. Each link carries its own counterargument. This is a mechanism to investigate, with no identified beneficiary or issuer earnings effect.
