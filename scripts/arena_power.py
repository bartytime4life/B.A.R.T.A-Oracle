"""How long the practice arena needs to tell skill from luck. Everything here is invented.

Each made-up week has the arena's real number of questions. Days share a common shock, because warm air
reaches several cities at once. The forecaster moves part of the way from the simple rule towards the truth
and adds its own error. "None" gains exactly nothing on average, which is the hardest case for the test.

    python3 scripts/arena_power.py            about a minute
"""
from math import exp, sqrt
from pathlib import Path
from random import Random
from statistics import fmean
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arena_score import LOOKS, MISS, PASS, verdict  # noqa: E402

DAYS, CITIES, WEEKLY = 7, 8, 4
SHARED = 0.7      # How much of what the simple rule misses is common to one day. A guess, on the high side.
LEVELS = {"none": 0.0, "small": 0.0025, "medium": 0.0075, "large": 0.015}  # Brier points gained. Always saying 50% scores 0.25.
WRONG = -0.005    # A forecaster that is worse than the rule


def squash(x):
    return 1 / (1 + exp(-x))


def week(rng, gain, spread, pull=0.3):
    """One week's mean gain over the simple rule and over the usual rate."""
    simple, usual = [], []
    groups = [CITIES] * DAYS + [WEEKLY]
    for size in groups:
        common, off = rng.gauss(0, 1), rng.gauss(0, 1)
        for _ in range(size):
            lean = rng.gauss(0, 0.5)
            hidden = sqrt(SHARED) * common + sqrt(1 - SHARED) * rng.gauss(0, 1)
            rule, truth = squash(lean), squash(lean + hidden)
            # `spread` is the mean square distance between rule and truth, so the expected gain is as asked.
            error = sqrt(max(0, spread * (2 * pull - pull ** 2) - gain))
            said = rule + pull * (truth - rule) + error * (sqrt(SHARED) * off + sqrt(1 - SHARED) * rng.gauss(0, 1))
            said, won = min(0.99, max(0.01, said)), rng.random() < truth
            simple.append((rule - won) ** 2 - (said - won) ** 2)
            usual.append((0.5 - won) ** 2 - (said - won) ** 2)
    return fmean(simple), fmean(usual)


def distance(rng, n=20000):
    total = 0
    for _ in range(n):
        lean, hidden = rng.gauss(0, 0.5), rng.gauss(0, 1)
        total += (squash(lean + hidden) - squash(lean)) ** 2
    return total / n


def main(runs=1000):
    rng = Random(20270101)
    spread = distance(rng)
    print(f"Pass: ahead of both by {PASS} standard errors at {' or '.join(map(str, LOOKS))} weeks. "
          f"{DAYS * CITIES + WEEKLY} questions a week, {runs} runs each.")
    for name, gain in {"worse": WRONG, **LEVELS}.items():
        passed, failed = [0] * len(LOOKS), 0
        for _ in range(runs):
            weeks = [week(rng, gain, spread) for _ in range(LOOKS[-1])]
            for i, n in enumerate(LOOKS):
                if verdict(weeks[:n]) == "ahead":
                    passed[i:] = [x + 1 for x in passed[i:]]
                    break
            else:
                failed += verdict(weeks) == "behind"
        print(f"{name:>7} ({gain:+.4f}): " + ", ".join(f"{x / runs:.1%} by week {n}" for x, n in zip(passed, LOOKS))
              + f", shown to be behind {failed / runs:.1%}")
    print(f"An unanswered question scores {MISS}.")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1000)
