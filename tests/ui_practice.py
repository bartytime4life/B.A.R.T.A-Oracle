"""The connection to Alpaca's practice account in a real browser, with an invented Alpaca. No outside request."""
import json
import os
from pathlib import Path
import tempfile
import threading
from unittest.mock import patch

from playwright.sync_api import expect

import alpaca_orders as ao
from key_store import Failure
from oracle import OracleServer
from stock_paper import StockPaper
from test_practice_orders import Broker

NOW = 1799074800  # 2027-01-04, 10 AM in New York


class Prices:
    id, real, names, source = "alpaca-iex-1", True, ao.FUNDS, "Test prices"
    change = 0

    def look(self, first, now):
        return {"actions": [], "quotes": {f: {"bid": a - 2 + self.change, "ask": a + self.change, "bidSize": 300, "askSize": 300, "time": now, "halted": False}
                                          for f, a in {"us": 8_642, "world": 8_010, "bonds": 7_355}.items()}}


def check_practice(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    broker, now = Broker(), [NOW]

    def helper(command, *args):
        try:
            if command == "send":
                name, fund, side, shares, limit = args
                return ao.send(broker, name, fund, side, int(shares), int(limit), wait=lambda _: None)
            return json.loads(json.dumps({"look": ao.look, "cancel": ao.cancel}[command](broker, *args)))
        except Failure as failure:
            raise ValueError(ao.ERRORS[str(failure)]) from None
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.Connections") as keys, patch("oracle.BalanceReader"), patch("linux_desktop.notify_need"), \
            patch("stock_paper._now", side_effect=lambda: now[0]), patch("practice_orders._now", side_effect=lambda: now[0]), \
            OracleServer(Path(tmp), kalshi_balance=True) as server:
        keys.return_value.dispatch.return_value = {"window": False, "notice": "", "services": []}
        server.connections._stock_key.side_effect = lambda _: {"state": "saved", "message": ""}
        server.market.close()
        server.market, server.practice._ask = StockPaper(tmp, prices=Prices()), helper
        server.market.dispatch("managedSetup", {"setup": {"dollars": 20_000, "goal": "balance", "years": 10, "maxLossPct": 60, "reservePct": 5,
                                                          "funds": ["us", "world", "bonds"]}, "restart": False})
        threading.Thread(target=server.serve_forever, daemon=True).start()
        context = browser.new_context(viewport={"width": 1360, "height": 900}, device_scale_factor=2 if shots else 1)
        p, errors = context.new_page(), []
        p.set_default_timeout(6000)
        p.on("pageerror", lambda error: errors.append(str(error)))
        card = p.locator("#maAlpaca")

        def write(fund, side, shares):
            p.select_option('#maWrite [name="fund"]', fund)
            p.select_option('#maWrite [name="side"]', side)
            p.fill('#maWrite [name="shares"]', str(shares))
            p.fill('#maWrite [name="reason"]', "Keep to the plan")
            p.click("#maWrite button")
            expect(p.locator(".maOrder")).to_have_count(1)
            expect(card).not_to_contain_text("Reading…")

        def fits(name):
            for width in (390, 1360):
                p.set_viewport_size({"width": width, "height": 900})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
                if shots:
                    p.evaluate("document.activeElement.blur()")
                    card.screenshot(path=f"{shots}/practice-{name}-{width}.png")
        try:
            p.goto(server.launch_url)
            if p.locator("#allPages summary").count():  # Not when every page is already in the menu
                p.click("#allPages summary")
            p.click('nav [data-action="go:managed"]')
            expect(card).to_have_count(0)  # Only with real prices
            p.click('[data-prices="real"]')
            expect(card).to_contain_text("Not connected")
            fits("off")
            assert not broker.asked
            card.get_by_role("button", name="Connect", exact=True).click()
            expect(card).to_contain_text("Connected. Orders you approve")

            write("us", "buy", 20)
            assert not broker.posts()
            p.click('.maOrder [data-do="approve"]')
            expect(p.locator("#maNotice")).to_contain_text("filled it too")
            expect(card).to_contain_text("20 of 20")
            broker.fills = 4
            write("world", "buy", 12)
            p.click('.maOrder [data-do="approve"]')
            expect(p.locator("#maNotice")).to_contain_text("still working on it")
            expect(card).to_contain_text("4 of 12")
            # A lost request is found out by asking, and sent again only by a press.
            broker.fills, broker.lose = None, "before"
            write("bonds", "buy", 15)
            p.click('.maOrder [data-do="approve"]')
            expect(p.locator("#maNotice")).to_contain_text("Check again before you send it")
            now[0] += 90
            broker.lose = ""
            card.get_by_role("button", name="Check with Alpaca").click()
            expect(card).to_contain_text("Alpaca does not have order")
            fits("working")
            sent = len(broker.posts())
            card.get_by_role("button", name="Send it now").click()
            expect(card).to_contain_text("15 of 15")
            assert len(broker.posts()) == sent + 1
            card.get_by_role("button", name="Cancel it").click()
            expect(card).to_contain_text("Cancelled")
            card.get_by_role("button", name="Check with Alpaca").click()
            expect(card.get_by_text("As expected", exact=True)).to_have_count(3)
            fits("done")
            broker.held["us"] += 1
            card.get_by_role("button", name="Check with Alpaca").click()
            expect(card).to_contain_text("no longer matches")
            fits("hold")
            now[0] += 1
            card.get_by_role("button", name="Start the connection again").click()
            expect(card).to_contain_text("No order sent yet")
            card.get_by_role("button", name="Disconnect").click()
            expect(card).to_contain_text("The connection is off")
            assert not errors, errors
            print("PASS Alpaca practice account, invented replies")
        finally:
            context.close()
            server.shutdown()


if __name__ == "__main__":  # Only this part
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("ORACLE_TEST_BROWSER") or None)
        check_practice(b)
        b.close()
