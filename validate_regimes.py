"""Reproduce the JS report independently via integer signals and Decimal balances."""
from datetime import date
from decimal import Decimal
import json
import math
from pathlib import Path
import subprocess

from fx_history import read


def validate():
    panel = read()
    report = json.loads(subprocess.check_output(
        ["node", str(Path(__file__).with_name("web") / "regimes.js")]))
    if report["sha256"] != panel["sha256"]:
        raise ValueError("Panel mismatch")
    rows = panel["rows"]
    checked = set()
    for column, code in enumerate(panel["codes"], 1):
        values = [Decimal(row[column]) for row in rows]
        p = [int(v * 10**8) for v in values]
        for period, lo, hi in [("Full sample", 1999, 9999), ("Early", 1999, 2008),
                               ("Middle", 2008, 2020), ("Recent", 2020, 9999)]:
            idx = [i for i in range(201, len(p)) if lo <= int(rows[i][0][:4]) < hi]
            start, end = rows[idx[0]-1][0], rows[idx[-1]][0]
            days = (date.fromisoformat(end) - date.fromisoformat(start)).days
            signals = {
                "Cash": [False] * len(idx), "Hold EUR": [True] * len(idx),
                "Trend 200": [200 * p[i-2] > sum(p[i-201:i-1]) for i in idx],
                "Momentum 63": [p[i-2] > p[i-65] for i in idx],
                "Reversal 20": [p[i-2] < p[i-22] for i in idx],
            }
            for rule, flags in signals.items():
                for cost in (0, 5, 20):
                    key = (code, period, rule, cost)
                    result, = (r for r in report["results"]
                               if (r["code"], r["period"], r["rule"], r["bps"]) == key)
                    factor = Decimal(10000-cost) / 10000
                    cash, eur, peak, drawdown, fills = Decimal(1), Decimal(0), Decimal(1), 0, 0
                    for i, active in zip(idx, flags):
                        if active and cash:
                            eur, cash = cash * factor / values[i-1], Decimal(0)
                            fills += 1
                        if not active and eur:
                            cash, eur = eur * factor * values[i-1], Decimal(0)
                            fills += 1
                        if i == idx[-1] and eur:
                            cash, eur = eur * factor * values[i], Decimal(0)
                            fills += 1
                        nav = cash + eur * values[i]
                        peak = max(peak, nav)
                        drawdown = min(drawdown, nav / peak - 1)
                    metrics = dict(cagr=float(cash)**(365.2425/days)-1, total=float(cash-1),
                                   sides=fills, dd=float(drawdown), exposure=sum(flags)/len(idx))
                    for k, v in metrics.items():
                        if not math.isclose(v, result[k], rel_tol=0, abs_tol=1e-10):
                            raise ValueError((key, k, v, result[k]))
                    checked.add(key)
    if len(checked) != 180 or len(report["results"]) != 180:
        raise ValueError("Incomplete grid")
    print("Validated", len(checked), "runs against Decimal holdings")


if __name__ == "__main__":
    validate()
