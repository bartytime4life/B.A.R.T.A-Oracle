"""Compare independent Node replay and SciPy score intervals to public development rows."""
from pathlib import Path
import json
import subprocess
import sys

from scipy.stats import binomtest
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import forecast55


def check():
    response = subprocess.run(["node",str(ROOT/"scripts"/"replay57.cjs")],check=True,
                              capture_output=True,timeout=90)
    independent = json.loads(response.stdout)
    assert independent["verdict"]=="ABSTAIN"
    panels = forecast55.inflation()[0]
    count = 0
    for panel, estimates in zip(panels,independent["cpi"],strict=True):
        dates = [r["day"] for r in panel["rows"]]
        assert dates == sorted(set(dates))
        assert all(r["source"] < r["cutoff"] for r in panel["rows"])
        for name,reference in zip(("headline","core"),estimates,strict=True):
            s = panel["scores"][name]
            for k in ("brier","log","stability","misses","ece","drift"):
                np.testing.assert_allclose(s[k],reference[k],rtol=1e-7,atol=1e-9)
            np.testing.assert_allclose(s["effective"],reference["eff"],rtol=1e-7)
            for metric,comparison in [("delta","ci"),("logDelta","logci")]:
                np.testing.assert_allclose(s[metric]["ci"],reference[comparison],atol=1e-8)
            for season,values in reference["seasons"].items():
                np.testing.assert_allclose(s["groups"][season],values,atol=1e-8)
            for b in s["bins"]:
                n=b["n"]
                hits=round(n*b["observed"])
                ci=binomtest(hits,n).proportion_ci(method="wilson")
                np.testing.assert_allclose(b["interval"],[ci.low,ci.high],atol=1e-10)
                count+=1
    print(f"{count} calibration intervals, four score summaries and paired development panels agree. ABSTAIN.")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to retain audit assertions.")
    check()
