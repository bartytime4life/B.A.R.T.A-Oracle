"""Results by strategy, and whether one has passed the paper test. Reads tickets and changes nothing."""
from __future__ import annotations

from math import sqrt
from statistics import NormalDist, fmean, pvariance

# The proof test, confirmed by the owner on December 29, 2026. Change it here. Locking a strategy's rules saves these numbers with them,
# so a later change applies only to rules locked after it.
PROOF = {"events": 200, "confidencePct": 95, "dropPct": 15}


def valid(proof) -> bool:
    return (isinstance(proof, dict) and set(proof) == set(PROOF) and all(type(v) is int for v in proof.values())
            and proof["events"] >= 2 and 50 <= proof["confidencePct"] <= 99 and 1 <= proof["dropPct"] <= 100)


def key(name: str) -> str:
    """Spelling variants in case or spacing are one strategy."""
    return " ".join(name.split()).casefold()


def _spread(ticket) -> float:
    """Spread of one result if the price paid, fees included, were exactly fair."""
    each = ticket["paid"] / (ticket["filled"] * 1_000_000)
    return ticket["filled"] * 1_000_000 * sqrt(max(0.0, each * (1 - each)))


def _drop(settled) -> int:
    """Largest fall of the running result from its best point so far, in ledger order."""
    results = {}
    for ticket in settled:  # Orders in one contract settle together.
        results[ticket["settledSeq"]] = results.get(ticket["settledSeq"], 0) + ticket["net"]
    total = best = worst = 0
    for _, net in sorted(results.items()):
        total += net
        best = max(best, total)
        worst = max(worst, best - total)
    return worst


def _test(tickets, lock, tries, start) -> dict:
    """Judge only orders written after the rules were locked. One event is one result."""
    proof = lock["proof"]
    tickets = [t for t in tickets if t["id"] > lock["seq"]]
    settled = [t for t in tickets if t["state"] == "settled"]
    unfinished = {t["market"]["event"] for t in tickets if t["state"] == "filled"}
    events = {}
    for ticket in settled:
        if ticket["market"]["event"] not in unfinished:
            events.setdefault(ticket["market"]["event"], []).append(ticket)
    nets = [sum(t["net"] for t in group) for group in events.values()]
    n, mean, low, high = len(nets), None, None, None
    if n >= 2:
        mean = fmean(nets)
        # A run of small wins has almost no spread of its own, which would hide a rare large loss.
        # Use the spread a fair price implies when that is larger. Orders on one event move together.
        fair = fmean(sum(map(_spread, group)) ** 2 for group in events.values())
        z = NormalDist().inv_cdf(1 - (1 - proof["confidencePct"] / 100) / (2 * tries))
        reach = z * sqrt(max(pvariance(nets) * n / (n - 1), fair) / n)
        mean, low, high = round(mean), round(mean - reach), round(mean + reach)
    drop, most = _drop(settled), start * proof["dropPct"] // 100
    checks = {"events": n >= proof["events"], "profit": low is not None and low > 0, "drop": drop <= most}
    if not checks["drop"]:
        state = "failed"
    elif not checks["events"]:
        state = "collecting"
    else:
        state = "passed" if checks["profit"] else "unproven"
    return {"state": state, "checks": checks, "events": n, "mean": mean, "low": low, "high": high,
            "drop": drop, "dropLimit": most, "proof": proof, "tries": tries,
            "rules": lock["rules"], "locked": lock["time"]}


def scoreboard(rows, locks, tries, start) -> list:
    """`rows` are all tickets, oldest first. `locks` holds the latest rules by strategy key."""
    groups, names = {}, {}
    for ticket in rows:
        groups.setdefault(key(ticket["strategy"]), []).append(ticket)
        names.setdefault(key(ticket["strategy"]), ticket["strategy"])
    for name, lock in locks.items():
        groups.setdefault(name, [])
        names[name] = lock["strategy"]
    result = []
    for name, tickets in groups.items():
        settled = [t for t in tickets if t["state"] == "settled"]
        count = sum(t["filled"] for t in settled)
        states = [t["state"] for t in tickets]
        result.append({
            "strategy": names[name], "written": len(tickets),
            "counts": {state: states.count(state) for state in
                       ("settled", "filled", "waiting", "missed", "rejected", "expired", "stopped")},
            "won": sum(t["net"] > 0 for t in settled), "contracts": count,
            "paid": sum(t["paid"] for t in settled), "fees": sum(t["fees"] for t in settled),
            "net": sum(t["net"] for t in settled),
            # Averages per contract in microdollars. The price paid is what the market implied.
            "implied": round(sum(t["paid"] - t["fees"] for t in settled) / count) if count else None,
            "actual": round(sum(t["payout"] for t in settled) / count) if count else None,
            "test": _test(tickets, locks[name], tries, start) if name in locks else None})
    return result
