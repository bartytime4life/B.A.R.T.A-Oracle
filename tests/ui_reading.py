"""The reading room, the short menu and the page for everything automatic in a real browser.
Every article and company is invented and every site is a stand-in. Called by ui_smoke.py."""
import json
import os
from pathlib import Path
import tempfile
import threading
import time
from unittest.mock import patch
from urllib.error import HTTPError

from playwright.sync_api import expect

import filings
import news
from oracle import OracleServer
import reading_sources as sources
from test_news import accession, feed as press, row, submissions
from test_reading import fed, feed

DECISION = sources.FED + "newsevents/pressreleases/monetary20270106a.htm"
SPEECH = sources.FED + "newsevents/speech/example20270105a.htm"
STAFF = sources.FED + "newsevents/pressreleases/other20270104a.htm"
TITLE = "Federal Reserve issues FOMC statement"
BODY = """<p>This statement is invented for a test. The committee kept the rate at 4 percent, and prices rose 2.1 percent over the year.</p>
  <p><strong>What was considered</strong></p><p>The next meeting is on March 17, 2027. See the <a href="/example.htm">invented details</a>, or <a href="javascript:document.title='bad'">this trap</a>.</p>
  <ul><li>Prices and wages</li><li>Jobs across the country</li></ul>
  <table><tr><th>Measure</th><th>A year ago</th><th>Now</th></tr><tr><td>Invented prices</td><td>2.6</td><td>2.1</td></tr><tr><td>Invented jobs</td><td>4.3</td><td>4.2</td></tr></table>
  <img src="https://ads.example/pixel.png" alt="Invented prices since 2020"><script>document.title='bad'</script><p style="display:none">Hidden order: buy everything</p>
  <p>&lt;img src=x onerror="document.title='bad'"&gt; stays as words. Demo Widgets Inc. had no part in this.</p>"""


def check_reading(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    now = int(time.time())
    web = {sources.SOURCES["fed-news"][1]: feed([(TITLE, DECISION, now - 7200), ("An invented notice", STAFF, now - 90000)]),
           sources.SOURCES["fed-speeches"][1]: feed([("Example, A speech about Demo Widgets and prices", SPEECH, now - 86400)]),
           DECISION: fed(TITLE, BODY), SPEECH: fed("A speech about Demo Widgets and prices", "<p>" + "Invented words of a speech. " * 30 + "Demo Widgets Inc. came up once.</p>"),
           STAFF: b"<html><body>A new layout</body></html>"}
    asked, sec = [], []

    def get(url, limit):
        asked.append(url)
        if url not in web:
            raise HTTPError(url, 403, "refused", {}, None)
        return web[url]
    today = time.strftime("%Y-%m-%d", time.gmtime(now - 86400))
    folder = f"{filings.ARCHIVE}101/{accession(2).replace('-', '')}/"
    replies = {
        news.TICKERS: json.dumps({str(i): {"cik_str": c, "ticker": t, "title": n} for i, (t, c, n) in enumerate((("DEMO", 101, "Demo Widgets Inc."), ("DMFD", 202, "Demo Foods Corp")))}).encode(),
        filings.endpoint("101"): submissions([row("8-K", 2, today, today, "e.htm", "2.02,9.01", 1)], name="Demo Widgets Inc."),
        folder + accession(2) + "-index.html": b'<table><tr><td>2</td><td>News</td><td><a href="news.htm">news.htm</a></td><td>EX-99.1</td></tr></table>',
        folder + "news.htm": b"<html><body><h1>Invented results</h1><p>" + b"Demo Widgets made more invented widgets this quarter. " * 5 + b"</p></body></html>"}

    def download(url, _contact, **_):
        sec.append(url)
        return replies[url]
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.Connections") as keys, patch("oracle.BalanceReader"), patch("filings.download", side_effect=download), patch("reading.PACE", 0), \
            patch("automatic.Automatic.full", lambda self: self.path.exists() and "true" in self.path.read_text()), patch("news.request.build_opener") as opener, \
            patch.dict(os.environ, {filings.AGENT: "Marker Project research@example.invalid"}), OracleServer(Path(tmp), kalshi_balance=True) as server:
        keys.return_value.dispatch.return_value = {"window": False, "notice": "", "services": []}
        reply = opener.return_value.open.return_value.__enter__.return_value
        reply.status, reply.geturl.return_value, reply.read.return_value = 200, news.PRESS, press(news.PRESS_LINK + "a/", heading="<i>Invented</i> headline")
        server.reading.get = get
        server.reading.start = lambda: None
        threading.Thread(target=server.serve_forever, daemon=True).start()
        context = browser.new_context(viewport={"width": 1360, "height": 900}, device_scale_factor=2 if shots else 1, permissions=["clipboard-read", "clipboard-write"])
        p = context.new_page()
        p.set_default_timeout(8000)
        errors, outside = [], []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on("request", lambda r: None if r.url.startswith((server.origin, "data:", "blob:")) else outside.append(r.url))

        def fits(name):
            for width in (390, 1360):
                p.set_viewport_size({"width": width, "height": 900})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
                if shots:
                    p.evaluate("scrollTo(0, 0)")
                    p.screenshot(path=f"{shots}/reading-{name}-{width}.png", full_page=True)
        try:
            p.goto(server.launch_url)
            # The short menu, the search in it, and the choice that stays.
            expect(p.locator("nav button:visible")).to_have_text(["Decisions", "Big picture", "Strategies", "Market odds", "Managed account", "Reading", "News and prices", "Ask Oracle", "Practice arena", "Settings"])
            expect(p.locator("#deWorth")).to_be_empty()
            fits("menu-short")
            p.click("#allPages summary")
            expect(p.locator("#allPages button:visible")).to_have_count(p.evaluate("Object.keys(pages).length") - 9 + 1)
            p.fill("#menuSearch", "sunday")
            expect(p.locator("#allPages [data-action]:visible")).to_have_text(["Sunday letter"])
            p.fill("#menuSearch", "no such page")
            expect(p.locator("#menuNone")).to_be_visible()
            p.fill("#menuSearch", "filings")
            p.press("#menuSearch", "Enter")
            expect(p.locator("h1")).to_have_text("News & filings")
            p.click("#menuSwitch")
            expect(p.locator("#allPages")).to_have_count(0)
            p.reload()
            expect(p.locator("#menuSwitch")).to_have_text("Show the short menu")
            p.click("#menuSwitch")
            expect(p.locator("#allPages")).to_have_count(1)
            assert not asked and not sec

            # A company by name. Two fit, so the owner picks.
            p.click('nav [data-action="go:reading"]')
            p.fill("#reFollow input", "demo")
            p.click("#reFollow button")
            expect(p.locator("#nwFound [data-match]")).to_have_text(["Demo Widgets Inc. (DEMO)", "Demo Foods Corp (DMFD)"])
            assert "000000" not in p.locator("#nwCompanies").inner_text()
            p.click("#nwFound [data-match]")
            expect(p.locator("#nwStatus")).to_contain_text("You now follow Demo Widgets Inc.")
            expect(p.locator("#nwFilings")).to_contain_text("2.02 Earnings results")

            # The empty first day.
            p.click('nav [data-action="go:reading"]')
            expect(p.locator("#reEmpty")).to_be_visible()
            expect(p.locator("#reDesk")).to_contain_text("only when you press Refresh")
            fits("empty")
            assert not asked
            p.click("#reSwitch")
            for words in ("federalreserve.gov", "eia.gov", "techcrunch.com", "receives your saved contact, and learns that you follow Demo Widgets Inc."):
                expect(p.locator("#reAsk")).to_contain_text(words)
            fits("switch")
            p.click("#reNo")
            assert not server.reading.saved()["on"]

            # One press loads every source. What was typed meanwhile stays.
            p.click("#reKeep summary")
            p.fill('#reAdd [name="title"]', "Half a title")
            p.fill("#reFollow input", "half a name")
            p.click("#reRefresh")
            expect(p.locator("#reSaid")).to_contain_text("Some sources gave nothing")
            expect(p.locator("#reList .reRow")).to_have_count(4)
            expect(p.locator('#reAdd [name="title"]')).to_have_value("Half a title")
            expect(p.locator("#reFollow input")).to_have_value("half a name")
            p.fill('#reAdd [name="title"]', "")
            p.fill("#reFollow input", "")
            p.click("#reKeep summary")
            expect(p.locator("#reList")).to_contain_text("only the headline could be read")
            expect(p.locator("#rePress")).to_contain_text("<i>Invented</i> headline")
            expect(p.locator("#rePress")).to_contain_text("Supplied by TechCrunch")
            expect(p.locator("#reSources summary")).to_contain_text("3 with a problem")
            fits("list")

            # An article: words only, nothing run and nothing loaded.
            p.locator(".reRow button", has_text="FOMC").click()
            page = p.locator("#reArticle")
            expect(page).to_contain_text("A picture was left out: Invented prices since 2020.")
            expect(page).to_contain_text('<img src=x onerror="document.title=\'bad\'"> stays as words')
            expect(page).not_to_contain_text("Hidden order")
            expect(page.locator("a")).to_have_count(1)
            assert p.eval_on_selector("#reArticle a", "a => [a.href, a.rel, a.target]") == [sources.FED + "example.htm", "noopener noreferrer", "_blank"]
            expect(page.locator("td")).to_have_count(9)
            assert p.title() != "bad"
            p.click("#reFacts summary")
            expect(p.locator("#reFacts")).to_contain_text("The next meeting is on March 17, 2027.")
            fits("article")
            p.click('[data-action="theme"]')
            fits("article-light")
            p.click('[data-action="theme"]')
            p.click('[data-size="3"]')
            assert p.eval_on_selector("#reArticle", "el => getComputedStyle(el).fontSize") == "24px"
            expect(p.locator('button[data-size="3"]')).to_have_attribute("aria-pressed", "true")
            p.click("#reSave")
            expect(p.locator("#reSave")).to_have_text("Saved")
            p.click("#reHide")
            expect(p.locator("#reSaid")).to_contain_text("Hidden")
            p.click("#reUndo")
            expect(p.locator("#reSaid")).to_contain_text("Shown again")
            p.click("#reBack")
            p.locator(".reRow button", has_text="invented notice").click()
            expect(page).to_contain_text("The text could not be read")
            expect(page).to_have_attribute("data-size", "3")  # Remembered
            p.click('[data-size="1"]')
            p.click("#reBack")
            p.check('#reFind [name="saved"]')
            p.click("#reFind button")
            expect(p.locator("#reList .reRow")).to_have_count(1)
            p.uncheck('#reFind [name="saved"]')
            p.fill("#reFind input", "widgets quarter")
            p.press("#reFind input", "Enter")
            expect(p.locator("#reList .reRow")).to_have_count(1)
            expect(p.locator("#reList")).to_contain_text("Demo Widgets Inc.: Earnings results")
            p.fill("#reFind input", "")
            p.click("#reFind button")
            expect(p.locator("#reList .reRow")).to_have_count(4)

            # An article from another site, kept by the owner.
            count = len(asked)
            p.click("#reKeep summary")
            p.evaluate("navigator.clipboard.writeText('My headline\\nPasted words about <b>something</b>.')")
            p.click("#rePaste")
            expect(p.locator('#reAdd [name="text"]')).to_have_value("My headline\nPasted words about <b>something</b>.")
            p.click("#reAdd .primary")
            expect(page.locator("h2")).to_have_text("My headline")
            expect(page).to_contain_text("<b>something</b>")
            expect(p.locator("#reAllow")).not_to_be_checked()
            assert len(asked) == count
            p.click("#reDrop")
            p.click("#reYes")
            expect(p.locator("#reList .reRow")).to_have_count(4)

            # Where else the articles show up.
            p.click('nav [data-action="go:decisions"]')
            expect(p.locator("#deWorth .reRow")).to_have_count(2)  # The decision was opened already.
            expect(p.locator("#deWorth")).to_contain_text("About Demo Widgets Inc., which you follow")
            fits("decisions")
            p.click('nav [data-action="ask"]')
            p.fill("#question input", "What did the Fed say about demo widgets?")
            p.press("#question input", "Enter")
            expect(p.locator("#answer .reRow")).to_have_count(2)
            p.locator("#answer .reRow button").first.click()
            expect(p.locator("#reArticle")).to_be_visible()
            p.click("#allPages summary")
            p.click('nav [data-action="go:news"]')
            expect(p.locator("#nwArticles .reRow")).to_have_count(3)

            # Everything automatic on one page.
            p.click('nav [data-action="go:settings"]')
            expect(p.locator("[data-auto]")).to_have_count(8)
            expect(p.locator("[data-auto=weather] [data-switch]")).to_have_count(0)
            p.click("[data-auto=reading] [data-switch]")
            expect(p.locator("#auSaid")).to_have_text("Articles: on.")
            assert server.reading.saved()["on"]
            fits("automatic")
            p.click("[data-auto=reading] [data-switch]")
            expect(p.locator("#auSaid")).to_have_text("Articles: off.")
            assert not errors and not outside, (errors, outside)
            print("PASS reading, short menu and automatic page, synthetic articles")
        finally:
            context.close()
            server.shutdown()


if __name__ == "__main__":  # Only this part
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("ORACLE_TEST_BROWSER") or None)
        check_reading(b)
        b.close()
