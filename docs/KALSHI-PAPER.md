# Kalshi paper orders

Practice buying real Kalshi contracts with pretend money. **Oracle cannot place a real order.** It sends no order, key or account detail to Kalshi. Every paper order needs your approval.

## Place an order

1. Open **Kalshi markets**, load a series and select a contract. Read its rules.
2. Choose **Write paper order**. Pick Yes or No, the number of contracts and the most you'd pay for each. Say why.
3. Choose **Write order**. Oracle fetches the contract, its fee and its current price, then checks your limits. Nothing is bought yet.
4. Review the waiting order and choose **Approve paper order** or **Reject**. It expires after 24 hours, or when the contract closes if that is sooner.
5. After the contract closes, choose **Check results**. Oracle pays out only when Kalshi marks the result final.

Oracle fetches the price again when you approve. It fills nothing if the price is past your limit, the rules changed, or fees rose above the most you approved.

## How a fill is worked out

- You pay the asking price, starting with the cheapest offer, up to five price levels.
- You get only whole contracts that were on offer at your limit or better. The rest is cancelled.
- Fees use the [general taker formula](PREDICTION-LAB.md#explore-a-contract-without-placing-an-order) and the multiplier Kalshi lists for the series. Contracts with another fee type are refused.
- Positions are held to the final result. Selling early and holding both sides are not available yet.

A real order could do worse. Prices may be cached or move before an order arrives, and paper orders do not use up the contracts on offer. Placing the same order twice can count the same offers twice.

## Limits

The account starts with $10,000 of pretend money. Open positions count at cost.

| Limit | Amount |
|---|---|
| One order | 5% of the account |
| One event | 10% of the account |
| All open positions | 50% of the account |
| Net loss in one day | $500, then no new orders until the next day |
| Net loss in seven days | $1,000, then no new orders until older losses pass seven days |

Days follow UTC. Loss limits count settled results. **Stop paper trading** cancels waiting orders and blocks new ones until you resume. Results still settle while stopped. Refused orders are recorded with the reason.

## Records and backups

Orders are saved in `kalshi-paper.sqlite3`, in the same [folder as the main ledger](STORAGE.md#start-and-stop). The file is created when you first open the page. It is not encrypted. Every record is linked to the one before it and checked each time. This finds accidental edits, but the computer's owner could still rewrite the file.

**Back up paper orders** saves a checked copy in the `backups` folder. The main ledger's backup button does not include paper orders. To restore, stop Oracle, move the current file aside, and copy the backup into its place as `kalshi-paper.sqlite3`.

Kalshi's [Developer Agreement](https://kalshi.com/developer-agreement) allows storing data for your own trading on Kalshi, but not sharing it. Keep this file and its backups private, and never add them to the public repository.

## What the results mean

A paper profit does not show that a strategy works. Results need enough settled orders, on different events, under rules fixed in advance. The page does not judge strategies yet.

## Test without contacting Kalshi

```sh
python3 -W error -m unittest discover -s tests -p 'test_kalshi*.py'
python3 tests/ui_smoke.py
```

The tests use made-up contracts and prices.
