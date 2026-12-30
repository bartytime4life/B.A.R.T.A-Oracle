# What did we know at the time?

![Lock a rule and dated probability before the cutoff. Wait for a sourced outcome, then compare paired scores. Missing evidence stays unresolved.](art/forecast.svg)

## Try a practice forecast

In **Forecast journal**, choose the practice cohort, give a unique case name, define an unambiguous Yes condition, set a UTC cutoff at least one minute ahead and before disclosure and enter 70%. Record the model version. Lock the forecast before seeing a quote. Add an optional benchmark before cutoff. Inspect the saved entry. Do not edit a bad call away. After the cutoff record the sourced outcome or leave it unresolved. [Journal rules and examples](../PREDICTION-LAB.md)

For a Yes outcome the squared error is (0.70 − 1)² = 0.09. A 50% baseline scores 0.25. For No the same forecast scores 0.49. Lower is better. Compare the same resolved cases, report exclusions and inspect calibration across groups. One win says little. A forecast error and an order profit measure different things.

## Local analyst

![The analyst checks dated inputs and supporting sources before comparing probability error and portfolio impact.](art/analyst.svg)

For **Real prices**, review the [test terms](../MANAGED.md#ask-the-ai) before enabling the analyst. The first lock starts the weekly record. Only if you intend to start that record, check **I understand that this test cannot be changed afterwards** and choose **Lock this test**. Leave it unlocked for a walkthrough. Invented prices do not require this commitment.

**Turn the AI on** saves the choice for this account across restarts. Check the local Ollama and qwen4:35b-a3b status. Oracle does not install them. For real prices, use **Ask the AI** on the first trading day of the week between 9:30 AM and 4 PM New York time. Check **Next** if it is disabled. Open **Missed weeks** to inspect gaps by fund. A missed opportunity stays missing, even if the computer was off. Invented prices have no weekly restriction. [Timing rules](../MANAGED.md#a-fixed-day) · [Weekly tests](../../tests/test_stock_weekly.py)

During eligible market hours **Ask the AI** refreshes Treasury yields and Federal Reserve announcements when the half-hour cache expires. Inference is local, but refreshing those public inputs requires a connection. A failed load saves no forecast. Leave the analyst off for offline practice.

Oracle translates recognized announcement titles into fixed descriptions and dates. Unrecognized titles become “another announcement”. Keep the original source available for human review. [Evidence handling](../../stock_evidence.py)

The optional model is off by default. The [evidence builder](../../stock_evidence.py) supplies dated information, including prior fund history and eligible context. Require cited sources and an opposing case. Missing support, invalid output or a chance too close to the prior can yield **no view**. A [fixed planner](../../planner.py) applies limits. The model cannot size, approve, resume or route orders. Live model qualification is [pending](https://github.com/bartytime4life/B.A.R.T.A-Oracle/issues/134).

On the real-price paper account, the forecast day’s close is excluded from inputs. It becomes the starting mark when scoring. Use the due-day close and eligible distributions. A missing due close normally delays scoring. After ten later closes the implementation treats the missing session as an unexpected closure and uses the first later close. Flag that assumption when auditing. Separate overlapping windows from independent evidence. [Forecast source](../../stock_forecasts.py) · [Scoring rules](../MANAGED.md#ask-the-ai)

### Read both scores

After the due day choose **Check prices**. The question covers 21 trading days including dividends. **Error** uses a 0–100 scale here, so the journal example above would read 9 for a Yes. Compare it with the usual rate on the same cases. **Against the plain mix** estimates the change in account value from the proposed weights after modeled costs of 0.05% each way. It does not measure executed profit. Group overlapping horizons together. A fund missing from the day's questions can exclude a comparison if its weight would change.

## Keep the experiments separate

- A replay reconstructs the past. Revised data, later issuer selection and repeated comparisons can leak future information.
- A forward lock preserves the rule, forecast and receipt before resolution. Missed days remain missing. The [weather protocol](../FORWARD55-PROTOCOL.md) requires 365 primary resolutions, seasonal and outcome coverage, paired score gates, a disjoint replication and independent review.
- A simulation checks accounting. Fees, spread and available quantity can change outcomes even with a well-calibrated probability.

Keep the 2016+ research holdout sealed. Never substitute an attractive retrospective result for prospective validation. [Study register](Studies.md) · [Data boundaries](Architecture.md)
