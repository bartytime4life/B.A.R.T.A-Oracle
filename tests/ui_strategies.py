"""The strategies page in a real browser, with invented prices for this month. Called by ui_smoke.py."""
from datetime import date
import os
from pathlib import Path
import tempfile
import threading
from unittest.mock import Mock, patch

from playwright.sync_api import expect

from oracle import OracleServer
from stock_paper import StockPaper
import stock_prices as market
import strategies
from test_stock_weekly import Real
from test_strategies import BILLS, prices


def check_strategies(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    now = market.stamp(date(2027, 1, 20), (12, 0))
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.Connections") as keys, patch("oracle.BalanceReader"), patch("stock_paper._now", lambda: now), \
            OracleServer(Path(tmp), kalshi_balance=True) as server:
        keys.return_value.dispatch.return_value = {"window": False, "notice": "", "services": []}
        keys.return_value._stock_key = lambda service: {"state": "saved", "message": ""}
        server.market.close()
        desk = server.market = StockPaper(Path(tmp), Real())
        for part in ("arena", "copies", "evening", "needs", "reading"):
            getattr(server, part).start = lambda: None
        swings = [0.05, -0.04, 0.06, -0.03, 0.05, -0.05, 0.06, 0.02, -0.06, 0.05, 0.04, -0.03, 0.05, 0.04]
        ask = server.strategies.prices = Mock(side_effect=ValueError("No Alpaca paper key is set up. Open Connections to add one."))
        server.strategies.now = lambda: now
        with patch("oracle.Job", Mock()):
            threading.Thread(target=server.serve_forever, daemon=True).start()
            p = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2 if shots else 1)
            p.set_default_timeout(6000)
            errors, outside = [], []
            p.on("pageerror", lambda error: errors.append(str(error)))
            p.on("request", lambda r: None if r.url.startswith((server.origin, "data:", "blob:")) else outside.append(r.url))

            def fits(name):
                for width in (390, 1360):
                    p.set_viewport_size({"width": width, "height": 900})
                    p.wait_for_function("document.querySelector('#stChart svg').getBoundingClientRect().width <= document.querySelector('#stChart').clientWidth + 1")
                    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
                    if shots:
                        p.evaluate("scrollTo(0, 0)")
                        p.screenshot(path=f"{shots}/strategies-{name}-{width}.png", full_page=True)
            try:
                p.goto(server.launch_url)
                p.click('nav [data-action="go:strategies"]')
                expect(p.locator("#stHead")).to_have_text("Steady mix, about 20% in stocks")
                expect(p.locator("#stCards button")).to_have_count(5)
                expect(p.locator("#stToday")).to_contain_text("Set up the pretend account")
                fits("start")
                # The account's own limit is the starting point.
                desk.dispatch("managedSetup", {"setup": {"dollars": 20_000, "goal": "balance", "years": 10, "maxLossPct": 40, "reservePct": 5, "funds": ["us", "world", "bonds"]}, "restart": False})
                p.click('nav [data-action="go:picture"]')
                p.click('nav [data-action="go:strategies"]')
                expect(p.locator("#stLimit")).to_have_text("40%")
                p.locator("#stRange").fill("25")
                expect(p.locator("#stHead")).to_have_text("Steady mix, about 16% in stocks")
                expect(p.locator("#stWhy")).to_contain_text("does not suggest one yet")
                p.locator("#stChart .mvPlot").press("ArrowRight")
                expect(p.locator('#stCards [data-key="Trend"]')).to_have_attribute("aria-pressed", "true")
                expect(p.locator("#stOne")).to_contain_text("Passed 2 of 4 checks")
                p.click("#stLoad")
                expect(p.locator("#stSaid")).to_contain_text("No Alpaca paper key")
                ask.side_effect, ask.return_value = None, {"SPY": prices(swings), "BIL": prices(BILLS)}
                p.click("#stLoad")
                expect(p.locator("#stToday h2")).to_have_text("Trend follower says stocks")
                expect(p.locator("#stToday")).to_contain_text("November 2026")
                p.locator("#stChart circle.stDot.on").hover(force=True)
                expect(p.locator("#stChart .mvTip")).to_contain_text("Trend follower")
                fits("month")
                # It only ever writes a waiting order.
                p.click("#stWrite")
                expect(p.locator("#stSaid")).to_contain_text("Nothing is traded until you approve it")
                found = desk.dispatch("managedStatus", {})
                assert len(found["waiting"]) == 1 and not found["positions"], found["waiting"]
                expect(p.locator("#stToday")).to_contain_text("waiting for your answer")
                p.click('#stToday [data-action="go:decisions"]')
                expect(p.locator(".deCard")).to_contain_text("Trend follower")
                assert ask.call_count == 2 and not errors and not outside, (ask.call_count, errors, outside)
                print("PASS strategies, invented prices")
            finally:
                p.close()
                server.shutdown()


if __name__ == "__main__":  # Only this part
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("ORACLE_TEST_BROWSER") or None)
        check_strategies(b)
        b.close()
