"""What the managed account has to beat: a plain mix that follows a fixed rule, and one index fund.

Both are worked out from the prices already saved in the ledger. They start with the same amount at
the same prices, and pay the same spread and fees. Nothing here can see or change an order.
"""
from __future__ import annotations

from datetime import date

from holdings import Holdings
import stock_prices as market

GOAL = {"grow": 90, "balance": 60, "protect": 30}  # Most that may go into stock funds, in percent
US_SHARE = 70                                      # Of the stock part, when both kinds are allowed
SPARE = 1                                          # Percent left for rounding and price moves
DRIFT = 5                                          # Rebalance when a fund is this many points off
TILT = (2, 10)                                     # Half a point per point of extra chance, 10 at most
COST = 0.05                                        # Percent of any amount bought or sold, for scoring the AI


def mix(setup, falls) -> dict:
    """Percent of the account per fund. The rest is cash. The same setup always gives the same mix."""
    allowed, most = setup["funds"], 100 - setup["reservePct"] - SPARE
    stocks = [f for f in ("us", "world") if f in allowed]
    stock = min(GOAL[setup["goal"]], 10 + 10 * setup["years"], most) if stocks else 0

    def split(stock, bonds):
        us = stock if stocks == ["us"] else 0 if "us" not in stocks else round(stock * US_SHARE / 100)
        return {"us": us, "world": stock - us, "bonds": bonds}

    def loss(weights):
        return sum(weights[f] * falls[f] for f in weights)
    bonds = most - stock if "bonds" in allowed else 0
    # Keep the assumed loss in a very bad market inside what the owner can accept.
    while loss(split(stock, bonds)) > setup["maxLossPct"] * 100:
        if stock:
            stock -= 1
            bonds = most - stock if "bonds" in allowed else 0
        else:
            bonds -= 1
    return {f: w for f, w in split(stock, bonds).items() if f in allowed}


def tilt(probability, usual) -> int:
    """Points to add to or take from a fund's share. This rule sets the size, never the AI."""
    per, most = TILT
    return max(-most, min(most, int((probability - usual) / per)))


def _index(account, mark, _weights):
    """Put all cash into the US fund. Never sell."""
    quote = mark["quotes"].get("us")
    if quote and not quote["halted"] and account.cash >= quote["ask"]:
        account.trade("us", "buy", account.cash // quote["ask"], quote["ask"], mark["day"])


def _rebalance(account, mark, weights):
    """Go back to the fixed mix, but only once a fund has moved DRIFT points away from it."""
    quotes, equity = mark["quotes"], account.worth(mark["quotes"])
    live = {f: w for f, w in weights.items() if f in quotes and not quotes[f]["halted"]}
    have = {f: account.held.get(f, [0])[0] for f in live}
    if not any(abs(have[f] * quotes[f]["bid"] * 100 - w * equity) > DRIFT * equity for f, w in live.items()):
        return
    want = {f: equity * w // 100 // quotes[f]["ask"] for f, w in live.items()}
    for fund in live:
        if want[fund] < have[fund]:
            account.trade(fund, "sell", have[fund] - want[fund], quotes[fund]["bid"], mark["day"])
    for fund in live:
        shares = min(want[fund] - have[fund], account.cash // quotes[fund]["ask"])
        if shares > 0:
            account.trade(fund, "buy", shares, quotes[fund]["ask"], mark["day"])


def follow(marks, start, weights, rule) -> list:
    """The account value at each saved price under one rule. It trades only when the market was open."""
    account, line = Holdings(start), []
    for mark in marks:
        for action in mark["actions"]:
            account.act(action, mark["quotes"])
        if market.is_open(mark["time"]):
            rule(account, mark, weights)
        account.check(start)
        line.append(account.worth(mark["quotes"]))
    return line


def drop(line, start) -> float:
    """Largest fall from the best point so far, in percent."""
    best, worst = start, 0.0
    for value in line:
        best = max(best, value)
        worst = max(worst, 100 * (best - value) / best)
    return round(worst, 2)


def compare(marks, setup, falls) -> dict:
    """The account beside both yardsticks, with one point for each day prices were checked."""
    start, weights = setup["dollars"] * 100, mix(setup, falls)
    rows = {"account": [m["equity"] for m in marks]}
    for name, rule in (("mix", _rebalance), ("index", _index)):
        try:
            rows[name] = follow(marks, start, weights, rule)
        except ValueError:
            pass  # A split reported late. The page says that this comparison is missing.
    last = {m["day"]: i for i, m in enumerate(marks)}
    return {"weights": weights, "drift": DRIFT, "days": list(last),
            "span": (date.fromisoformat(marks[-1]["day"]) - date.fromisoformat(marks[0]["day"])).days if marks else 0,
            "rows": {name: {"end": row[-1] if marks else start, "drop": drop(row, start),
                            "line": [row[i] for i in last.values()]} for name, row in rows.items()}}
