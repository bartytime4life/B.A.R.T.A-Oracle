"""Measure a local single-file build with fresh Chrome contexts, no account or network."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from statistics import median
from playwright.sync_api import sync_playwright


def measure(browser, url, width):
    page = browser.new_page(viewport={"width": width, "height": 900})
    try:
        session = page.context.new_cdp_session(page)
        page.context.set_offline(True)
        page.goto(url, wait_until="commit")
        page.locator("#rates svg").wait_for(timeout=15000)
        elapsed = page.evaluate("() => new Promise(done => requestAnimationFrame(() => done(performance.now())))")
        session.send("HeapProfiler.collectGarbage")
        heap = session.send("Runtime.getHeapUsage")["usedSize"]
        cells = page.locator(".heatgrid button").evaluate_all("""buttons => [
          buttons.filter(b => b.tabIndex === 0).length,
          Math.min(...buttons.map(b => b.offsetWidth)), Math.min(...buttons.map(b => b.offsetHeight))]""")
        return [round(elapsed, 1), heap, *cells]
    finally:
        page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preview", type=Path)
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("ORACLE_TEST_BROWSER") or None)
        print(json.dumps(dict(chrome=browser.version, bytes=args.preview.stat().st_size,
                              sha256=hashlib.sha256(args.preview.read_bytes()).hexdigest())))
        for width in (390, 820, 1360):
            rows = [measure(browser, args.preview.resolve().as_uri(), width) for _ in range(args.runs)]
            print(json.dumps(dict(width=width, columns=["chartFrameMs", "retainedJSBytes", "tabStops",
                                                       "minWidth", "minHeight"],
                                  medians=list(map(median, zip(*rows))), samples=rows)))
        browser.close()
