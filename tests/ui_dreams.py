"""The arena in a real browser. Everything outside is a stand-in. Called by ui_smoke.py."""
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

        def evenings(start, days):
            with redirect_stderr(StringIO()):
                for i in range(days):
                    now[0] = market.stamp(start + timedelta(days=i), (18, 0))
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
            p.click("#arSwitch")
            expect(p.locator("#arNotice")).to_contain_text("The arena is off")
            assert not errors, errors
        finally:
            p.close()
            server.shutdown()


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("ORACLE_TEST_BROWSER") or None)
        check_arena(b)
        b.close()
