"""The big picture in a real browser, from an invented account of five weeks. Called by ui_smoke.py."""
from datetime import date, timedelta
import os
from pathlib import Path
import tempfile
import threading
from unittest.mock import Mock, patch

from playwright.sync_api import expect

from oracle import OracleServer
from stock_job import Job
from stock_paper import StockPaper
import stock_prices as market
from test_arena import MODEL
from test_stock_forecasts import FED, Priced, RATES, reply
from test_stock_weekly import Real


def check_picture(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    now, monday = [market.stamp(date(2027, 1, 4), (10, 0))], date(2027, 1, 4)

    class Loads:
        def load(self, _now):
            return RATES, FED
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.Connections") as keys, patch("oracle.BalanceReader"), patch("arena._now", lambda: now[0]), \
            patch("stock_paper._now", lambda: now[0]), patch("analyst.version", return_value=MODEL), OracleServer(Path(tmp), kalshi_balance=True) as server:
        keys.return_value.dispatch.return_value = {"window": False, "notice": "", "services": []}
        keys.return_value._stock_key = lambda service: {"state": "saved", "message": ""}
        server.market.close()
        desk = server.market = StockPaper(Path(tmp), Real(), public=Loads(), ask=lambda *_: (MODEL, reply(probability=90)), study=Priced())
        for part in ("arena", "copies", "evening", "needs", "reading"):
            getattr(server, part).start = lambda: None
        work, ask = Job(desk, Mock(), Mock()), desk.dispatch
        loads = []
        server.moves.prices = lambda symbols: loads.append(symbols) or {s: [["2027-01-04", 600.0], ["2027-01-05", 606.0]] for s in symbols}
        server.reading.get = Mock(side_effect=OSError)
        with patch("oracle.Job", Mock()):
            threading.Thread(target=server.serve_forever, daemon=True).start()
            p = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2 if shots else 1)
            p.set_default_timeout(8000)
            errors, outside = [], []
            p.on("pageerror", lambda error: errors.append(str(error)))
            p.on("request", lambda r: None if r.url.startswith((server.origin, "data:", "blob:")) else outside.append(r.url))

            def fits(name):
                for width in (390, 1360):
                    p.set_viewport_size({"width": width, "height": 900})
                    p.wait_for_function("document.querySelector('#piChart svg').getBoundingClientRect().width <= document.querySelector('#piChart').clientWidth + 1")
                    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
                    if shots:
                        p.evaluate("scrollTo(0, 0)")
                        p.screenshot(path=f"{shots}/picture-{name}-{width}.png", full_page=True)
            try:
                # Before there is an account, an example that says it is invented.
                p.goto(server.launch_url)
                p.click('nav [data-action="go:picture"]')
                expect(p.locator("#piMoney .eyebrow")).to_contain_text("invented example")
                expect(p.locator("#pi-account small")).to_contain_text("invented example")
                expect(p.locator("#piRight .eyebrow")).to_contain_text("invented example")
                expect(p.locator("#piMoney")).to_contain_text("You have no pretend account")
                expect(p.locator("#pi-needs strong")).not_to_have_text("…")
                fits("example")

                # Five invented weeks. One order is refused and the others are approved.
                ask("managedSetup", {"setup": {"dollars": 10_000, "goal": "balance", "years": 10, "maxLossPct": 60, "reservePct": 5, "funds": ["us", "world", "bonds"]}, "restart": False})
                ask("managedAISwitch", {"on": True})
                ask("managedLock", {"confirm": "lock"})
                ask("managedJob", {"on": True})
                refused = None  # The first later day with orders. All of them get a no.
                for i in range(36):
                    now[0] = market.stamp(monday + timedelta(days=i), (10, 0))
                    work.tick()
                    while waiting := ask("managedStatus", {})["waiting"]:
                        if i > 5 and refused in (None, i):
                            refused = i
                            ask("managedReject", {"id": waiting[0]["id"]})
                        else:
                            ask("managedApprove", {"id": waiting[0]["id"], "approved": True})
                assert refused
                server.arena.dispatch = lambda action, payload: {"counts": [{"bands": [{"said": 30, "won": 33, "n": 90}, {"said": 72, "won": 50, "n": 80}]}]}
                before = (Path(tmp) / "stock-real-prices.sqlite3").read_bytes()
                p.click('nav [data-action="go:decisions"]')
                p.click('nav [data-action="go:picture"]')
                expect(p.locator("#piMoney .eyebrow")).to_contain_text("pretend money")
                expect(p.locator("#piMoney h2")).to_contain_text("the plain mix")
                expect(p.locator("#piChart circle.calm")).to_have_count(1)
                assert p.locator("#piChart circle.buy").count() > 1
                expect(p.locator("#piOne")).to_contain_text("Reason")
                while p.locator("#piBack").is_enabled():
                    p.click("#piBack")
                expect(p.locator("#piOne")).to_contain_text("Bought")
                p.locator("#piChart .mvPlot").focus()
                p.keyboard.press("ArrowRight")
                expect(p.locator("#piBack")).to_be_enabled()
                box = p.locator("#piChart svg").bounding_box()
                p.mouse.move(box["x"] + box["width"] / 2, box["y"] + 100)
                expect(p.locator("#piChart .mvTip")).to_contain_text("against the plain mix")
                expect(p.locator("#piRight h2")).to_have_text("When the AI said about 72%, it happened 50% of the time")
                p.click('[data-which="invest"]')
                expect(p.locator("#piRight h2")).to_contain_text("Too early to tell")
                p.click('[data-which="arena"]')
                fits("account")
                p.click('[data-action="theme"]')
                fits("light")

                # The market is asked only when the button is pressed, and looking changed no record.
                assert loads == []
                p.click("#piMarket")
                expect(p.locator("#pi-market strong")).to_have_text("+1.0%")
                assert loads == [["SPY"]] and (Path(tmp) / "stock-real-prices.sqlite3").read_bytes() == before
                assert not errors and not outside, (errors, outside)
                print("PASS big picture, invented account")
            finally:
                p.close()
                server.shutdown()


if __name__ == "__main__":  # Only this part
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("ORACLE_TEST_BROWSER") or None)
        check_picture(b)
        b.close()
