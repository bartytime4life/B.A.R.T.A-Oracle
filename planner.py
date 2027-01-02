"""The proposed plan. Ordinary arithmetic turns the plain mix and the saved forecasts into orders.

The AI only supplied a chance. The size of a change comes from baseline.tilt, and every limit is
applied here and again by the ledger. Nothing here can write or approve an order.
"""
from __future__ import annotations

from datetime import date

import baseline
from holdings import sale_fees

RECENT = 7   # Days a forecast may shape a plan
SMALL = 2    # Points. Smaller changes are not worth their cost.
SLACK = 5    # Tenths of a percent a limit price allows past the current one
FIELDS = {"lines", "orders", "notes", "cost", "bad", "badMost", "tilted", "small"}  # What a saved plan holds


def limit(side, q) -> int:
    return -(-q["ask"] * (1000 + SLACK) // 1000) if side == "buy" else max(1, q["bid"] * (1000 - SLACK) // 1000)


def views(rows, funds, today) -> dict:
    """The newest recent forecast for each fund. "No view" also counts, and clears an older one."""
    found = {}
    for f in rows:  # Newest first
        if f["fund"] in funds and f["fund"] not in found:
            if (date.fromisoformat(today) - date.fromisoformat(f["day"])).days <= RECENT:
                found[f["fund"]] = f
    return found


def targets(setup, falls, tilts) -> dict:
    """The plain mix plus each tilt, cut back until the reserve and the acceptable loss both hold."""
    share = {f: max(0, w + tilts.get(f, 0)) for f, w in baseline.mix(setup, falls).items()}
    most = 100 - setup["reservePct"] - baseline.SPARE

    def cut(funds):
        # Take from the fund with the weakest forecast. On a tie, from the larger share.
        share[min((f for f in funds if share[f]), key=lambda f: (tilts.get(f, 0), -share[f]))] -= 1
    while sum(share.values()) > most:
        cut(share)
    while sum(share[f] * falls[f] for f in share) > setup["maxLossPct"] * 100:
        cut([f for f in share if f != "bonds" and share[f]] or share)
    return share


def propose(setup, policy, quotes, held, cash, rows, today, blocked="") -> dict:
    """What would change, why, what it costs and what could go wrong. Money is in cents."""
    falls, equity = policy["falls"], cash + sum(n * quotes[f]["bid"] for f, (n, _) in held.items())
    seen = views(rows, setup["funds"], today)
    tilts = {f: v["tilt"] for f, v in seen.items()}
    plain, goal = baseline.mix(setup, falls), targets(setup, falls, tilts)
    risk = sum(n * quotes[f]["bid"] * falls[f] for f, (n, _) in held.items())
    left, orders, notes, lines = cash, [], [], []
    if blocked:
        notes.append(blocked)
    wanted = []
    for fund in goal:
        if fund not in quotes:
            continue
        q, have = quotes[fund], held.get(fund, [0])[0]
        now = have * q["bid"] * 100 / equity
        lines.append({"fund": fund, "now": round(now, 1), "plain": plain[fund], "target": goal[fund],
                      "tilt": tilts.get(fund, 0), "forecast": seen[fund]["id"] if fund in seen else None})
        if q["halted"]:
            notes.append("One fund is halted, so it is left alone.")
        elif abs(now - goal[fund]) >= SMALL:
            wanted.append((fund, q, have, equity * goal[fund] // 100 // q["ask"] - have))
    trimmed = False
    for fund, q, have, change in sorted(wanted, key=lambda w: w[3] > 0):  # Sales first
        buying = change > 0
        most, shares = limit("buy" if buying else "sell", q), abs(change)
        caps = {"wanted": shares}  # What each limit allowed, so the owner can see what cut the order
        if buying:
            # Only cash on hand counts. Money from a sale in this plan is used by the next plan.
            caps |= {"order": equity * policy["orderPct"] // 100 // most,
                     "cash": (left - -(-equity * setup["reservePct"] // 100)) // most,
                     "loss": (equity * setup["maxLossPct"] - risk) // (most * falls[fund])}
            room = min(caps["order"], caps["cash"], caps["loss"])
            room = 0 if blocked else max(0, room)
            trimmed |= room < shares and not blocked
            shares = min(shares, room)
            left -= shares * most
            risk += shares * most * falls[fund]
        if not shares:
            continue
        fees = 0 if buying else sale_fees(shares, shares * q["bid"], today)
        orders.append({"fund": fund, "side": "buy" if buying else "sell", "shares": shares, "limit": most, "caps": caps,
                       "amount": shares * q["ask" if buying else "bid"],
                       # Shares count at the selling price, so a purchase loses the whole gap at once.
                       "cost": shares * (q["ask"] - q["bid"]) if buying else fees,
                       "forecast": seen[fund]["id"] if tilts.get(fund) else None})
    if trimmed:
        notes.append("One order may use a quarter of the account at most, and only cash you have now. "
                     "Make another plan after these orders for the rest.")
    after = {f: held.get(f, [0])[0] for f in quotes}
    for o in orders:
        after[o["fund"]] += o["shares"] if o["side"] == "buy" else -o["shares"]
    bad = sum(n * quotes[f]["bid"] * falls[f] for f, n in after.items()) // 100
    for row in lines:
        row["after"] = round(after[row["fund"]] * quotes[row["fund"]]["bid"] * 100 / equity, 1)
    return {"lines": lines, "orders": orders, "notes": list(dict.fromkeys(notes)), "cost": sum(o["cost"] for o in orders),
            "bad": bad, "badMost": equity * setup["maxLossPct"] // 100, "tilted": any(tilts.values()),
            "small": SMALL}
