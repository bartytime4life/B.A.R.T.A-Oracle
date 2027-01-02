# Practice a managed account

Start with [a clean session](Start.md). Choose **Managed account**. On Linux desktop choose **Invented prices**. The standard app already uses invented prices.

1. Set a pretend amount of 25,000, keep all fund categories selected and review the goal, years, largest acceptable loss and reserve. Choose **Create account**. Look for DEMO-US and an invented-price notice. The limits are fixed for this run. **Start over** closes it and retains its history.
2. Choose **Make a plan**. Compare the proposed mix with the plain mix. Check estimated costs, the reserve and the loss scenario. An empty plan may be appropriate when changes are small. No order exists yet.
3. For a reproducible manual alternative, under **Write your own order** choose DEMO-US, Buy, 20 shares and the displayed limit. Enter a test reason and choose **Write order**. The [browser fixture](../../tests/ui_smoke.py) uses Monday at 10 AM New York time. On a closed market expect approval to be unavailable.
4. Review **Waiting for you** and choose **Reject**. If testing an approval separately, create another order and use **Approve paper order** during a valid session. Recheck the price, actual filled quantity and fees. A stale quote, halt or worse price can prevent a fill. Unfilled quantity is cancelled.
5. Use **Check prices** to compare the account, a rule-based mix and an index fund over matching dates. Compare losses as well as returns. Then choose **Stop account**. Outstanding orders are cancelled. Check **Resume account** is offered and leave it stopped.

![A written order waits for a human. Rejection ends it. Approval rechecks limits. A stop cancels waiting orders.](art/orders.svg)

## When the real-price setup asks for a key

In the Linux desktop app, open **Managed account → Real prices → Add or change price keys**. This opens **Connections**. An **Add key** button means setup is still needed. Return to **Managed account** and check the price selection before continuing. For a practice run, use **Invented prices** and leave key setup alone. [Real-price fixture](../../tests/ui_smoke.py) · [Provider setup](../MANAGED.md#real-prices)

## Which prices count?

| Input | Used for | What was verified |
| --- | --- | --- |
| Invented fund series | Paper setup, plans, accounting and simulated forecasts | [Ledger](../../tests/test_stock_paper.py) and [plan tests](../../tests/test_stock_plan.py) |
| Alpaca on Linux desktop | Separate account, displayed quotes and local simulated fills | [Fixture tests](../../tests/test_stock_alpaca.py). No live access verified here |
| Alpaca's practice account, off by default | A second, pretend copy of the orders you approve | [Tests with an invented Alpaca](../../tests/test_practice_orders.py). No live access verified here |
| EODHD on Linux desktop | Analyst evidence and close-based scoring, separate from order quotes | [Outcome logic](../../stock_evidence.py) and [forecast tests](../../tests/test_stock_forecasts.py). Live verification pending |

The engine limits one buy to 25% of account value and checks the cash reserve and stress scenario. Loss limits can prevent a buy while allowing a sale. A manual stop is stronger. The spread, sale fees, thin depth and stale prices matter. A loss limit cannot guarantee a realized loss ceiling.

[Account rules and backups](../MANAGED.md) · [AI evidence](Forecasts.md) · [Kalshi practice](Contracts.md)
