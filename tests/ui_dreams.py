"""The arena, Ask Oracle, the letter and the time machine in a real browser. Everything outside is a stand-in. Called by ui_smoke.py."""
from contextlib import redirect_stderr
from datetime import date, timedelta
from io import StringIO
import json
import os
from pathlib import Path
import tempfile
import threading
from unittest.mock import patch

from playwright.sync_api import expect

from oracle import OracleServer
import stock_prices as market
from test_arena import MODEL, World


def check_arena(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    """An empty first day, one guess, then a made-up quarter."""
    world, first = World(), date(2027, 1, 5)
    now = [market.stamp(first, (18, 0))]
    said = lambda q, way: json.dumps({"reason": "The last high was <b>close</b> to normal.", "chance": 40 if way == "no" else 60})
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.Connections") as keys, patch("oracle.BalanceReader"), patch("arena._now", lambda: now[0]), \
            OracleServer(Path(tmp), kalshi_balance=True) as server:
        keys.return_value.dispatch.return_value = {"window": False, "notice": "", "services": []}
        arena = server.arena
        arena.sources, arena.ask, arena.model, arena.start = world, said, lambda: MODEL, lambda: None
        threading.Thread(target=server.serve_forever, daemon=True).start()
        p = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2 if shots else 1)
        p.set_default_timeout(5000)
        errors = []
        p.on("pageerror", lambda error: errors.append(str(error)))

        def fits(name):
            for width in (390, 1360):
                p.set_viewport_size({"width": width, "height": 900})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
                if shots:
                    p.evaluate("scrollTo(0, 0)")
                    p.screenshot(path=f"{shots}/arena-{name}-{width}.png", full_page=True)

        def look():
            p.click('nav [data-action="go:decisions"]')
            p.click('nav [data-action="go:arena"]')
            expect(p.locator("#arNotice")).to_be_hidden()

        def evenings(start, days, minutes=(0,)):
            with redirect_stderr(StringIO()):
                for i in range(days):
                    for minute in minutes:
                        now[0] = market.stamp(start + timedelta(days=i), (18, 0)) + 60 * minute
                        arena.tick()
        try:
            p.goto(server.launch_url)
            look()
            expect(p.locator("#arLock")).to_contain_text("Doing well here is not proof of skill with investments")
            fits("rules")
            p.click("#arLock button")
            expect(p.locator("#arLock")).to_be_visible()  # The box must be ticked first.
            p.check("#arLock input")
            p.click("#arLock button")
            expect(p.locator("#arNotice")).to_contain_text("The rules are locked")
            expect(p.locator("#arTop")).to_contain_text("No question has settled yet")
            p.click("#arSwitch")
            expect(p.locator("#arNotice")).to_contain_text("The arena is on")
            fits("empty")
            evenings(first, 1)
            look()
            offers = p.locator("#arYou [data-q]")
            expect(offers).to_have_count(3)
            expect(p.locator("#arYou")).not_to_contain_text("60%")
            fits("offers")
            asked = offers.first.locator("h3").inner_text()
            offers.first.locator('input[type="range"]').fill("72")
            expect(offers.first.locator("output")).to_have_text("72%")
            offers.first.locator("button").click()
            expect(offers).to_have_count(2)
            row = p.locator("#arYou tr").filter(has_text=asked)
            expect(row).to_contain_text("72%")
            expect(row).to_contain_text("60%")
            fits("guess")
            evenings(first + timedelta(days=1), 98)
            look()
            expect(p.locator("#arTop h2")).to_contain_text("questions, the AI is")
            expect(p.locator("#arBody")).to_contain_text("When it said about 60%")
            expect(p.locator("#arBody")).to_contain_text("<b>close</b>")
            fits("quarter")
            world.down = {"weather", "rates", "fuel"}
            evenings(first + timedelta(days=99), 2, range(0, 90, 5))
            now[0] += 6 * 3600
            server.needs.now = lambda: now[0]
            p.click('nav [data-action="go:decisions"]')
            stalled = p.locator('[data-need="arena"]')
            expect(stalled).to_contain_text("asked nothing for two evenings")
            fits("warning")
            stalled.locator("button").click()
            expect(p.locator("#arTop")).to_contain_text("A public source could not be read")
            p.click("#arSwitch")
            expect(p.locator("#arNotice")).to_contain_text("The arena is off")
            assert not errors, errors
        finally:
            p.close()
            server.shutdown()


def check_records(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    """Three questions, a letter with a loss in it, and a past evening."""
    from unittest.mock import Mock
    from stock_job import Job
    from stock_paper import StockPaper
    from test_stock_forecasts import FED, Priced, RATES, reply
    from test_stock_weekly import Real
    now, monday = [market.stamp(date(2027, 1, 4), (10, 0))], date(2027, 1, 4)
    listed = {"window": False, "notice": "", "services": [{"service": s, "name": s, "state": "saved", "message": "", "where": "store", "copies": [], "movable": False} for s in ("alpaca", "eodhd")]}

    class Loads:
        def load(self, _now):
            return RATES, FED
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.Connections") as keys, patch("oracle.BalanceReader"), patch("arena._now", lambda: now[0]), \
            patch("stock_paper._now", lambda: now[0]), patch("analyst.version", return_value=MODEL), OracleServer(Path(tmp), kalshi_balance=True) as server:
        keys.return_value.dispatch.return_value = listed
        keys.return_value._stock_key = lambda service: {"state": "saved", "message": ""}
        server.market.close()
        desk = server.market = StockPaper(Path(tmp), Real(), public=Loads(), ask=lambda *_: (MODEL, reply(probability=90)), study=Priced())
        for part in ("arena", "copies", "evening", "needs"):
            getattr(server, part).start = lambda: None
        work, ask = Job(desk, Mock(), Mock()), desk.dispatch
        ask("managedSetup", {"setup": {"dollars": 10_000, "goal": "balance", "years": 10, "maxLossPct": 60, "reservePct": 5, "funds": ["us", "world", "bonds"]}, "restart": False})
        ask("managedAISwitch", {"on": True})
        ask("managedLock", {"confirm": "lock"})
        ask("managedJob", {"on": True})
        for i in range(36):
            now[0] = market.stamp(monday + timedelta(days=i), (10, 0))
            work.tick()
            while waiting := ask("managedStatus", {})["waiting"]:
                ask("managedApprove", {"id": waiting[0]["id"], "approved": True})
        with patch("oracle.Job", Mock()):
            threading.Thread(target=server.serve_forever, daemon=True).start()
            p = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2 if shots else 1)
            p.set_default_timeout(8000)
            errors = []
            p.on("pageerror", lambda error: errors.append(str(error)))

            def fits(name, full=True):
                for width in (390, 1360):
                    p.set_viewport_size({"width": width, "height": 900})
                    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
                    if shots:
                        p.screenshot(path=f"{shots}/{name}-{width}.png", full_page=full)
            try:
                p.goto(server.launch_url)
                expect(p.locator("#deCompare")).to_be_visible()
                p.keyboard.press("Control+k")
                for i, (question, words) in enumerate((("Why did you want to buy bonds this week?", "of the bond fund"), ("How often have you been wrong?", "scored forecasts"),
                                                       ("What is the capital of France?", "I don’t know that one"))):
                    p.fill("#question input", question)
                    p.press("#question input", "Enter")
                    expect(p.locator("#answer")).to_contain_text(words)
                    fits(f"ask-{i + 1}", full=False)
                expect(p.locator("#answer [data-near]")).to_have_count(3)
                p.fill("#question input", "What did you know on January 4?")
                p.press("#question input", "Enter")
                p.click("#askLink")
                expect(p.locator("#lbShown")).to_contain_text("The evening of Jan 4, 2027")
                expect(p.locator("#lbShown")).to_contain_text("The result was not known yet")
                fits("lookback")
                p.click('nav [data-action="go:letter"]')
                expect(p.locator("#lePage")).to_contain_text("What happened")
                expect(p.locator("#lePage")).to_contain_text("Your pretend account")
                fits("letter")
                p.select_option("#leWeek", "2027-01-10")
                expect(p.locator("#lePage")).to_contain_text("What Oracle expected")
                assert not errors, errors
            finally:
                p.close()
                server.shutdown()


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("ORACLE_TEST_BROWSER") or None)
        check_arena(b)
        check_records(b)
        b.close()
