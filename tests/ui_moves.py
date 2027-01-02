"""News beside prices in a real browser. Every price, company and article is invented. Called by ui_smoke.py."""
import json
import os
from pathlib import Path
import random
import re
import tempfile
import threading
import time
from unittest.mock import patch

from playwright.sync_api import expect

from oracle import OracleServer
import reading_sources as sources
import stock_prices as market
from test_reading import feed

FOLDER = "https://www.sec.gov/Archives/edgar/data/101/00000001012700000{}/"


def check_moves(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    now, rng = int(time.time()), random.Random(4)
    last = market.before(market.latest(now))
    days = [last]
    while len(days) < 250:
        days.append(market.before(days[-1]))
    days.reverse()
    jumps = {40: ("Earnings results", 5.2), 90: ("Leadership change", -4.4), 130: ("Earnings results", -6.1), 190: ('<img src=x onerror="document.title=\'bad\'"> Other event', 0.1), 225: ("Earnings results", 3.8)}

    def prices(symbols):
        rows, stock, index = {s: [] for s in symbols}, 50.0, 600.0
        for i, day in enumerate(days):
            move = rng.gauss(.04, .6)
            index *= 1 + move / 100
            stock *= 1 + (move + (jumps[i][1] if i in jumps else rng.gauss(0, .7))) / 100
            for s in symbols:
                rows[s].append([str(day), index if s == "SPY" else stock])
        return rows
    year = [{"indexUrl": FOLDER.format(n) + "a-index.html", "folder": FOLDER.format(n), "accepted": market.stamp(days[i], (8, 0)), "items": [name]} for n, (i, (name, _)) in enumerate(jumps.items())]
    statements = feed([("Federal Reserve issues FOMC statement", f"{sources.FED}newsevents/pressreleases/monetary{d:%Y%m%d}a.htm", market.stamp(d, (14, 0))) for d in (days[200], days[170], days[150])])
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.Connections") as keys, patch("oracle.BalanceReader"), OracleServer(Path(tmp), kalshi_balance=True) as server:
        keys.return_value.dispatch.return_value = {"window": False, "notice": "", "services": []}
        (Path(tmp) / "news.json").write_text(json.dumps({"companies": [{"cik": "0000000101", "ticker": "DEMO", "name": "Demo Widgets Inc."}], "managers": []}))
        server.reading.start = lambda: None
        server.reading.get = lambda url, limit: statements
        server.news.year = lambda cik: year
        server.moves.prices = prices
        trade = lambda i, n, price: {"date": str(days[i]), "shares": n, "price": price}
        person = lambda n, **more: {"accession": str(n), "amendment": False, "url": FOLDER.format(n) + "b-index.html", "insider": {
            "owners": [{"name": "Invented Person", "roles": ["Director"]}], "otherIssuer": False, "plan": None, "purchases": [], "sales": [], "other": [], **more}}
        server.news._company = lambda cik: {"unread": 2, "more": False, "rows": [person(7, purchases=[trade(100, "500", "48.10")]), person(8, sales=[trade(210, "90", "51")])]}
        article = server.reading.store.keep("sec", FOLDER.format(2) + "news.htm", year[2]["accepted"], "Demo Widgets Inc.: Earnings results", "", "SEC filing", None,
                                            [["p", ["Invented words about a weak quarter."]]], {"companies": [{"cik": "0000000101", "name": "Demo Widgets Inc.", "words": "Demo Widgets"}], "topics": [], "days": [], "numbers": []})
        assert article
        threading.Thread(target=server.serve_forever, daemon=True).start()
        p = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2 if shots else 1)
        p.set_default_timeout(8000)
        errors, outside = [], []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on("request", lambda r: None if r.url.startswith((server.origin, "data:", "blob:")) else outside.append(r.url))

        def fits(name):
            for width in (390, 1360):
                p.set_viewport_size({"width": width, "height": 900})
                p.wait_for_function("document.querySelector('#mvChart svg').getBoundingClientRect().width <= document.querySelector('#mvChart').clientWidth + 1")
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
                if shots:
                    p.evaluate("scrollTo(0, 0)")
                    p.screenshot(path=f"{shots}/moves-{name}-{width}.png", full_page=True)
        try:
            p.goto(server.launch_url)
            p.click('nav [data-action="go:moves"]')
            # Before anything is loaded, an example that says it is invented.
            expect(p.locator("#mvMain .eyebrow")).to_have_text("Invented example")
            expect(p.locator("#mvSaid")).to_contain_text("Alpaca then learns which stock you look at")
            expect(p.locator("#mvPick button")).to_have_text(["The whole market", "DEMO"])
            fits("example")

            # A followed company.
            p.click('#mvPick [data-cik="0000000101"]')
            expect(p.locator("#mvHead")).to_have_text("On 4 of 5 news days, Demo Widgets Inc. moved more than on a normal day")
            expect(p.locator("#mvList [data-row]")).to_have_count(5)
            expect(p.locator("#mvChart circle")).to_have_count(5)
            expect(p.locator("#mvChart circle.calm")).to_have_count(1)
            expect(p.locator("#mvOne")).to_contain_text("Much worse than the market")  # The biggest move comes first.
            expect(p.locator("#mvOne")).to_contain_text("After five trading days, beyond the market")
            expect(p.locator("#mvKinds tbody tr").first).to_contain_text("Earnings results")
            expect(p.locator("#mvGrid rect")).to_have_count(249)
            expect(p.locator("#mvGrid rect.news")).to_have_count(5)
            p.locator("#mvGrid rect.news").last.click()
            expect(p.locator("#mvOne")).to_contain_text("Much better than the market")
            expect(p.locator("#mvInside table")).to_have_count(0)  # Nothing is asked before it is pressed.
            p.click("#mvAsk")
            expect(p.locator("#mvInside")).to_contain_text("1 purchase and 1 sale")
            expect(p.locator("#mvInside tbody tr").nth(1)).to_contain_text("$24,050")
            expect(p.locator("#mvInside")).to_contain_text("2 reports are not read yet")
            fits("company")
            p.click('[data-action="theme"]')
            fits("company-light")
            p.click('[data-action="theme"]')

            # The mouse, the keyboard and the list pick the same day.
            dot = p.locator("#mvChart circle.up").first.bounding_box()
            p.mouse.move(dot["x"] + 5, dot["y"] + 5)
            expect(p.locator("#mvChart .mvTip")).to_contain_text("Earnings results")
            p.mouse.click(dot["x"] + 5, dot["y"] + 5)
            expect(p.locator("#mvOne")).to_contain_text("Much better than the market")
            expect(p.locator("#mvBack")).to_be_disabled()
            p.locator("#mvChart .mvPlot").focus()
            p.keyboard.press("ArrowRight")
            expect(p.locator("#mvOne")).to_contain_text("Leadership change")
            p.keyboard.press("ArrowRight")
            p.click("#mvNext")
            expect(p.locator("#mvOne")).to_contain_text("<img src=x")
            assert p.title() != "bad"
            expect(p.locator('#mvList [aria-pressed="true"]')).to_contain_text("Other event")
            p.click('[data-months="3"]')
            expect(p.locator("#mvList [data-row]")).to_have_count(2)
            p.click('[data-months="12"]')

            # From a move to the article and back. The chart is still there.
            p.locator("#mvList [data-row]", has_text="Earnings results").nth(1).click()
            p.click("[data-read]")
            expect(p.locator("#reArticle")).to_contain_text("Invented words about a weak quarter")
            p.click('nav [data-action="go:moves"]')
            expect(p.locator("#mvHead")).to_contain_text("Demo Widgets Inc.")

            # The whole market beside the Federal Reserve.
            p.click('#mvPick [data-cik=""]')
            expect(p.locator("#mvMain .eyebrow")).to_have_text("The whole market")
            expect(p.locator("#mvHead")).to_contain_text("the market")
            expect(p.locator("#mvList [data-row]")).to_have_count(3)
            expect(p.locator("#mvOne a")).to_have_attribute("href", re.compile(r"^https://www\.federalreserve\.gov/"))
            fits("market")

            # A key that is refused says so, and the chart before it stays.
            def refuse(_symbols):
                raise ValueError("Alpaca did not accept the key.")
            server.moves._kept.clear()
            server.moves.prices = refuse
            p.click('#mvPick [data-cik="0000000101"]')
            expect(p.locator("#mvSaid")).to_have_text("Alpaca did not accept the key.")
            expect(p.locator("#mvMain .eyebrow")).to_have_text("The whole market")
            assert not errors and not outside, (errors, outside)
            print("PASS news beside prices, invented prices")
        finally:
            p.close()
            server.shutdown()


if __name__ == "__main__":  # Only this part
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("ORACLE_TEST_BROWSER") or None)
        check_moves(b)
        b.close()
