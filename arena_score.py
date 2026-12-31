"""How the practice arena keeps score. Pure arithmetic, so the same code judges real weeks and made-up ones."""
from __future__ import annotations

from math import sqrt
from statistics import fmean, stdev

LOOKS = (13, 26, 52)   # Scored weeks. The arena judges itself only then, so nobody stops at a lucky moment.
PASS = 2.6             # Standard errors ahead of both the usual rate and the simple rule
MISS = "the usual rate"


def brier(chance, won) -> float:
    """0 is perfect, 0.25 is what always saying 50% scores, 1 is certain and wrong. `chance` is in percent."""
    return (chance / 100 - won) ** 2


def error(values) -> float:
    return stdev(values) / sqrt(len(values))


def verdict(weeks, least=LOOKS[0], mark=PASS) -> str:
    """Judge (gain over the simple rule, gain over the usual rate) of each week. A week counts once, however many
    questions it had, because questions of one week go right or wrong together."""
    if len(weeks) < least:
        return "early"
    sides = [[w[i] for w in weeks] for i in (0, 1)]
    if all(fmean(s) > mark * error(s) for s in sides):
        return "ahead"
    if any(fmean(s) < -mark * error(s) for s in sides):
        return "behind"
    return "level"
