"""How often would the AI's locked test pass? A simulation with made-up forecasts and returns.

    python3 tests/ai_test_power.py [trials]

An AI with an "edge" of 10 knows, for every fund and every period, whether the true chance of a gain is 10
points above or below the usual rate, and says so. That is far more regular than any real skill would be.
Returns are drawn from a normal curve with stock and bond swings typical of a month. They only set the scale.
"""
from functools import lru_cache
import math
from pathlib import Path
import random
from statistics import NormalDist
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ai_test  # noqa: E402
import baseline  # noqa: E402
from stock_evidence import LONG_RUN  # noqa: E402
import stock_forecasts  # noqa: E402

FALLS = {"us": 55, "world": 60, "bonds": 20}
SETUP = {"dollars": 10_000, "goal": "balance", "years": 10, "maxLossPct": 30, "reservePct": 5, "funds": list(LONG_RUN)}
SWING = {"us": 4.5, "world": 4.9, "bonds": 1.6}  # Percent a month
SHARED, LITTLE = math.sqrt(.8), .15 / math.sqrt(.8)  # The two stock funds move together, bonds mostly alone
CURVE = NormalDist()


@lru_cache(None)
def push(chance):
    return CURVE.inv_cdf(chance / 100)


def period(rng, edge, bar=None, says=None, skill=True):
    """One day's three forecasts with their outcomes. `bar` replaces the usual rate that the AI is judged by."""
    common, rows = rng.gauss(0, 1), []
    for fund, usual in LONG_RUN.items():
        view = usual + rng.choice((-edge, edge))
        true = view if skill else usual
        weight = LITTLE if fund == "bonds" else SHARED
        change = SWING[fund] * (push(true) + weight * common + math.sqrt(1 - weight ** 2) * rng.gauss(0, 1))
        judged, said = bar[fund] if bar else usual, says[fund] if says else view
        clear = abs(said - judged) >= 5
        rows.append({"fund": fund, "day": "", "usual": judged, "setup": SETUP, "probability": said if clear else None,
                     "tilt": baseline.tilt(said, judged) if clear else 0, "result": {"up": change > 0, "change": change}})
    return rows


def rate(edge, periods, trials, seed=1, sure=ai_test.SURE, tries=1, skill=True):
    """(share that beats the usual rate's error, share that beats the plain mix, share that passes both)"""
    rng, found = random.Random(seed), [0, 0, 0]
    for _ in range(trials):
        groups = [period(rng, edge, skill=skill) for _ in range(periods)]
        a = ai_test.low([ai_test.edge(g) for g in groups], sure, tries) > 0
        b = ai_test.low([stock_forecasts.over_mix(g, FALLS) for g in groups], sure, tries) > 0
        found = [n + x for n, x in zip(found, (a, b, a and b))]
    return [n / trials for n in found]


def one_year_bar(periods, trials, seed=1):
    """How often an AI that only repeats the long-run rate beats the error of a rate taken from one year.

    The one-year rate wanders about 12 points around the true one and changes slowly.
    """
    rng, passed, keep = random.Random(seed), 0, math.exp(-1 / 5)
    for _ in range(trials):
        off, edges = {f: rng.gauss(0, 1) for f in LONG_RUN}, []
        for _ in range(periods):
            off = {f: keep * x + math.sqrt(1 - keep ** 2) * rng.gauss(0, 1) for f, x in off.items()}
            group = period(rng, 0, {f: min(95, max(5, round(u + 12 * off[f]))) for f, u in LONG_RUN.items()}, LONG_RUN)
            if any(r["probability"] is not None for r in group):
                edges.append(ai_test.edge(group))
        passed += len(edges) > 20 and ai_test.low(edges, ai_test.SURE, 1) > 0
    return passed / trials


if __name__ == "__main__":
    trials = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    plain, cache = stock_forecasts.planner.targets, {}
    stock_forecasts.planner.targets = lambda setup, falls, tilts: cache.setdefault(tuple(tilts.items()), None) or cache.update(
        {tuple(tilts.items()): plain(setup, falls, tilts)}) or cache[tuple(tilts.items())]
    print("Edge  Periods  Beats the error  Beats the mix  Passes")
    for edge in (10, 15, 20):
        for periods in (24, 52, 104):
            print(f"{edge:4}  {periods:7}  {'  '.join(f'{100 * x:13.0f}%' for x in rate(edge, periods, trials))}")
    print(f"An AI that sounds 10 points better but knows nothing passes 52 periods: {100 * rate(10, 52, trials, skill=False)[2]:.1f}%")
    print(f"An AI that only repeats the long-run rate beats a one-year rate's error in 52 periods: {100 * one_year_bar(52, trials):.0f}%")
