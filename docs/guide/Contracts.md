# Read and simulate a Kalshi contract

| Mode | User action | Boundary |
| --- | --- | --- |
| Public viewer | **Load markets**, select an event and contract, **Load bids** | Manual public requests. Check the rule, unit, date, close and resolution separately. |
| Paper orders | **Write paper order**, enter side, count, maximum price and reason, then **Write order** | Saves a waiting order locally. **Reject** ends it. **Approve paper order** rechecks the rules, fees and available prices. |
| Linux balance | Optional separate read-only connection | No account is required for the first two modes. No private checks belong in a tutorial. |

A bid is what someone offers to pay. In a complementary binary book, a No bid of 76.5¢ implies a Yes ask of 23.5¢. Depth is the quantity offered. The contract rule decides whether equality counts. Read that rule before linking a Yes probability from a forecast locked earlier.

## Worked example

Use the synthetic **DEMO-1** fixture in [check_paper_orders](../../tests/ui_smoke.py). It is a test case, not a ticker to request from a provider. An earlier practice forecast says 62% Yes. Ask for eight Yes contracts with a 23.5¢ limit. Only five are available at that price. Approval fills five and cancels three. The first **Check results** waits. The fixture then supplies a final Yes. The test expects one settlement and a $3.76 net gain after modeled charges. This illustrates accounting only.

The paper desk starts with 10,000 pretend dollars. Exposure limits are 5% on one order, 10% per event and 50% across open positions. **Stop paper trading** cancels waiting orders and blocks new ones. Existing positions can still settle. No early sale is modeled. Use **Back up paper orders** separately.

A practice observation does not qualify a strategy. Review [the locked scoreboard criteria](../KALSHI-PAPER.md), [weather matching](../KALSHI-WEATHER.md) and [NYH1 protocol](../NYC-HIGH-PROTOCOL.md). Even a paper pass grants no trading authority.

[Viewer reference](../KALSHI.md) · [Paper ledger tests](../../tests/test_kalshi_paper.py) · [Forecast journal](Forecasts.md)
