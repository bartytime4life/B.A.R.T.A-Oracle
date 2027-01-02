"""The market odds page in a real browser, with invented replies. Called by ui_smoke.py."""
import json
import os
from pathlib import Path
import tempfile
import threading
from unittest.mock import Mock, patch

from playwright.sync_api import expect

from oracle import OracleServer


def check_odds(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.Connections") as keys, patch("oracle.BalanceReader"), OracleServer(Path(tmp), kalshi_balance=True) as server:
        keys.return_value.dispatch.return_value = {"window": False, "notice": "", "services": []}
        keys.return_value._stock_key = lambda service: {"state": "saved", "message": ""}
        for part in ("arena", "copies", "evening", "needs", "reading"):
            getattr(server, part).start = lambda: None
        replies = {}
        answer = server.odds.dispatch = Mock(side_effect=lambda action, p: replies[action])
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
                    p.wait_for_function("['#moChart', '#moLags'].every(s => document.querySelector(s + ' svg').getBoundingClientRect().width <= document.querySelector(s).clientWidth + 1)")
                    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
                    if shots:
                        p.evaluate("scrollTo(0, 0)")
                        p.screenshot(path=f"{shots}/odds-{name}-{width}.png", full_page=True)
            try:
                replies["odds"] = {"companies": [{"cik": "1", "ticker": "INVT", "name": "Invented <b>Co</b>"}], "prices": True}
                p.goto(server.launch_url)
                expect(p.locator("#pi-odds")).to_have_count(0)
                p.click('nav [data-action="go:odds"]')
                expect(p.locator("#moHead")).to_have_text("The odds lean toward a downturn")
                expect(p.locator("#moLean")).to_contain_text("Invented example")
                expect(p.locator("#moVerdict")).to_have_text("They moved on the same day, so Kalshi gave no head start")
                fits("example")
                p.locator("#moRange").fill("800")
                expect(p.locator("#moBelow")).to_contain_text("ends the year below 800")
                p.locator("#moChart svg").hover()
                expect(p.locator("#moChart .mvTip")).to_contain_text("a month ago")
                assert {c.args[0] for c in answer.call_args_list} == {"odds"}  # Nobody is asked before a press.
                # A real reply, with one market missing and no past prices for another
                real = json.loads(p.evaluate("JSON.stringify((({first, example, ...d}) => d)(oddsExample()))"))
                real["signals"]["jobs"] = {"rows": [], "problem": "Kalshi has no open market for this now.", "close": None, "title": ""}
                real["signals"]["growth"]["rows"] = [{**r, "past": []} for r in real["signals"]["growth"]["rows"]]
                real["bonds"] = None
                replies["oddsLoad"] = real
                p.click("#moLoad")
                expect(p.locator("#moHead")).to_have_text("Too few signs to read")
                expect(p.locator("#moLean")).to_contain_text("no open market")
                expect(p.locator("#moLean")).to_contain_text("no price from a month ago")
                expect(p.locator("#moBonds h2")).to_have_text("One of the two could not be read")
                replies["oddsFirst"] = {**json.loads(p.evaluate("JSON.stringify(oddsExample().first)")), "name": "Invented <b>Co</b>", "cik": "1"}
                p.click('#moFirst [data-cik="1"]')
                expect(p.locator("#moFirst .eyebrow")).to_have_text("Recession odds and Invented <b>Co</b>")
                fits("real")
                p.click('nav [data-action="go:picture"]')
                expect(p.locator("#pi-odds strong")).to_have_text("Not sure")
                answer.side_effect = ValueError("Could not reach Kalshi.")
                p.click("#pi-odds button")
                p.click("#moLoad")
                expect(p.locator("#moSaid")).to_have_text("Could not reach Kalshi.")
                assert not errors and not outside, (errors, outside)
                print("PASS market odds, invented replies")
            finally:
                p.close()
                server.shutdown()


if __name__ == "__main__":  # Only this part
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("ORACLE_TEST_BROWSER") or None)
        check_odds(b)
        b.close()
