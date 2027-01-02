# Trace a record

![The local browser calls Python on loopback. Python manages separate ledgers, optional data requests and the optional analyst.](art/architecture.svg)

## Follow a request

1. The [standard launcher](../../oracle.py) selects a private home, opens a loopback port and creates a temporary session. The [browser shell](../../web/index.html) loads local scripts. The [controller](../../web/app.js) renders available workspaces. The [offline builder](../../build_preview.py) instead embeds local assets and disables network connections.
2. The server checks the session and request origin. A LAB confirmation reaches [core](../../core.py). A managed order reaches [StockPaper](../../stock_paper.py). A contract goes to [PaperOrders](../../kalshi_paper.py). An earlier forecast can be copied into a contract record without changing the journal.
3. Optional feeds have distinct roles. The [news desk](../../news.py) reads manually selected sources. [Alpaca](../../alpaca.py) supplies quote inputs for simulated execution. [Practice orders](../../practice_orders.py) can send an order the owner approved to Alpaca's practice account through a [separate helper](../../alpaca_orders.py). [EODHD](../../eodhd.py) supplies analyst price history. [Analyst code](../../analyst.py) handles evidence and model replies. Browser fields must never receive provider secrets.
4. The [study loader](../../discovery.py) can withhold a damaged study in the local server. The offline build requires a complete bundle. Diagnose the named study first. An unavailable panel is missing evidence, never a zero result.

## Evidence contract

| Record | Fields to preserve | Audit question |
| --- | --- | --- |
| Daily price import | Series name, declared source, usage rights, as-of date, original text and digest | Were date order and price relationships checked? A valid file cannot prove its license. |
| Forecast | Case, rule, cohort, cutoff, model version, probability and source | Was each observation available at lock time? |
| Outcome | Effective date, publication or receipt time, revision and resolution source when available | Was a revised value substituted for the first release? |
| Paper record | Side, quantity, limit, approval, outcome, charge and linked receipt where applicable | Can the observed cash movement be reproduced? |

Keep UTC instants distinct from New York trading dates and observation dates. Preserve withdrawn and unresolved rows. Compare the same eligible rows on both sides of a test. The [source register](../SOURCES.md), [filing index](../FILINGS.md) and [ledger reference](../STORAGE.md) contain the source-specific details.

[Recovery map](Recovery.md) · [Engineering](Engineering.md)
