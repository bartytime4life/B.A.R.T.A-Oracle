"""Cash and whole shares, to the cent. The managed account and everything compared with it use this."""
from __future__ import annotations

from datetime import date


def _need(ok, message="Managed account verification failed. Use a verified backup."):
    if not ok:
        raise ValueError(message)


def whole(value, low=0) -> bool:
    return type(value) is int and value >= low


# Each rate with the day it starts. A sale pays the rate of its own day, so saved sales keep passing their
# check after a change. Add a line for a new rate. Never change or remove one.
# SEC: cents per $1,000,000 sold. $20.60 since April 4, 2026, before this account existed. The rate lasts
# until 60 days after the SEC's budget for fiscal year 2027 passes. The next one is announced at
# https://www.sec.gov/rules-regulations/fee-rate-advisories
SEC = (("", 2_060),)
# FINRA: hundredths of a cent per share, and the most for one sale in cents. From its published table,
# https://www.finra.org/rules-guidance/rule-filings/sr-finra-2024-019/fee-adjustment-schedule
FINRA = (("", 195, 979), ("2029-01-01", 232, 1_161), ("2030-01-01", 240, 1_205), ("2031-01-01", 249, 1_250))


def _rate(rates, day):
    _need(type(day) is str and date.fromisoformat(day).isoformat() == day)
    return [line for line in rates if line[0] <= day][-1][1:]


def sale_fees(shares, amount, day) -> int:
    """What a broker passes on for a sale on that day, each rounded up to a cent. Buying is free here."""
    (sec,), (each, most) = _rate(SEC, day), _rate(FINRA, day)
    return -(-amount * sec // 100_000_000) + min(most, -(-shares * each // 10_000))


def _pay(shares, micros) -> int:
    """Shares times an amount per share, to the nearest cent."""
    return (shares * micros + 5_000) // 10_000


class Holdings:
    def __init__(self, cash):
        self.cash, self.realized, self.income, self.fees = cash, 0, 0, 0
        self.held = {}    # Fund to [shares, what they cost]
        self.moves = {}   # Fund to [day, shares after it], to work out who gets a dividend
        self.gone, self.used = set(), set()

    def worth(self, quotes) -> int:
        return self.cash + sum(shares * quotes[fund]["bid"] for fund, (shares, _) in self.held.items())

    def check(self, start):
        """Every cent is the starting amount, a result or a dividend."""
        _need(self.cash >= 0 and self.cash + sum(cost for _, cost in self.held.values())
              == start + self.realized + self.income)

    def trade(self, fund, side, shares, price, day) -> None:
        had, cost = self.held.get(fund, [0, 0])
        amount = shares * price
        if side == "buy":
            self.cash -= amount
            self._move(fund, day, had + shares, cost + amount)
            return
        _need(0 < shares <= had)
        fees, part = sale_fees(shares, amount, day), cost if shares == had else cost * shares // had
        self.cash += amount - fees
        self.fees += fees
        self.realized += amount - fees - part
        self._move(fund, day, had - shares, cost - part)

    def _move(self, fund, day, shares, cost):
        if shares:
            self.held[fund] = [shares, cost]
        else:
            self.held.pop(fund, None)
        self.moves.setdefault(fund, []).append([day, shares])

    def act(self, a, quotes):
        fund, kind, when = a["fund"], a["kind"], a["day"]
        _need(fund not in self.gone and (fund, kind, when) not in self.used)
        _need(date.fromisoformat(when).isoformat() == when)
        self.used.add((fund, kind, when))
        # Only shares owned before the day it takes effect count.
        before = [shares for moved, shares in self.moves.get(fund, []) if moved < when]
        owned, (shares, cost) = before[-1] if before else 0, self.held.get(fund, [0, 0])
        if kind == "dividend":
            _need(set(a) == {"fund", "kind", "day", "micros"} and whole(a["micros"], 1))
            paid = _pay(owned, a["micros"])
            self.cash += paid
            self.income += paid
            return
        _need(owned == shares, "A split or closure arrived after a later order. Review it before trading this fund.")
        if kind == "split":
            _need(set(a) == {"fund", "kind", "day", "new", "old"} and whole(a["new"], 1) and whole(a["old"], 1))
            left, part = divmod(shares * a["new"], a["old"])
            paid = part * quotes[fund]["bid"] // a["old"]  # Part shares are paid in cash.
            if shares:
                sold = cost * part // (shares * a["new"])  # What that part share cost
                self.cash += paid
                self.realized += paid - sold
                self._move(fund, when, left, cost - sold)
        else:
            _need(kind == "closed" and set(a) == {"fund", "kind", "day", "micros"} and whole(a["micros"]))
            paid = _pay(shares, a["micros"])
            self.cash += paid
            self.realized += paid - cost
            if shares:
                self._move(fund, when, 0, 0)
            self.gone.add(fund)
