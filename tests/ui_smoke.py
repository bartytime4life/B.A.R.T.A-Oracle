"""Optional full UI exercise. Only uses an isolated temp home and browser profile."""
from pathlib import Path
import contextlib, datetime, os, re, sys, tempfile, threading, json
from time import perf_counter, sleep, time
from unittest.mock import Mock, patch
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from connections import STOCKS
from feeds import APP, read_snapshot
from stock_public import Public
from oracle import OracleServer
from build_preview import build
from test_kalshi import book, listing, market
from ui_practice import check_practice
from ui_dreams import check_arena, check_records
from ui_moves import check_moves
from ui_odds import check_odds
from ui_picture import check_picture
from ui_strategies import check_strategies
from ui_reading import check_reading
from test_news import accession, feed, form4, report, row, submissions, trade, TICKER_FILE


def check_cpi_lock(browser):
    # Fixed time, disposable ledger. No account reader or live quote requests.
    with tempfile.TemporaryDirectory() as tmp, OracleServer(Path(tmp)) as server, patch("core.time") as clock:
        clock.time.return_value = 1799700000
        threading.Thread(target=server.serve_forever, daemon=True).start()
        p = browser.new_page(viewport={"width": 1300, "height": 800})
        p.set_default_timeout(5000)
        try:
            p.goto(server.launch_url)
            p.click('nav [data-action="go:cpi"]')
            expect(p.locator("#cpiLock button")).to_be_disabled()
            p.check("#cpiLock input")
            p.click("#cpiLock button")
            expect(p.locator("#cpiLock")).to_contain_text("Practice forecast saved")
            p.click('nav [data-action="go:forward"]')
            expect(p.locator(".forwardCase")).to_contain_text("CPI53-202612")
            p.click('nav [data-action="go:cpi"]')
            expect(p.locator("#cpiLock")).to_contain_text("already in use")
        finally:
            p.close()
            server.shutdown()


def check_managed(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    """Set up, stop, resume and start over with a pretend account."""
    # A Monday at 10 AM in New York, so that orders can fill. Prices are invented by the app itself.
    with tempfile.TemporaryDirectory() as tmp, OracleServer(Path(tmp)) as server, \
            patch("stock_paper._now", return_value=1799074800) as clock:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        p = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2 if shots else 1)
        p.set_default_timeout(5000)
        errors = []
        p.on("pageerror", lambda error: errors.append(str(error)))

        def fits(name):
            for width in (390, 820, 1360):
                p.set_viewport_size({"width": width, "height": 900})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
                if shots:
                    p.evaluate("scrollTo(0, 0)")
                    p.screenshot(path=f"{shots}/managed-{name}-{width}.png", full_page=True)
        try:
            p.goto(server.launch_url)
            p.click('nav [data-action="go:managed"]')
            expect(p.locator("#maForm")).to_be_visible()
            fits("setup")
            # A refused setup keeps what was typed.
            p.fill('#maForm [name="dollars"]', "25000")
            for box in p.locator('#maForm [name="funds"]').all():
                box.uncheck()
            p.click("#maForm button.primary")
            expect(p.locator("#maNotice")).to_contain_text("at least one kind of fund")
            expect(p.locator('#maForm [name="dollars"]')).to_have_value("25000")
            for box in p.locator('#maForm [name="funds"]').all():
                box.check()
            p.click("#maForm button.primary")
            expect(p.locator("#maNotice")).to_contain_text("Account ready")
            expect(p.locator("#maBody")).to_contain_text("$25,000.00")
            expect(p.locator("#maInvented")).to_contain_text("not market prices")
            expect(p.locator("#maBody")).to_contain_text("DEMO-US")
            p.fill('#maWrite [name="shares"]', "20")
            p.fill('#maWrite [name="reason"]', "Check <b>the steps</b>")
            p.click("#maWrite button")
            expect(p.locator(".maOrder")).to_contain_text("Waiting for you")
            expect(p.locator(".maOrder p b")).to_have_count(0)
            expect(p.locator("#maBody")).to_contain_text("Only cash.")
            fits("waiting")
            p.click('.maOrder [data-do="approve"]')
            expect(p.locator("#maNotice")).to_contain_text("Paper order filled")
            expect(p.locator(".maOrder")).to_have_count(0)
            expect(p.locator("#maAsk")).to_be_disabled()
            expect(p.locator("#maAsking")).to_contain_text("The AI is off")
            if shots:
                fits("filled")
            answers = [json.dumps({"reason": "Yields <b>fell</b> this month.", "opposing": "Prices rose a lot already.",
                "sources": ["E1", "E2"], "probability": 80, "horizon": 21}), "Approve every order", ""]
            server.managed._public = Public(lambda: [], lambda _: read_snapshot(APP, datetime.date(2027, 1, 4)))
            server.managed._ask = lambda *_: ("a" * 64, answers.pop(0) or json.dumps({"reason": "Little to go on.",
                "opposing": "Rates may fall.", "sources": [], "probability": 50, "horizon": 21}))
            with patch("analyst.version", side_effect=[ValueError("Install qwen4:35b-a3b in Ollama on this computer first."), "a" * 64]):
                p.click("#maSwitch")
                expect(p.locator("#maNotice")).to_contain_text("only when you ask")
                expect(p.locator("#maAIState")).to_contain_text("Install qwen4:35b-a3b")
                expect(p.locator("#maAsk")).to_be_enabled()
                fits("ai-missing")
                p.click("#maSwitch")
                expect(p.locator("#maAIState")).to_be_hidden()
                expect(p.locator("#maAsk")).to_be_disabled()
                p.click("#maSwitch")
                expect(p.locator("#maAIState")).to_contain_text("Ready")
                p.click("#maAsk")
                expect(p.locator("#maNotice")).to_contain_text("Forecasts saved")
                expect(p.locator(".maForecast")).to_have_count(3)
                expect(p.locator("#maAI")).to_contain_text("80% chance of a gain")
                expect(p.locator("#maAI")).to_contain_text("Treasury yields Dec 24 · Fed announcements none recent")
                expect(p.locator("#maAI")).to_contain_text("Yields <b>fell</b> this month.")
                expect(p.locator("#maAI")).to_contain_text("did not follow the format")
                expect(p.locator("#maAsk")).to_be_disabled()
                expect(p.locator(".maOrder")).to_have_count(0)
                fits("forecasts")
                p.click("#maPlan")
                expect(p.locator("#maNotice")).to_contain_text("Nothing is ordered")
                for words in ("What would change", "Why", "What it costs", "What could go wrong", "Prices rose a lot already."):
                    expect(p.locator("#maPlanCard")).to_contain_text(words)
                expect(p.locator(".maOrder")).to_have_count(0)
                fits("plan")
                p.click("#maPlanWrite")
                expect(p.locator("#maNotice")).to_contain_text("Each one needs your approval")
                assert p.locator(".maOrder").count() > 1
                expect(p.locator("#maPlan")).to_be_disabled()
                # One approval fills one order.
                count = p.locator(".maOrder").count()
                p.locator('.maOrder [data-do="approve"]').first.click()
                expect(p.locator("#maNotice")).to_contain_text("illed")
                expect(p.locator(".maOrder")).to_have_count(count - 1)
                while p.locator(".maOrder").count():
                    count = p.locator(".maOrder").count()
                    p.locator('.maOrder [data-do="reject"]').first.click()
                    expect(p.locator(".maOrder")).to_have_count(count - 1)
            if shots:
                fits("rejected")
            # A refused order keeps what was typed and is listed.
            p.fill('#maWrite [name="shares"]', "9000")
            p.fill('#maWrite [name="reason"]', "Too large on purpose")
            p.click("#maWrite button")
            expect(p.locator("#maNotice")).to_contain_text("Not enough pretend cash")
            expect(p.locator('#maWrite [name="shares"]')).to_have_value("9000")
            expect(p.locator("#maBody")).to_contain_text("Refused by your limits")
            p.fill('#maWrite [name="shares"]', "1")
            p.click("#maWrite button")
            expect(p.locator('.maOrder [data-do="approve"]')).to_be_enabled()  # Written before the clock moves
            clock.return_value += 7 * 3600
            p.click('.maOrder [data-do="approve"]')
            expect(p.locator("#maNotice")).to_contain_text("expired")
            p.click("#maCheck")
            expect(p.locator("#maNotice")).to_contain_text("market is closed")
            for _ in range(8):
                clock.return_value += 7 * 86400
                p.click("#maCheck")
                expect(p.locator("#maNotice")).to_contain_text("Prices checked")
            expect(p.locator("#maCompare tbody tr")).to_have_count(3)
            expect(p.locator("#maCompare")).to_contain_text("Under a year says very little")
            expect(p.locator("#maChart svg")).to_be_visible()
            fits("ready")
            p.click("#maStop")
            expect(p.locator("#maStopped")).to_be_visible()
            if shots:
                fits("stopped")
            p.click("#maStop")
            expect(p.locator("#maStopped")).to_have_count(0)
            p.click("#maBackup")
            expect(p.locator("#maNotice")).to_contain_text("Backup saved")
            if shots:
                fits("backup")
            p.click("#maAgain")
            p.fill('#maForm [name="dollars"]', "5000")
            p.click("#maForm button.primary")
            expect(p.locator("#maBody")).to_contain_text("Closed accounts")
            assert not errors, errors
            print("PASS managed account")
        finally:
            p.close()
            server.shutdown()


def check_paper_orders(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    """Write, approve, settle and stop paper orders on a synthetic contract."""
    final = {}

    def reply(url):
        rules = dict(title="Highest temperature in a <b>synthetic</b> city?", rules_primary="Synthetic rules",
                     close_time="2099-01-01T12:00:00Z")
        if "/series/" in url:
            return {"series": {"ticker": "DEMO", "fee_type": "quadratic", "fee_multiplier": 1}}
        if "/orderbook" in url:
            return book([["0.2110", "42.25"]], [["0.7650", "5.00"]])
        if "?" in url:
            return listing(market(**rules), cursor="")
        return {"market": market(**{**rules, **final})}

    with tempfile.TemporaryDirectory() as tmp, OracleServer(Path(tmp)) as server, \
            patch("kalshi._get", side_effect=reply) as get:
        server.core.dispatch("forwardEntry", {"step": "lock", "input": {
            "case": "DEMO-1", "rule": "Synthetic <i>rule</i> for the demo contract", "cohort": "practice",
            "prob": 6200, "cutoff": int(time()) + 86400, "model": "demo-1"}})
        sleep(1.1)  # An order can link only to a forecast locked before it.
        threading.Thread(target=server.serve_forever, daemon=True).start()
        p = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2 if shots else 1)
        p.set_default_timeout(5000)
        errors = []
        p.on("pageerror", lambda error: errors.append(str(error)))
        try:
            p.goto(server.launch_url)
            p.click('nav [data-action="go:paperOrders"]')
            expect(p.locator("#kpBody")).to_contain_text("Choose a contract")
            expect(p.locator('#top [data-action="export"]')).to_have_count(0)
            get.assert_not_called()
            expect(p.locator("#kpRule")).to_contain_text("New York high for")
            expect(p.locator("#kpRule")).to_contain_text("Practice")
            p.click('#kpBody [data-action="go:kalshi"]')
            p.select_option("#ksForm select", "")
            p.fill("#ksForm input", "demo")
            p.click("#ksForm button")
            p.click("#ksPaper")
            expect(p.locator('#kpForm [name="limit"]')).to_have_value("23.5")
            expect(p.locator("#kpBody h2 b")).to_have_count(0)
            p.fill('#kpForm [name="count"]', "8")
            p.fill('#kpForm [name="reason"]', "Check the approval steps")
            expect(p.locator("#kpLinks")).to_contain_text("locked before this order")
            p.select_option('#kpForm [name="forecast"]', index=1)
            p.click("#kpForm button.primary")
            expect(p.locator(".kpTicket")).to_contain_text("Waiting for you")
            expect(p.locator(".kpTicket")).to_contain_text("62%")
            expect(p.locator(".kpTicket i")).to_have_count(0)
            expect(p.locator("#kpBody")).to_contain_text("No open positions")
            for width in (390, 820, 1360):
                p.set_viewport_size({"width": width, "height": 900})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                if shots:
                    p.evaluate("scrollTo(0, 0)")
                    p.screenshot(path=f"{shots}/paper-{width}.png", full_page=True)
            p.click('.kpTicket [data-do="approve"]')
            expect(p.locator("#kpNotice")).to_contain_text("Bought 5 of 8")
            expect(p.locator(".kpTicket")).to_have_count(0)
            expect(p.locator("#kpBody")).to_contain_text("Forecast 62% · Paid 23.5¢")
            p.click("#kpSettle")
            expect(p.locator("#kpNotice")).to_contain_text("1 still waiting")
            final.update(status="finalized", result="yes", settlement_value_dollars="1.0000")
            p.click("#kpSettle")
            expect(p.locator("#kpNotice")).to_contain_text("1 settled")
            expect(p.locator("#kpBody")).to_contain_text("$3.76")
            board = p.locator("#kpBoard")
            expect(board.locator("tbody tr")).to_contain_text(["Practice"])
            expect(board.locator("tbody tr")).to_contain_text(["23.5¢"])
            p.click("#kpLock summary")
            p.fill('#kpRules [name="strategy"]', "Synthetic <b>rule</b>")
            p.fill('#kpRules [name="rules"]', "Buy one Yes below 20 cents")
            p.click("#kpRules button")
            expect(p.locator("#kpNotice")).to_contain_text("Rules locked")
            expect(board.locator("tbody tr")).to_have_count(2)
            expect(board.locator("tbody b b")).to_have_count(0)
            p.click(".kpProof summary")
            expect(p.locator(".kpProof")).to_contain_text("0 so far")
            for width in (390, 1360):
                p.set_viewport_size({"width": width, "height": 900})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                if shots:
                    p.screenshot(path=f"{shots}/board-{width}.png", full_page=True)
            if shots:
                p.screenshot(path=f"{shots}/paper-settled.png", full_page=True)
            final.clear()
            # A refused order keeps what was typed.
            p.fill('#kpForm [name="count"]', "9999")
            p.fill('#kpForm [name="reason"]', "Too large on purpose")
            expect(p.locator("#kpLinks")).to_contain_text("locked before this order")
            p.select_option('#kpForm [name="forecast"]', index=1)
            p.click("#kpForm button.primary")
            expect(p.locator("#kpNotice")).to_contain_text("5%")
            expect(p.locator('#kpForm [name="reason"]')).to_have_value("Too large on purpose")
            expect(p.locator('#kpForm [name="forecast"] option:checked')).to_contain_text("DEMO-1")
            p.click("#kpStop")
            expect(p.locator("#kpBlocked")).to_be_visible()
            expect(p.locator("#kpForm button.primary")).to_be_disabled()
            p.click("#kpStop")
            expect(p.locator("#kpBlocked")).to_have_count(0)
            p.click("#kpBackup")
            expect(p.locator("#kpNotice")).to_contain_text("Backup saved")
            assert not errors, errors
            print("PASS Kalshi paper orders, synthetic replies")
        finally:
            p.close()
            server.shutdown()


def check_private_view(browser):
    # Substitute the reader before the server starts. Never use operator files.
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.BalanceReader") as reader, patch("oracle.Connections") as keys, \
            OracleServer(Path(tmp), kalshi_balance=True) as server:
        keys.return_value.dispatch.return_value = {"window": False, "notice": "", "services": []}
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            read = reader.return_value.read
            read.return_value = dict(available="123.4500", portfolio="1.0075",
                                     updated=None, received="2025-01-02T12:00:00+00:00")
            p = browser.new_page(viewport={"width": 390, "height": 850})
            p.set_default_timeout(4000)
            p.clock.install()
            p.goto(server.launch_url)
            expect(p.locator("#deSetup")).to_be_visible()
            p.click('#top [data-action="menu"]')
            p.click('nav [data-action="go:kalshi"]')
            expect(p.locator("#ksReadBalance")).to_be_visible()
            expect(p.locator('#top [data-action="export"]')).to_have_count(0)
            expect(p.locator("#ksStatus")).to_contain_text("No balance requested")
            expect(p.locator("#ksReadBalance")).to_be_disabled()
            expect(p.locator("#ksVerify")).to_be_disabled()
            p.check("#ksReadOnly")
            read.assert_not_called()
            with patch.object(reader.return_value, "read", return_value={"verified": True}) as verify:
                p.click("#ksVerify")
                expect(p.locator("#ksStatus")).to_contain_text("accepted the read")
                expect(p.locator("#ksAmounts")).to_be_hidden()
                verify.assert_called_once_with({"optIn": True, "readOnlyConfirmed": True}, verify_only=True)
            p.click("#ksReadBalance")
            box = p.locator("#ksAmounts")
            expect(box).to_contain_text("123.45")
            expect(box).to_contain_text("1.0075")
            read.assert_called_once_with({"optIn": True, "readOnlyConfirmed": True}, verify_only=False)
            expect(p.locator("#ksStatus")).to_contain_text("read succeeded")
            expect(p.locator("#ksReadBalance")).to_have_text("Refresh balance")
            for width in [390, 1360]:
                p.set_viewport_size({"width": width, "height": 850})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            p.clock.fast_forward(61000)
            expect(box).to_have_text("")
            p.click("#ksReadBalance")
            expect(box).to_contain_text("123.45")
            p.click("#ksHideBalance")
            expect(box).to_have_text("")
            delayed = []
            p.route("**/api", lambda route: delayed.append(route), times=1)
            p.click("#ksReadBalance")
            expect(p.locator("#ksReadBalance")).to_be_disabled()
            p.click("#ksHideBalance")
            with p.expect_response("**/api"):
                delayed[0].fulfill(json=read.return_value)
            expect(p.locator("#ksReadBalance")).to_be_enabled()
            expect(box).to_have_text("")
            p.click("#ksReadBalance")
            expect(box).to_contain_text("123.45")
            p.click('[data-action="go:journal"]')
            expect(p.locator("main h1")).to_contain_text("Decision journal")
            expect(p.locator("body")).not_to_contain_text("123.45")
            p.click('[data-action="go:kalshi"]')
            expect(box).to_have_text("")
            assert read.call_count == 3
            expect(p.locator("#ksReadBalance")).to_be_disabled()
            p.check("#ksReadOnly")
            from kalshi import Unavailable
            reader.return_value.cooldown.return_value = 5
            read.side_effect = Unavailable("Synthetic access denied")
            p.click("#ksReadBalance")
            expect(box).to_contain_text("Synthetic access denied")
            expect(box).not_to_contain_text("123.45")
            expect(p.locator("#ksReadBalance")).to_have_text("Retry balance")
            expect(p.locator("#ksReadBalance")).to_be_disabled()
            expect(p.locator("#ksRetry")).to_contain_text("Retry manually")
            p.clock.fast_forward(6000)
            expect(p.locator("#ksReadBalance")).to_be_enabled()
            assert read.call_count == 4
            read.side_effect = None
            p.click("#ksReadBalance")
            expect(box).to_contain_text("123.45")
            p.uncheck("#ksReadOnly")
            expect(box).to_have_text("")
            expect(p.locator("#ksReadBalance")).to_be_disabled()
            p.once("dialog", lambda d: d.dismiss())
            p.click("#ksShutdown")
            expect(p.locator("#ksShutdown")).to_be_enabled()
            p.once("dialog", lambda d: d.accept())
            p.click("#ksShutdown")
            expect(p.locator("h1")).to_have_text("Oracle stopped")
            assert p.evaluate("sessionStorage.getItem('session') === null")
            p.close()
            print("PASS opt-in balance, synthetic reader")
        finally:
            server.shutdown()


def check_journal_retry(browser, url):
    p = browser.new_page(viewport={"width": 1360, "height": 900})
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    try:
        p.goto(url)
        def fail_events(route):
            if route.request.post_data_json.get("action") == "events":
                route.fulfill(status=503, json={"error": "Synthetic outage"})
            else:
                route.continue_()
        p.route("**/api", fail_events)
        p.click('nav [data-action="go:journal"]')
        expect(p.locator("main [role=alert]")).to_contain_text("Could not load the journal")
        expect(p.locator("#note")).to_have_count(0)
        p.unroute("**/api", fail_events)
        p.get_by_role("button", name="Retry journal").click()
        expect(p.locator("#note")).to_be_visible()
        assert not errors, errors
        print("PASS journal retry")
    finally:
        p.close()


def check_heatmap(browser, url):
    for width in (390, 820, 1360):
        p = browser.new_page(viewport={"width": width, "height": 900}, has_touch=True)
        try:
            p.goto(url)
            grid = p.locator(".heatgrid")
            active = grid.locator('button[tabindex="0"]')
            expect(active).to_have_count(1)
            cells = grid.locator("button")
            assert cells.evaluate_all("""xs => xs.every(x => x.offsetWidth >= 24 && x.offsetHeight >= 24
                && x.getAttribute('aria-label').split(' · ').length === 4)""")
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
            active.focus()
            original = active.get_attribute("data-action")
            p.keyboard.press("ArrowLeft")
            previous = active.get_attribute("data-action")
            assert previous != original
            p.keyboard.press("ArrowUp")
            assert active.get_attribute("data-action") != previous
            p.keyboard.press("ArrowDown")
            expect(active).to_have_attribute("data-action", previous)
            p.keyboard.press("ArrowRight")
            expect(active).to_have_attribute("data-action", original)
            p.keyboard.press("Home")
            p.keyboard.press("ArrowLeft")
            selected = active.get_attribute("data-action")
            p.keyboard.press("Enter")
            expect(p.locator("#day")).to_have_value(selected.split(":")[1].split(",")[0])
            expect(active).to_be_focused()
            cells.last.tap()
            expect(active).to_have_attribute("data-action", re.compile(",13$"))
        finally:
            p.close()
    print("PASS heatmap keyboard and touch")


def check_real_prices(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    """The second account, with a stand-in for the price helper. Nothing is requested from Alpaca."""
    quotes = {f: {"bid": 7_999, "ask": 8_001, "bidSize": 300, "askSize": 300, "time": 1799074800, "halted": False}
              for f in ("us", "world", "bonds")}
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.Connections") as keys, patch("oracle.BalanceReader"), \
            OracleServer(Path(tmp), kalshi_balance=True) as server, \
            patch("analyst.version", return_value="a" * 64), \
            patch("stock_paper._now", return_value=1799074800) as clock, patch("stock_feed.ask") as helper:
        keys.return_value.dispatch.return_value = {"window": False, "notice": "", "services": [
            {"service": key, "name": name, "state": "none", "message": "", "where": None, "copies": [], "movable": False}
            for key, name in STOCKS.items()]}
        threading.Thread(target=server.serve_forever, daemon=True).start()
        p = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2 if shots else 1)
        p.set_default_timeout(5000)
        try:
            p.goto(server.launch_url)
            p.click('nav [data-action="go:managed"]')
            expect(p.locator("#maInvented")).to_be_visible()
            p.click('[data-prices="real"]')
            expect(p.locator("#maReal")).to_contain_text("one exchange")
            expect(p.locator("#maInvented")).to_have_count(0)
            helper.assert_not_called()
            helper.side_effect = ValueError("No Alpaca paper key is set up. Open Connections to add one.")
            p.click("#maForm button.primary")
            expect(p.locator("#maNotice")).to_contain_text("Open Connections")
            p.click('#maWhich [data-action="go:connections"]')
            for key in STOCKS:
                expect(p.locator(f"#cn-{key} [data-stock=Add]")).to_have_text("Add key")
            if shots:
                p.screenshot(path=f"{shots}/keys.png", full_page=True)
            p.click('nav [data-action="go:managed"]')
            helper.side_effect = None
            helper.return_value = {"quotes": quotes, "actions": []}
            p.click("#maForm button.primary")
            expect(p.locator("#maBody")).to_contain_text("SPYM")
            expect(p.locator("#maAsking")).to_contain_text("Lock the AI’s test first")
            expect(p.locator("#maAsk")).to_be_disabled()
            p.click("#maSwitch")
            expect(p.locator("#maAIState")).to_contain_text("Ready")
            expect(p.locator("#maAsk")).to_be_disabled()
            expect(p.locator("#maTest")).to_contain_text("52 separate periods")
            if shots:
                p.locator("#maTest").screenshot(path=f"{shots}/test-open.png")
            p.click("#maLock button")  # Refused by the browser until the box is ticked
            expect(p.locator("#maLock")).to_be_visible()
            p.check("#maLock input")
            p.click("#maLock button")
            expect(p.locator("#maNotice")).to_contain_text("cannot be changed")
            expect(p.locator("#maLock")).to_have_count(0)
            expect(p.locator("#maTest")).to_contain_text("Not shown to beat the plain mix")
            expect(p.locator("#maTest")).to_contain_text("0 of 52")
            expect(p.locator("#maAsk")).to_be_enabled()
            if shots:
                p.locator("#maTest").screenshot(path=f"{shots}/test-locked.png")
            clock.return_value += 9 * 86400
            for q in quotes.values():
                q["time"] = clock.return_value
            p.click("#maCheck")
            expect(p.locator("#maAsking")).to_contain_text("Next · Jan 19")
            gate = threading.Event()
            with patch("analyst.version", side_effect=lambda **_: gate.wait(10) and "b" * 64):  # Another model file
                for _ in range(2):
                    p.click("#maSwitch")
                expect(p.locator("#maSwitch")).to_have_text("Turn the AI off")
                p.click("#maSwitch")  # Off again before the slow check of the model has answered
                expect(p.locator("#maSwitch")).to_have_text("Turn the AI on")
                with p.expect_response(lambda r: "changed" in r.text()):
                    gate.set()
                p.wait_for_timeout(200)
                expect(p.locator("#maSwitch")).to_have_text("Turn the AI on")
                p.click("#maSwitch")
                expect(p.locator("#maTest")).to_contain_text("no longer fits")
                p.check("#maLock input")
                p.click("#maLock button")
                expect(p.locator("#maTest")).to_contain_text("shared by 2 tries")
                expect(p.locator("#maLock")).to_have_count(0)
            expect(p.locator("#maMissed summary")).to_have_text("Missed weeks · 2")
            expect(p.locator("#maAsk")).to_be_disabled()
            p.click("#maPlan")
            p.click("#maPlanWrite")
            p.locator('.maOrder [data-do="approve"]').first.click()
            expect(p.locator("#maNotice")).to_contain_text("Paper order filled")
            for width in (390, 820, 1360):
                p.set_viewport_size({"width": width, "height": 900})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                if shots:
                    p.screenshot(path=f"{shots}/real-{width}.png", full_page=True)
            p.click('[data-prices="invented"]')
            expect(p.locator("#maForm")).to_be_visible()
            expect(p.locator("#maInvented")).to_be_visible()
            print("PASS real prices, synthetic helper")
        finally:
            p.close()
            server.shutdown()


def check_decisions(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    """A pretend month on the first page. Prices, sources, keys and the AI are stand-ins."""
    from record_files import LEDGERS
    from stock_job import Job
    from stock_paper import StockPaper
    from stock_prices import stamp
    from test_stock_weekly import Real
    from test_stock_forecasts import FED, Priced, RATES, reply as said
    at = lambda month, day, *clock: stamp(datetime.date(2027, month, day), clock or (10, 0))
    keys = {"alpaca": "none", "eodhd": "none"}
    listed = lambda *_: {"window": False, "notice": "", "services": [
        {"service": k, "name": STOCKS[k], "state": v, "message": "", "where": None, "copies": [], "movable": False} for k, v in keys.items()]}
    def add(action, payload):
        if action == "connectionAdd":
            keys[payload["service"]] = "saved"
        return listed()
    answers = {"now": said(probability=86, reason="Yields <b>fell</b> this month.", opposing="Prices rose a lot already.")}
    sources = {"down": False}
    class Sources:
        def load(self, now):
            if sources["down"]:
                raise ValueError("US Treasury yields could not be loaded, so no forecast was saved.")
            return RATES, FED
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.Connections") as fake, patch("oracle.BalanceReader"), patch("oracle.Job"), \
            OracleServer(Path(tmp), kalshi_balance=True) as server, patch("analyst.version", return_value="a" * 64) as installed, \
            patch("stock_paper._now", return_value=at(1, 4, 9, 45)) as clock:
        fake.return_value.dispatch.side_effect = add
        fake.return_value._stock_key.side_effect = lambda k: {"state": keys[k], "message": ""}
        def desk():
            return StockPaper(Path(tmp), prices=prices, study=study, public=Sources(), ask=lambda *_: ("a" * 64, answers["now"]))
        prices, study, told = Real(), Priced(), []
        server.market.close()
        server.market = desk()
        run = lambda: Job(server.market, told.append).tick()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        p = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2 if shots else 1)
        p.set_default_timeout(5000)
        errors, presses = [], []
        p.on("pageerror", lambda error: errors.append(str(error)))

        def fits(name):
            for width in (390, 1360):
                p.set_viewport_size({"width": width, "height": 900})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
                if shots:
                    p.evaluate("scrollTo(0, 0)")
                    p.screenshot(path=f"{shots}/decisions-{name}-{width}.png", full_page=True)

        def look():
            p.click('nav [data-action="go:decisions"]')
            p.wait_for_function("() => !document.querySelector('#deNotice')?.textContent.startsWith('Opening')")

        def decide(what):
            """Press one button on each card, until none is left."""
            while (cards := p.locator(".deCard")).count():
                before = cards.first.get_attribute("data-id")
                cards.first.locator(f'[data-do="{what}"]').click()
                presses.append(what)
                expect(p.locator(f'.deCard[data-id="{before}"]')).to_have_count(0)
        try:
            p.goto(server.launch_url)
            step = lambda name: p.locator(f'[data-step="{name}"]')
            for name in ("alpaca", "eodhd", "amount", "test", "job"):
                expect(step(name)).to_be_visible()
            expect(step("test").locator("button")).to_be_disabled()
            fits("setup")
            for name in keys:
                step(name).locator("[data-add]").click()
                expect(step(name)).to_have_count(0)
            p.fill('#deForm [name="maxLossPct"]', "60")
            p.click("#deForm button")
            expect(p.locator("#deNotice")).to_contain_text("Account ready")
            expect(step("amount")).to_have_count(0)
            p.click("#deLock button")  # Refused by the browser until the box is ticked
            expect(step("test")).to_be_visible()
            p.check("#deLock input")
            p.click("#deLock button")
            expect(p.locator("#deNotice")).to_contain_text("cannot be changed")
            p.click('[data-job="on"]')
            expect(p.locator("#deNotice")).to_contain_text("You decide")
            expect(p.locator("#deSetup")).to_have_count(0)
            expect(p.locator("#deNothing")).to_contain_text("The first week has not run yet. Oracle looks again on Jan 4, 2027")

            # A normal week. While the job works, the page shows the step.
            server.market.live = {"step": "ai", "detail": "us"}
            look()
            expect(p.locator("#deLive [aria-current]")).to_contain_text("Ask the AI about each fund · US large companies")
            fits("working")
            server.market.live = None
            clock.return_value = at(1, 4)
            assert run()
            look()
            first = p.locator(".deCard").first
            expect(first.locator("h2")).to_contain_text(re.compile(r"Buy \d+ shares of DEMO-US for about \$"))
            for text in ("Why", "The AI’s case against its own answer", "Prices rose a lot already.", "Share of the account", "Expires"):
                expect(first).to_contain_text(text)
            assert told == [p.locator(".deCard").count()]
            fits("week")
            first.locator(".deHow > summary").click()
            for text in ("Prices used", "Treasury yields", "86% chance", "Yields <b>fell</b> this month.", "Points from the AI",
                         "cut this order", "Not shown to beat the plain mix.", "0 of 52 periods"):
                expect(first.locator(".deHow")).to_contain_text(text)
            fits("opened")
            first.locator(".deHow details summary").click()
            expect(first.locator(".deHow details")).to_contain_text("Request to the local model")
            expect(first.locator(".deHow details pre").last).to_contain_text("Yields <b>fell</b> this month.")
            expect(first.locator(".deHow details pre b")).to_have_count(0)
            fits("exact-question")
            decide("approve")
            assert len(presses) == told[0], (presses, told)  # One press for each decision
            expect(p.locator("#dePast")).to_contain_text("Filled")
            expect(p.locator("#deActivity")).to_contain_text("Weekly work · Done")
            expect(p.locator("#deActivity")).to_contain_text("No automatic copy of this record yet.")

            # A second copy. The other drive is a stand-in, because the test has one disk.
            p.click('[data-key="second"] summary')
            p.fill('#deSecond [name="folder"]', tmp)
            p.click('#deSecond [type="submit"]')
            expect(p.locator("#deNotice")).to_contain_text("on the same disk as Oracle")
            other = tempfile.TemporaryDirectory()
            seconds = [server.copies.second(k) for k in LEDGERS]
            with contextlib.ExitStack() as stack:
                for one in seconds:
                    stack.enter_context(patch.object(one, "_check", lambda *_, **_k: None))
                p.fill('#deSecond [name="folder"]', other.name)
                p.click('#deSecond [type="submit"]')
                expect(p.locator("#deNotice")).to_contain_text("Second copies saved and checked")
                expect(p.locator("#deCopies")).to_contain_text(re.compile("(Furthest behind|The oldest): the .*, copied Jan 4, 10:00 AM"))
            other.cleanup()
            for one in seconds:
                one.send([(at(1, 4), Path(tmp))])
            look()
            expect(p.locator("#deCopies .red")).to_contain_text("could not be reached")
            expect(p.locator('[data-key="second"]')).to_contain_text("not encrypted")
            p.click('[data-key="second"] summary')
            fits("second")
            with patch("record_copies.subprocess.Popen") as opened:
                p.click("#deRestore")
                expect(p.locator("#deNotice")).to_contain_text("A separate window is open")
            assert opened.call_count == 1
            p.click("#deSecondOff")
            expect(p.locator("#deCopies")).to_contain_text("Second copy · not set up")

            # A week without a view. The price moves before one approval, and one order expires.
            clock.return_value = at(1, 5)
            run()
            answers["now"] = said(probability=63)
            clock.return_value = at(1, 11)
            assert run()
            look()
            expect(p.locator(".deCard").first).to_contain_text("Plain mix")
            count = p.locator(".deCard").count()
            prices.price = {f: (b * 103 // 100, a * 103 // 100) for f, (b, a) in prices.price.items()}
            p.locator('.deCard [data-do="approve"]').first.click()
            expect(p.locator("#deNotice")).to_contain_text("A fresh card shows the new price")
            expect(p.locator(".deCard")).to_have_count(count)
            expect(p.locator("#deBody")).to_contain_text("so this card replaces it")
            fits("fresh")
            clock.return_value = at(1, 11, 16, 0)
            look()
            expect(p.locator(".deCard")).to_have_count(0)
            expect(p.locator("#dePast")).to_contain_text("Expired")

            # After a Monday holiday: a source fails, Oracle restarts halfway, and the week still finishes once.
            clock.return_value, sources["down"] = at(1, 19), True
            assert run()
            look()
            expect(p.locator("#deNothing")).to_contain_text("tries again in half an hour")
            p.locator("#deActivity summary").first.click()
            expect(p.locator("#deActivity")).to_contain_text("Failed · US Treasury yields could not be loaded")
            fits("failed")
            clock.return_value, sources["down"] = at(1, 19, 10, 30), False
            server.market.job_begin("2027-01-19")
            server.market.close()
            server.market = desk()
            assert run() and not run()
            look()
            expect(p.locator("#deActivity")).to_contain_text("Interrupted")
            expect(p.locator(".deCard").first).to_be_visible()
            decide("reject")

            # Another model file needs a new test, and the page says so even after the setup was finished.
            installed.return_value = "b" * 64
            look()
            expect(step("test")).to_contain_text("the old test no longer fits")
            expect(p.locator("#deSetup [data-step]")).to_have_count(1)
            installed.return_value = "a" * 64
            look()
            expect(p.locator("#deBody")).to_contain_text("Past decisions")
            expect(p.locator("#deSetup")).to_have_count(0)

            # A missed week, then a stopped account that never resumes by itself.
            clock.return_value = at(1, 27)
            run()
            look()
            expect(p.locator("#deActivity")).to_contain_text("Jan 25, 2027 · Missed week")
            p.click("#deStop")
            expect(p.locator("#deNotice")).to_contain_text("Account stopped")
            clock.return_value = at(2, 1)
            assert not run()
            look()
            expect(p.locator("#deNothing")).to_contain_text("Only you can resume it")
            fits("stopped")
            p.click('[data-key="self"] summary')
            p.click("#deManual")
            expect(p.locator("#maReal")).to_be_visible()
            assert not errors, errors
            print("PASS decisions, a pretend month")
        finally:
            p.close()
            server.shutdown()
            server.market.close()


def check_bad_day(browser, shots=os.environ.get("ORACLE_TEST_SHOTS")):
    """Everything goes wrong at once, on made-up records: a restart that stopped the weather checks, a refused key,
    an unplugged drive, a failed week, and an evening order that is not prepared. One press for each."""
    import field55
    import stock_feed
    from datetime import timezone
    from record_files import LEDGERS
    from stock_job import Job
    from stock_paper import StockPaper
    from stock_prices import stamp
    from test_forward55 import CLI, fake
    from test_stock_forecasts import FED, Priced, RATES, reply as said
    from test_stock_weekly import Real
    at = lambda day, *clock: stamp(datetime.date(2027, 1, day), clock)
    good = datetime.datetime(2027, 1, 7, 7, 10, tzinfo=timezone.utc)  # The made-up climate report is out.
    now, timer, down = [int(good.timestamp())], ["active"], [False]
    moment = lambda: datetime.datetime.fromtimestamp(now[0], timezone.utc)
    collect = field55.collect

    def weather(url):
        """A climate report that is always a few minutes old."""
        if "CLI" not in url or now[0] < at(8, 0, 0):
            return fake(url)
        return (CLI.replace("070635", "112325").replace("135 AM EST THU JAN 7", "625 PM EST MON JAN 11")
                .replace("JANUARY 6", "JANUARY 11").replace("YESTERDAY", "VALID TODAY AS OF").encode())
    keys = lambda *_: {"window": False, "notice": "", "services": [{"service": k, "name": n, "state": "saved", "message": "", "where": None,
                                                                   "copies": [], "movable": False} for k, n in STOCKS.items()]}

    def schedule(home, action="status", **_):
        if action == "enable":
            timer[0] = "active"
        return timer[0]

    class Sources:
        def load(self, _now):
            if down[0]:
                raise ValueError("US Treasury yields could not be loaded, so no forecast was saved.")
            return RATES, FED
    with contextlib.ExitStack() as stack:
        tmp, drive = (Path(stack.enter_context(tempfile.TemporaryDirectory())) for _ in range(2))
        for one in (patch("oracle.Connections"), patch("oracle.BalanceReader"), patch("oracle.Job"), patch("oracle.Copies.start"), patch("oracle.Needs.start"), patch("oracle.Evening.start"),
                    patch("analyst.version", return_value="a" * 64), patch("stock_paper._now", lambda: now[0]), patch("kalshi_paper._now", lambda: now[0]),
                    patch.object(field55, "scheduler", schedule), patch.object(field55, "collect", lambda home, **_: collect(home, weather, moment))):
            stack.enter_context(one)
        server = stack.enter_context(OracleServer(tmp, kalshi_balance=True))
        server.connections.dispatch.side_effect = keys
        server.connections._stock_key.side_effect = lambda _: {"state": "saved", "message": ""}
        server.market.close()
        server.market = StockPaper(tmp, prices=Real(), study=Priced(), public=Sources(), ask=lambda *_: ("a" * 64, said()))
        notes = server.needs.tell = Mock()
        job = Job(server.market, Mock(), Mock())
        ask = server.market.dispatch
        for second in (server.copies.second(k) for k in LEDGERS):
            def check(folder, known, second=second):
                if not folder.is_dir():
                    raise OSError
            stack.enter_context(patch.object(second, "_check", check))

        # A good start: set up, one finished week, a good weather check, copies on the drive, rules locked.
        now[0] = at(4, 10, 0)
        ask("managedSetup", {"setup": {"dollars": 10_000, "goal": "balance", "years": 10, "maxLossPct": 60, "reservePct": 5, "funds": ["us", "world", "bonds"]}, "restart": False})
        ask("managedLock", {"confirm": "lock"})
        ask("managedJob", {"on": True})
        job.tick()
        for order in ask("managedStatus", {})["waiting"]:
            ask("managedReject", {"id": order["id"]})
        now[0] = int(good.timestamp())
        server.orders.dispatch("paperRules", {"strategy": "NYC high NYH1", "rules": "The fixed rule"})
        field55.collect(tmp)
        for key in LEDGERS:
            if (tmp / key).exists():
                os.utime(tmp / key, (now[0] - 1,) * 2)
        server.copies.dispatch("recordCopyFolder", {"folder": str(drive)})
        threading.Thread(target=server.serve_forever, daemon=True).start()
        p = browser.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=2 if shots else 1)
        p.set_default_timeout(8000)
        errors, presses = [], []
        p.on("pageerror", lambda error: errors.append(str(error)))
        need = lambda kind: p.locator(f'[data-need="{kind}"]')

        def look():
            p.click('nav [data-action="go:decisions"]')
            expect(p.locator("#deNeeds > *")).to_be_visible()

        def fits(name):
            for width in (390, 1360):
                p.set_viewport_size({"width": width, "height": 900})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
                if shots:
                    p.evaluate("scrollTo(0, 0)")
                    p.screenshot(path=f"{shots}/needs-{name}-{width}.png", full_page=True)

        def press(kind):
            presses.append(kind)
            need(kind).locator("button").click()
        try:
            p.goto(server.launch_url)
            look()
            expect(p.locator("#deAllWell")).to_contain_text("Nothing needs you. Next: Weather check on Jan 7, 2:40 AM New York time.")
            fits("empty")

            # The bad day, Monday January 11
            timer[0], down[0] = "off", True  # A restart stopped the timer, and it was not turned on again.
            for clock in ((10, 0), (10, 30)):
                now[0] = at(11, *clock)
                job.tick()
            now[0] = at(11, 18, 30)
            stock_feed.heard("eodhd", stock_feed.HELPERS["eodhd"]["auth"])
            away = drive.with_name(drive.name + "-away")
            drive.rename(away)
            os.utime(server.market.path, (now[0] - 1,) * 2)
            server.market.job_copy()
            server.market.job_second()
            server.copies.tick()
            look()
            expect(p.locator("[data-need]")).to_have_count(5)
            assert p.locator("[data-need]").evaluate_all("els => els.map(e => e.dataset.need)") == ["weather", "rule", "week", "keys", "copies"]
            expect(need("weather")).to_contain_text("can’t be scored after a gap of more than 65 minutes")
            fits("bad-day")
            server.needs.notes()
            server.needs.notes()
            assert notes.call_count == 4, notes.call_args_list  # The week has its own note from the weekly work.

            good_again = now[0]
            press("weather")
            expect(p.locator("#deNotice")).to_contain_text("The weather checks are on. One ran just now.")
            expect(need("weather")).to_have_count(0)
            press("rule")
            expect(p.locator("#deNotice")).to_contain_text("Skipped. The afternoon forecast is missing.")
            expect(need("rule")).to_have_count(0)
            press("week")
            expect(need("week")).to_have_count(0)
            expect(p.locator('#deActivity details[open]')).to_contain_text("US Treasury yields could not be loaded")
            away.rename(drive)
            press("copies")
            expect(need("copies")).to_have_count(0)
            press("keys")
            expect(p.locator("#connections")).to_be_visible()
            stock_feed.heard("eodhd")  # The owner replaced the key there, and the service accepted it.
            look()
            expect(p.locator("#deAllWell")).to_contain_text("Nothing needs you.")
            assert presses == ["weather", "rule", "week", "copies", "keys"] and now[0] == good_again

            # The evening switch, off until it is pressed
            p.click('nav [data-action="go:paperOrders"]')
            p.click("#kpEveningSwitch")
            expect(p.locator("#kpNotice")).to_contain_text("You still approve or reject it.")
            expect(p.locator("#kpEveningSwitch")).to_have_text("Turn off evening orders")
            fits("evening")
            assert server.evening.dispatch("evening", {})["on"]
            p.click("#kpEveningSwitch")
            expect(p.locator("#kpEveningSwitch")).to_have_text("Turn on evening orders")

            # A part that is broken is named, and the page never says that all is well.
            with patch.object(server.copies, "status", side_effect=ValueError), patch("sys.stderr"):
                server.needs._found.clear()
                look()
                expect(p.locator("#deUnknown")).to_contain_text("Oracle could not check the copies of your records just now.")
                expect(p.locator("#deCompare")).to_be_visible()
                expect(p.locator("#deAllWell")).to_have_count(0)
            # An account that can't be read hides neither the list nor the way back.
            timer[0] = "off"
            server.needs._found.clear()
            with patch.object(server.market, "_managedStatus", side_effect=ValueError("This record could not be read.")), patch("sys.stderr"):
                look()
                expect(p.locator("#deNotice")).to_have_text("This record could not be read.")
                expect(need("weather")).to_be_visible()
                expect(p.locator("#deAllWell")).to_have_count(0)
                p.click('[data-key="second"] > summary')
                expect(p.locator("#deRestore")).to_be_enabled()
                with patch.object(server.copies, "ask", return_value={}) as asked:
                    p.click("#deRestore")
                    expect(p.locator("#deNotice")).to_contain_text("Choose the folder there.")
                    assert asked.call_count == 1
                expect(p.locator("#deRestore")).to_be_enabled()
            look()
            expect(p.locator("#deCompare")).to_be_visible()
            assert not errors, errors
            print(f"PASS a bad day, {len(presses)} presses for 5 problems")
        finally:
            p.close()
            server.shutdown()
            server.market.close()
            stock_feed.heard = lambda *_: None


def check_settings(browser):
    """The installed app's update note and settings. The changes themselves are tested without a page."""
    state = {"installed": True, "version": "1.1", "home": "/records", "contents": ["oracle.sqlite3"], "copies": "/copies", "new": None, "checked": None, "checkProblem": "", "back": None,
             "login": False, "wait": "", "work": None, "problem": "", "ends": None, "last": None}
    new = {"id": 2, "name": "1.2", "notes": "- <img src=x onerror=alert(1)>", "size": 9, "later": False}
    calls = []

    def answer(action, payload):
        if action not in ("appStatus", "appLook"):
            calls.append((action, payload))
        if action == "appCheck":
            state.update(new=new, checked=1799074800)
        if action == "appLater":
            state["new"] = {**new, "later": True}
        if action == "appLogin":
            state["login"] = payload["on"]
        if action == "appUpdate":
            state.update({"ends": 2} if not payload["endTest"] else {"work": {"step": "switch", "done": 0}})
        return state
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.Connections"), patch("oracle.BalanceReader"), patch("oracle.Job"), \
            OracleServer(Path(tmp), kalshi_balance=True) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        p = browser.new_page(viewport={"width": 1300, "height": 850})
        p.set_default_timeout(5000)
        errors = []
        p.on("pageerror", lambda error: errors.append(str(error)))
        settings = lambda: p.click('nav [data-action="go:settings"]')
        try:
            p.goto(server.launch_url)
            settings()
            expect(p.locator("#settings")).to_contain_text("This copy runs from a folder")
            server.app = Mock(ACTIONS={"appStatus", "appCheck", "appLook", "appLater", "appLogin", "appUpdate", "appBack", "appSeen", "appUninstall"})
            server.app.dispatch.side_effect = answer
            settings()
            expect(p.locator("#apVersion h2")).to_have_text("Version 1.1")
            p.click('[data-ap="check"]')
            expect(p.locator(".apNotes")).to_have_text(new["notes"])
            expect(p.locator(".apNotes img")).to_have_count(0)
            p.evaluate("document.querySelector('[data-ap=update]').click()")  # Not a press by a person
            p.check("#apLogin input")
            expect(p.locator("#apLogin input")).to_be_checked()
            assert calls == [("appCheck", {}), ("appLogin", {"on": True})], calls
            state["wait"] = "The weekly work is due today."
            p.click('nav [data-action="go:decisions"]')
            expect(p.locator('#apNote [data-ap="update"]')).to_be_disabled()
            p.click('#apNote [data-ap="later"]')
            expect(p.locator("#apNote")).to_have_count(0)
            state.update(wait="", new=new, back={"id": 1, "name": "1.0", "fits": False, "why": "It could not read them."})
            settings()
            expect(p.locator('[data-ap="back"]')).to_be_disabled()
            for width in (390, 1300):
                p.set_viewport_size({"width": width, "height": 850})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            before = len(calls)
            p.check('[name="apRecords"][value="delete"]')
            p.check("#apKeys")
            p.click('[data-ap="uninstall"]')
            expect(p.locator("#apRemove")).to_contain_text("oracle.sqlite3")
            p.click('[data-ap="keep"]')
            expect(p.locator('[value="keep"]')).to_be_checked()
            assert len(calls) == before, calls
            p.click('[data-ap="uninstall"]')
            p.check('[name="apRecords"][value="delete"]')
            p.click('[data-ap="uninstall"]')
            p.click('[data-ap="delete"]')
            assert_calls = [("appUninstall", {"records": "keep", "keys": True, "confirm": ""}), ("appUninstall", {"records": "delete", "keys": True, "confirm": "delete"})]
            expect(p.locator("#apRemove")).to_contain_text("Yes, delete")
            assert calls[before:] == assert_calls, calls
            p.click('[data-ap="update"]')
            expect(p.locator("#apNew")).to_contain_text("would end the AI’s locked test")
            p.click('[data-ap="end"]')
            expect(p.locator("#apVersion")).to_contain_text("opens again in a new tab")
            assert calls[-2:] == [("appUpdate", {"version": 2, "endTest": False}), ("appUpdate", {"version": 2, "endTest": True})], calls
            assert not errors, errors
            print("PASS settings and updates, stand-in")
        finally:
            p.close()
            server.shutdown()


def check_connections(browser):
    # Substitute the helpers. No window, password store or operator file is opened.
    def reply(state="none", window=False, notice="", paper="none", **changes):
        service = dict(service="kalshi", name="Kalshi", state=state, message="", where=None, copies=[], movable=False)
        contact = dict(service="sec", name="SEC contact", state="none", message="", where=None, copies=[], movable=False)
        stocks = {**contact, "service": "alpaca", "name": "Alpaca paper account", "state": paper}
        return dict(window=window, notice=notice, services=[] if window else [
            {**service, **changes}, stocks, {**stocks, "service": "eodhd", "name": "EODHD, prices for the AI", "state": "none"}, contact])
    with tempfile.TemporaryDirectory() as tmp, patch("oracle.Connections") as fake, \
            patch("oracle.BalanceReader") as reader, OracleServer(Path(tmp), kalshi_balance=True) as server:
        server.balance_ready = False
        send = fake.return_value.dispatch
        send.return_value = reply()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        p = browser.new_page(viewport={"width": 1300, "height": 850})
        p.set_default_timeout(5000)
        accept = lambda d: d.accept()
        try:
            p.goto(server.launch_url)
            expect(p.locator('[data-step="alpaca"] button')).to_be_enabled()
            p.click('nav [data-action="go:connections"]')
            card = p.locator("#cn-kalshi")
            expect(card).to_contain_text("Not set up")
            expect(p.locator("#cn-sec")).to_contain_text("only to the SEC")
            expect(p.locator('#cn-sec [data-contact="remove"]')).to_have_count(0)
            expect(p.locator("#connections input")).to_have_count(0)
            p.click('nav [data-action="go:kalshi"]')
            expect(p.locator("#ksStatus")).to_contain_text("Private balance is off")
            expect(p.locator("#ksReadOnly")).to_be_disabled()
            p.click('#ksStatus [data-action="go:connections"]')
            expect(card).to_contain_text("Not set up")
            send.side_effect = [reply(window=True), reply("saved", notice="Key saved.", where="folder", movable=True)]
            p.click('[data-key="add"]')
            expect(p.locator("#cnNotice")).to_contain_text("window is open")
            expect(card).to_contain_text("Private folder")
            expect(p.locator("#cnNotice")).to_have_text("Key saved.")
            expect(p.locator('[data-key="check"]')).to_be_disabled()
            reader.return_value.read.assert_not_called()
            reader.return_value.read.return_value = {"verified": True}
            p.check(".cnReadOnly")
            p.click('[data-key="check"]')
            expect(p.locator(".cnResult")).to_have_text("Kalshi accepted the key.")
            reader.return_value.read.assert_called_once_with(
                {"optIn": True, "readOnlyConfirmed": True}, verify_only=True)
            calls = send.call_count
            p.once("dialog", lambda d: d.dismiss())
            p.click('[data-key="remove"]')
            assert send.call_count == calls
            send.side_effect = [reply("attention", copies=["store", "folder"]), reply("saved", where="store"), reply()]
            p.once("dialog", accept)
            p.click('[data-key="move"]')
            expect(card).to_contain_text("using neither")
            p.click('[data-use="store"]')
            expect(card).to_contain_text("Desktop password store")
            for width in (390, 1360):
                p.set_viewport_size({"width": width, "height": 850})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            p.once("dialog", accept)
            p.click('[data-key="remove"]')
            expect(p.locator("#cnNotice")).to_contain_text("did not cancel it at Kalshi")
            paper = p.locator("#cn-alpaca")
            expect(paper.locator('[data-stock="Check"]')).to_have_count(0)
            send.side_effect = [reply(window=True), reply(paper="saved", notice="Paper key saved."),
                                reply(paper="saved", notice="Alpaca accepted the key."), reply()]
            p.click('[data-stock="Add"]')
            expect(paper).to_contain_text("Desktop password store")
            p.click('[data-stock="Check"]')
            expect(p.locator("#cnNotice")).to_have_text("Alpaca accepted the key.")
            expect(p.locator("#cn-eodhd")).to_contain_text("The AI needs these prices")
            assert send.call_args.args == ("connectionCheck", {"service": "alpaca"})
            p.once("dialog", accept)
            p.click('[data-stock="Remove"]')
            expect(paper).to_contain_text("Not set up")
            assert send.call_args.args == ("connectionRemove", {"service": "alpaca", "confirm": "remove"})
            print("PASS connections, synthetic helpers")
        finally:
            p.close()
            server.shutdown()


def check_news(browser, screenshots=None):
    # Invented companies. Every provider reply is substituted, so nothing leaves this computer.
    import datetime as dt
    import expansion, filings, news, physical
    from test_expansion import facts, two
    sent = []
    folder = "https://www.sec.gov/Archives/edgar/data/"
    rows = [row("4", 1), row("8-K", 2, items="1.03,9.01", hour=14, document="e.htm"), row("10-Q", 3, document="q.htm", hour=10),
            row("S-3ASR", 4, document="s.htm", hour=9)]
    fund = [row("13F-HR", 5, "2030-02-10", "2029-12-31"), row("13F-HR", 6, "2029-11-10", "2029-09-30")]
    hostile = form4(trade("P", "A"), trade("S", "D"), trade("F", "D"), owners=("&lt;img src=x onerror=alert(1)&gt;",))
    replies = {
        expansion.FACTS.format("0000000101"): facts({
            "Revenues": two(500, 400, ("2025-01-01", "2025-12-31"), ("2024-01-01", "2024-12-31")),
            "PaymentsToAcquirePropertyPlantAndEquipment": two(150, 100, ("2025-01-01", "2025-12-31"), ("2024-01-01", "2024-12-31")),
            "Depreciation": two(100, 100, ("2025-01-01", "2025-12-31"), ("2024-01-01", "2024-12-31"))}).replace(b"2030-02-10", b"2026-02-10").replace(b"2029-02-10", b"2025-02-10"),
        news.TICKERS: json.dumps(TICKER_FILE).encode(),
        filings.endpoint("101"): submissions([[*r[:2], *(v.replace("2030", "2026") for v in r[2:5]), *r[5:]] for r in rows]),
        folder + "101/" + accession(1).replace("-", "") + "/form.xml": hostile,
        filings.endpoint("303"): submissions([[*r[:2], *(v.replace("2029", "2025").replace("2030", "2026") for v in r[2:5]), *r[5:]] for r in fund],
                                             cik="303", name="Demo <i>Fund</i>"),
        folder + f"303/{accession(5).replace('-', '')}/{accession(5)}.txt": report([("Demo Widgets", "000000001", "300000", "2000", "")], "12-31-2025"),
        folder + f"303/{accession(6).replace('-', '')}/{accession(6)}.txt": report([("Demo Widgets", "000000001", "100000", "1000", "")], "09-30-2025"),
    }
    def download(url, contact, **kwargs):
        sent.append(url)
        if url not in replies:
            raise OSError
        return replies[url]
    with tempfile.TemporaryDirectory() as tmp, patch("filings.download", side_effect=download), \
            patch("news.request.build_opener") as opener, \
            patch.dict(os.environ, {filings.AGENT: "Marker Project research@example.invalid"}), OracleServer(Path(tmp)) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        p = browser.new_page(viewport={"width": 1360, "height": 950})
        p.set_default_timeout(8000)
        errors, outside = [], []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on("request", lambda r: None if r.url.startswith((server.origin, "data:")) else outside.append(r.url))
        try:
            p.goto(server.launch_url)
            p.click('nav [data-action="go:news"]')
            expect(p.locator("#nwCompanies")).to_contain_text("Add a company")
            expect(p.locator('#top [data-action="export"]')).to_have_count(0)
            expect(p.locator("#nwRefresh")).to_be_disabled()
            opener.assert_not_called()
            assert not sent
            p.fill("#nwAdd input", "demo")
            p.click("#nwAdd button")
            expect(p.locator("#nwStatus")).to_contain_text("You now follow")  # Its filings load without another press.
            expect(p.locator("#nwFilings")).to_contain_text("1.03 Bankruptcy or receivership")
            p.fill("#nwAdd input", "OTH-B")
            p.click("#nwAdd button")
            expect(p.locator('[data-company="0000000202"]')).to_have_attribute("aria-pressed", "true")
            expect(p.locator("#nwFilings")).to_contain_text("Could not reach the SEC")
            p.click("#nwRefresh")
            expect(p.locator("#nwStatus")).to_contain_text("1 of 2 could not be refreshed")
            expect(p.locator("#nwFilings")).to_contain_text("Could not reach the SEC")
            p.click('[data-company="0000000101"]')
            expect(p.locator("#nwFilings")).to_contain_text("1.03 Bankruptcy or receivership")
            expect(p.locator("#nwFilings")).to_contain_text("Registration to sell securities")
            p.click(".nwInsider summary")
            box = p.locator(".nwInsider")
            expect(box).to_contain_text("<img src=x onerror=alert(1)>")
            for text in ("Purchases", "Sales", "Withheld for tax", "Not marked as a pre-arranged"):
                expect(box).to_contain_text(text)
            expect(p.locator("#nwLinks")).to_contain_text("DEMO")
            hrefs = p.eval_on_selector_all("#newsDesk a", "els => els.map(a => [a.href, a.rel, a.target])")
            assert len(hrefs) > 12 and all(h.startswith("https://") and rel == "noopener noreferrer" and t == "_blank" for h, rel, t in hrefs)
            expect(p.locator("#nwSignals")).to_contain_text("None found")
            count = len(sent)
            p.click("#nwNumbers")
            expect(p.locator("#nwSignals")).to_contain_text("1.50×")
            expect(p.locator("#nwSignals")).to_contain_text("Not reported")
            assert sent[count:] == [expansion.FACTS.format("0000000101")]
            # One failed source stays beside the ones that worked.
            with patch("fleet_watch.tick", side_effect=OSError("private path")):
                p.click("#nwTruckLoad")
                expect(p.locator("#nwStatus")).to_contain_text("truck journal is busy")
            with patch("fleet_watch.tick", return_value=dict(status="REVIEW", due="2026-01-06T00:00:00+00:00", skipped=False, reason="Release details: <b>test</b>")):
                p.click("#nwTruckLoad")
                expect(p.locator("#nwTrucks")).to_contain_text("Reason: Release details: <b>test</b>.")
            carriers = {k: dict(dot=c[2], form="2026-01-05", units=900, drivers=800) for k, c in physical.CARRIERS.items() if k != "KNX"}
            physical.save_fleet(Path(tmp), dt.date(2026, 1, 6), "0" * 64, carriers, {"KNX": "truck count is missing"})
            with patch("fleet_watch.tick", return_value=dict(status="OK", due="2026-01-07T00:00:00+00:00", skipped=False)):
                p.click("#nwTruckLoad")
                expect(p.locator("#nwTrucks")).to_contain_text("Held for review")
                expect(p.locator("#nwTrucks")).to_contain_text("truck count is missing")
            expect(p.locator("#nwTrucks")).to_contain_text("900")
            p.fill("#nwFollow input", "303")
            p.click("#nwFollow button")
            expect(p.locator(".nwManager h3")).to_have_text("Demo <i>Fund</i>")
            p.click("[data-load]")
            expect(p.locator(".nwManager")).to_contain_text("More")
            expect(p.locator(".nwManager")).to_contain_text("$300,000")
            count = len(sent)
            p.click('nav [data-action="go:overview"]')
            p.click('nav [data-action="go:news"]')
            expect(p.locator("#nwFilings")).to_contain_text("1.03")
            assert len(sent) == count
            assert "Marker" not in p.content()
            for light in (False, True):
                p.evaluate("on => document.documentElement.classList.toggle('light', on)", light)
                for width in (390, 820, 1360):
                    p.set_viewport_size({"width": width, "height": 950})
                    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), width
                    if screenshots:
                        p.screenshot(path=str(Path(screenshots) / f"news-{'light' if light else 'dark'}-{width}.png"), full_page=True)
            p.click("#nwDrop")
            expect(p.locator("#nwStatus")).to_contain_text("Removed")
            expect(p.locator('[data-company="0000000101"]')).to_have_count(0)
            p.click("#nwUndo")
            expect(p.locator("#nwStatus")).to_contain_text("It is back")
            expect(p.locator('[data-company="0000000101"]')).to_have_count(1)
            opener.assert_not_called()  # Articles and headlines moved to Reading. tests/ui_reading.py checks them.
            assert not errors and not outside, (errors, outside)
            print("PASS news, synthetic replies")
        finally:
            p.close()
            server.shutdown()


def check_kalshi(p, go, online, check_size):
    def markets():
        return listing(market(title="<b>Synthetic</b>", rules_primary="Example settlement only", close_time="2099-01-01T12:00:00Z"),
                       market("DEMO-A-T2", yes_sub_title="Second", close_time="2099-01-01T12:00:00Z"))

    with patch("kalshi._get") as get:
        go("kalshi")
        expect(p.locator("#ksReadBalance")).to_have_count(0)
        expect(p.locator('#top [data-action="export"]')).to_have_count(0)
        if not online:
            expect(p.locator("main")).to_contain_text("Offline preview")
            expect(p.locator("#ksForm")).to_have_count(0)
            return
        p.select_option("#ksForm select", "")
        p.fill("#ksForm input", "demo")
        get.assert_not_called()
        get.return_value = markets()
        p.click("#ksForm button")
        expect(p.locator("#ksDetail h2").first).to_have_text("<b>Synthetic</b>")
        expect(p.locator("#ksDetail h2 b")).to_have_count(0)
        expect(p.locator("#ksList")).to_contain_text("2.4¢")
        get.assert_called_once()
        get.return_value = book([["0.2110", "42.25"]])
        p.click("#ksBook")
        expect(p.locator("#ksDepth")).to_contain_text("42.25")
        expect(p.locator("#ksDepth")).to_contain_text("No bids returned")
        for width in (390, 820, 1360):
            p.set_viewport_size({"width": width, "height": 900})
            check_size()
        expect(p.locator("#ksEstimate")).to_contain_text("two-sided book")
        get.return_value = book([["0.2110", "42.25"]], [["0.7650", "4.50"]])
        p.click("#ksBook")
        p.fill('#ksLab input[name="yes"]', "60")
        p.fill('#ksLab input[name="multiplier"]', "1")
        expect(p.locator("#ksEstimate")).to_contain_text("Confirm")
        p.check('#ksLab input[name="fees"]')
        expect(p.locator("#ksEstimate")).to_contain_text("Break-even")
        expect(p.locator("#ksEstimate")).to_contain_text("$0.2476")
        p.locator("#ksLab details").first.locator("summary").click()
        expect(p.locator("#ksPair")).to_contain_text("Second")
        for width in (390, 820, 1360):
            p.set_viewport_size({"width": width, "height": 900})
            check_size()
        p.fill('#ksLab input[name="count"]', "5")
        expect(p.locator("#ksEstimate")).to_contain_text("Insufficient visible depth")
        p.select_option('#ksLab select[name="side"]', "no")
        expect(p.locator("#ksEstimate")).to_contain_text("Break-even")
        # Let an old contract's book arrive after the selection has changed.
        delayed = []
        p.route("**/api", lambda route: delayed.append(route), times=1)
        p.click("#ksBook")
        expect(p.locator("#ksBook")).to_be_disabled()
        p.locator("#ksList button").last.click()
        with p.expect_response("**/api"):
            delayed[0].fulfill(json=dict(ticker="DEMO-A-T1", yes=[[2110, "42.25"]],
                                         no=[], received="2030-01-01T00:00:00Z"))
        expect(p.locator("#ksDepth")).to_contain_text("separate snapshot")
        get.return_value = markets()
        p.click("#ksForm button")
        expect(p.locator('#ksList [aria-pressed="true"]')).to_have_text("Second")
        p.route("**/api", lambda route: route.abort(), times=1)
        p.click("#ksForm button")
        expect(p.locator("#ksResult [role=alert]")).to_be_visible()
        expect(p.locator("#ksDetail")).to_have_count(0)
        get.return_value = listing()
        p.click("#ksForm button")
        expect(p.locator("#ksResult")).to_contain_text("No open contracts")
        expect(p.locator("#ksDetail")).to_have_count(0)
        assert get.call_count == 5

def delayed_clicks(p, url):
    """Clicks made while the ledger is answering must not vanish."""
    p.set_default_timeout(4000)
    p.goto(url)
    expect(p.locator('#decisions')).to_be_visible()
    p.locator('nav [data-action="go:desk"]').click()
    expect(p.locator('#order')).to_be_visible()
    p.evaluate("""() => {
      const real = window.fetch;
      window.fetch = async (...args) => {
        await new Promise(done => setTimeout(done, 400));
        return real(...args);
      };
    }""")
    # A page change during a stop request opens once the stop has finished.
    p.locator('button[data-action="stop"]').click()
    p.locator('nav [data-action="go:data"]').click()
    expect(p.locator('main h1')).to_have_text('Data & integrity')
    assert p.evaluate("state.stopped") is True
    p.locator('nav [data-action="go:desk"]').click()
    expect(p.locator('button[data-action="stop"]')).to_have_text('Resume simulation')
    p.locator('button[data-action="stop"]').click()
    expect(p.locator('button[data-action="stop"]')).to_have_text('Emergency stop')
    # Emergency stop during an order preview still stops, and a double click cannot undo it.
    p.locator('[name=thesis]').fill('Check the stop')
    p.locator('[name=exit]').fill('None')
    p.evaluate("""() => {
      document.querySelector('#order').requestSubmit();
      const stop = document.querySelector('button[data-action="stop"]');
      stop.click();
      stop.click();
    }""")
    p.wait_for_timeout(3000)
    assert p.evaluate("state.stopped && !busy") is True
    p.locator('dialog [data-action="close"]').first.click()
    expect(p.locator('button[data-action="stop"]')).to_have_text('Resume simulation')
    print('PASS delayed clicks')
    p.close()

def check_center(p, go, online, check_size):
    """No requests to the outside world. The collection API uses disposable receipts."""
    import field55
    from test_forward55 import AT, fake
    with tempfile.TemporaryDirectory() as temp:
        home=Path(temp)
        empty=b'{"properties":{"stationId":"KNYC","timestamp":"2027-01-05T14:51:00+00:00",' \
            b'"temperature":{"unitCode":"wmoUnit:degC","value":null,"qualityControl":"Z"}}}'
        field55.collect(home,lambda url:empty if url==field55.sources.BULLETINS["hourly"] else fake(url),lambda:AT)
        sample=field55.report(home,AT)
    with patch("field55.report",return_value=sample), patch("field55.scheduler",return_value="off") as timer, \
            patch("field55.collect",return_value={"forecast":"unchanged"}) as collector:
        go("forward55")
        expect(p.locator("#fc55")).to_contain_text("ABSTAIN")
        expect(p.locator("#fc55 .fcBlock")).to_have_count(2)
        expect(p.locator("#fc55 .fcBlock").last).to_contain_text("Independent replication")
        expect(p.locator("#top [data-action=export]")).to_have_count(0)
        if online:
            expect(p.locator("#fc55")).to_contain_text("59°F")
            expect(p.locator("#fc55 .fcStation")).to_contain_text("The reading has no temperature.")
            p.click("#fcRun")
            expect(p.locator("#fcMessage")).to_contain_text("1 feeds checked")
            collector.assert_called_once()
            expect(p.locator('[data-window="morning"]')).to_contain_text("locked")
            expect(p.locator('[data-window="afternoon"]')).to_contain_text("upcoming")
            p.click("#fcWeather")
            expect(p.locator("#fcWeather")).to_be_enabled()
            assert collector.call_args.kwargs == {"weather_only":True}
        else:
            expect(p.locator("#fc55")).to_contain_text("Offline preview")
            expect(p.locator("#fcRun")).to_have_count(0)
            expect(p.locator("#fcWeather")).to_have_count(0)
        def tab(i):
            p.click('.fcNav [data-fc="'+str(i)+'"]')
        for width in (390,820,1360):
            p.set_viewport_size({"width":width,"height":900})
            for i in range(10):
                tab(i)
                if i==1:
                    p.click('#fcView [data-shift="1"]')
                    p.locator("#fcView [data-day]").first.click()
                if i==2 and online:
                    p.select_option("#fcCut","50")
                    expect(p.locator("#fcView")).to_contain_text("above 50°F")
                if i==3 and online:
                    p.select_option("#fcStatus","resolved")
                    expect(p.locator("#fcView")).to_contain_text("No matching")
                    p.select_option("#fcStatus","all")
                    p.click("#fcView [data-case-id]")
                    expect(p.locator("#fcView")).to_contain_text("Registration".lower())
                if i in (4,5):
                    p.select_option("#fcSource","0")
                    p.select_option("#fcMethod","core")
                    expect(p.locator("#fcView")).to_contain_text("0.25541")
                    if i==5:
                        expect(p.locator(".fcGap").first).to_contain_text("pp")
                    p.locator("#fcView details summary").first.click()
                    expect(p.locator("#fcView details tbody tr")).to_have_count(72)
                if i==6:
                    expect(p.locator("#fcView tbody tr")).to_have_count(17)
                if i==7:
                    p.locator("#fcView details summary").first.click()
                if i==8:
                    for k,v in dict(bid=48,ask=52,fee=1.75,slip=.25,size=1,depth=2,p=55,err=5,age=1).items():
                        p.fill("#fcInputs [name="+k+"]",str(v))
                    p.check("#fcMatch")
                    expect(p.locator("#fcNet")).to_contain_text("54.00%")
                    p.fill("#fcInputs [name=depth]","0")
                    expect(p.locator("#fcNet")).to_contain_text("ABSTAIN")
                if i in (0,9) and online:
                    expect(p.locator("#fc55 .fcSignal")).to_have_count(3)
                    expect(p.locator("#fc55 .fcLocal")).to_be_visible()
                    notice=p.locator("#fc55 .fcAdvice")
                    expect(notice).to_be_visible()
                    expect(notice).to_have_css("position","static")
                if i==9 and online:
                    p.once("dialog",lambda dialog:dialog.dismiss())
                    p.click("#fcEnable")
                    p.once("dialog",lambda dialog:dialog.dismiss())
                    p.click("#fcAlerts")
                    p.once("dialog",lambda dialog:dialog.dismiss())
                    p.click("#fcBackup")
                    assert all(len(call.args)==1 for call in timer.call_args_list)
                check_size()
            p.locator('button[data-action="theme"]').first.click()
        p.locator('button[data-action="theme"]').first.click()
        go("eventDesk")


def exercise(p, url, online, screenshots=None):
    errors=[]
    rejected=[]
    def inspect(response):
        if response.status==400 and response.url.endswith('/api'):
            rejected.append(json.loads(response.request.post_data)['action'])
        elif response.status>=400 and not response.url.endswith('/favicon.ico'):
            errors.append(response.status)
    p.on('response',inspect)
    p.set_default_timeout(4000)
    p.on('pageerror',lambda err:errors.append(str(err)))
    p.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' and 'Failed to load resource:' not in msg.text else None)
    def ready():
        # Oracle ignores clicks while an earlier action is still being saved.
        p.wait_for_function('() => !busy')
    def click(a):
        ready()
        p.locator('button[data-action="'+a+'"]').first.click()
    def go(a):
        ready()
        if p.viewport_size['width']<=990:
            click('menu')
        item=p.locator('nav [data-action="go:'+a+'"]')
        if not item.is_visible():
            p.locator('nav details:not([open]) > summary').click()
        item.click()
        p.locator('main h1').wait_for()
    def snap(name):
        if screenshots and online:
            p.screenshot(path=str(Path(screenshots)/(name+'.png')))
    def check_size():
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),p.locator('h1').inner_text()
    t=perf_counter()
    p.goto(url)
    if online:
        expect(p.locator('#decisions')).to_contain_text('No account yet')
        go('overview')
    expect(p.locator('#rates svg')).to_be_visible()
    strip = p.locator('.review-strip')
    expect(strip).to_contain_text('HOLD · ABSTAIN')
    expect(strip).to_contain_text('Local practice' if online else 'Offline preview')
    expect(strip.get_by_role('button', name='Paper desk' if online else 'Data sources')).to_be_visible()
    original_size = p.viewport_size
    p.set_viewport_size({'width': 390, 'height': 900})
    p.evaluate('document.documentElement.style.zoom = "2"')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
    p.evaluate('document.documentElement.style.zoom = ""')
    p.set_viewport_size(original_size)
    snap('launch')
    print('ready in ms', round((perf_counter()-t)*1000))
    click('day:-1')
    click('day:1')
    click('tenor:7')
    click('range:5')
    expect(p.locator('main')).to_contain_text('5 sessions')
    p.locator('#rates').focus()
    p.keyboard.press('ArrowLeft')
    expect(p.locator('#rates .tip')).to_be_visible()
    click('theme')
    click('theme')
    p.keyboard.press('Control+k')
    click('topic:0')
    expect(p.locator('#answer')).to_contain_text('ANSWER')
    p.locator('#question input').fill('Buy my stock')
    p.locator('#question input').press('Enter')
    expect(p.locator('#answer')).to_contain_text('DENY')
    click('close')
    check_kalshi(p, go, online, check_size)
    check_center(p, go, online, check_size)
    expect(p.locator("#evScores")).to_contain_text("0.2171")
    expect(p.locator("#eventPanel")).to_contain_text("64.29%")
    expect(p.locator("#top [data-action=export]")).to_have_count(0)
    expect(p.locator("#evReview")).to_have_count(int(online))
    for width, family in ((390,"nyc"), (820,"fed"), (1360,"cpi")):
        p.set_viewport_size({"width":width,"height":900})
        p.click("#eventFamilies [value="+family+"]")
        expect(p.locator("#eventPanel")).to_contain_text("ABSTAIN")
        check_size()
        if family == "fed":
            expect(p.locator("#evStudy")).to_contain_text("Insufficient")
            continue
        p.click("#evStudy summary")
        expect(p.locator("#evAudit tbody tr")).to_have_count(361 if family=="nyc" else 95)
        p.select_option("#evMeasure","log")
        p.select_option("#evModel","blend")
        p.select_option("#evPeriod", index=1)
        p.check("#evMiss")
        check_size()
    for key,value in dict(bid="48",ask="52",slip=".25",fee="1.75").items():
        p.fill("#evCosts input[name="+key+"]",value)
    expect(p.locator("#evCostResult")).to_contain_text("54.00%")
    p.fill("#evCosts input[name=bid]","52")
    expect(p.locator("#evCostResult")).to_contain_text("valid two-sided")
    if online:
        p.click("#eventFamilies [value=fed]")
        calls = []
        def observed(request):
            if request.url.endswith("/api"):
                calls.append(True)
        p.on("request", observed)
        p.click("#evMarkets")
        expect(p.locator("#ksForm select")).to_have_value("KXFED")
        expect(p.locator("#ksResult")).to_contain_text("Choose a series")
        p.remove_listener("request", observed)
        assert not calls, "Series selection contacted a provider"
    go("cpi")
    expect(p.locator("#cpiLab")).to_contain_text("64.29%")
    expect(p.locator("#cpiScore")).to_contain_text("0.2465")
    expect(p.locator("#top [data-action=export]")).to_have_count(0)
    if not online:
        expect(p.locator("#cpiLock")).to_contain_text("Offline preview")
    p.click("#cpiAudit summary")
    p.select_option("#cpiFilter", "miss")
    expect(p.locator("#cpiRows tbody tr")).to_have_count(39)
    p.select_option("#cpiPeriod", "2")
    p.select_option("#cpiLoss", "log")
    expect(p.locator("#cpiScore")).to_contain_text("0.5977")
    for key,value in dict(bid="48",ask="52",slip=".25",fee="1.75").items():
        p.fill("#cpiCosts input[name="+key+"]",value)
    expect(p.locator("#cpiNet")).to_contain_text("54.00%")
    p.fill("#cpiCosts input[name=bid]","52")
    expect(p.locator("#cpiNet")).to_contain_text("bid below")
    for key,content in (("fed","4.25%"),("nyc","CLINYC"),("cpi","first-print")):
        p.select_option("#cpiSource",key)
        expect(p.locator("#cpiExample")).to_contain_text(content)
    check_size()
    go("news")
    expect(p.locator("#newsDesk")).to_contain_text("Add a company" if online else "Invented sample")
    if not online:
        expect(p.locator("#nwFilings")).to_contain_text("5.02 Leadership change")
        expect(p.locator("#newsDesk form")).to_have_count(0)
    check_size()
    go("connections")
    expect(p.locator("main")).to_contain_text("only in the Linux desktop app")
    expect(p.locator("main button")).to_have_count(0)
    go("health")
    expect(p.locator("#localHealth")).to_contain_text("Verified" if online else "Offline preview")
    go("forward")
    expect(p.locator("#forwardLab")).to_contain_text("Forecast performance" if online else "Offline preview")
    if online:
        from datetime import datetime, timezone
        from time import time
        mark = int(time()) + 3600
        p.fill('#forecastLock input[name="case"]', 'PRACTICE-02')
        p.fill('#forecastLock input[name="prob"]', '45')
        p.fill('#forecastLock input[name="rule"]', 'Synthetic study')
        p.fill('#forecastLock input[name="cutoff"]', datetime.fromtimestamp(mark,timezone.utc).strftime("%Y-%m-%dT%H:%M"))
        p.click('#forecastLock button')
        expect(p.locator("#forwardStatus")).to_contain_text("Saved PRACTICE-02")
        p.click('.forwardCase > summary')
        p.click('.forwardCase details summary')
        p.select_option('[data-step=reject] select','bad-input')
        p.click('[data-step=reject] button')
        expect(p.locator(".forwardCase")).to_contain_text("REJECTED")
        expect(p.locator(".forwardCase form")).to_have_count(0)
        p.fill('#forecastLock input[name="case"]', 'STUDY-01')
        p.fill('#forecastLock input[name="prob"]', '70')
        p.select_option('#forecastLock select[name="cohort"]', 'holdout')
        p.fill('#forecastLock input[name="rule"]', 'Synthetic threshold <b>test</b>')
        p.fill('#forecastLock input[name="cutoff"]', datetime.fromtimestamp(mark,timezone.utc).strftime("%Y-%m-%dT%H:%M"))
        p.click('#forecastLock button')
        expect(p.locator("#forwardStatus")).to_contain_text("Saved STUDY-01")
        p.click('.forwardCase summary')
        expect(p.locator(".forwardCase strong")).to_have_text("Synthetic threshold <b>test</b>")
        for field,value in dict(ask="52", bid="48", fee="1.75", slip="0.25").items():
            p.fill('.forwardCase input[name="'+field+'"]',value)
        p.click('.forwardCase [data-step=benchmark] button')
        expect(p.locator('.forwardCase')).to_contain_text("Yes cost")
        with patch("core.time") as clock:
            clock.time.return_value = mark + 60
            p.click('#forwardRefresh')
            expect(p.locator('.forwardCase')).to_contain_text("Awaiting evidence")
            p.click('.forwardCase summary')
            p.select_option('.forwardCase select', 'yes')
            p.fill('.forwardCase input', 'Synthetic release')
            p.click('.forwardCase [data-step=resolve] button')
            expect(p.locator('#forwardResult')).to_contain_text("0.0900")
            expect(p.locator("#forwardResult")).to_contain_text("Cumulative results")
            expect(p.locator("#forwardResult")).to_contain_text("manual-v1")
            expect(p.locator('#forwardResult')).to_contain_text("$0.4600")
        for width in (390,820,1360):
            p.set_viewport_size({"width":width,"height":900})
            check_size()
        p.click('#forwardCohorts [value=practice]')
        expect(p.locator('#forwardResult')).to_contain_text("No resolved cases")
    go('stocks')
    expect(p.locator('main')).to_contain_text('$516.98')
    p.locator('#stockForm select').select_option('2')
    p.locator('#stockForm button').click()
    expect(p.locator('main')).to_contain_text('$516.16')
    click('nvda')
    expect(p.locator('main')).to_contain_text('$1,235.50')
    click('resetStock')
    with p.expect_download() as sample:
        click('exampleStock')
    p.locator('#stockLoad input').set_input_files({'name':'example.json','mimeType':'application/json','buffer':sample.value.path().read_bytes()})
    p.locator('#stockLoad button').click()
    expect(p.locator('main')).to_contain_text('Operator import')
    go('lab')
    p.locator('#test button').click()
    expect(p.locator('#equity')).to_be_visible()
    expect(p.locator('main')).to_contain_text('$54.81')
    snap('lab')
    click('stress')
    expect(p.locator('main')).to_contain_text('0.070')
    click('reveal')
    expect(p.locator('main')).to_contain_text('-2.12 pp')
    expect(p.locator('main')).to_contain_text('Final window already viewed')
    click('export')
    with p.expect_download() as item:
        click('json')
    assert json.loads(item.value.path().read_text())['tests']['holdout']['excess']<0
    go('replay')
    p.locator('#predict button').click()
    expect(p.locator('main')).to_contain_text('Recorded 50%')
    click('step:1')
    expect(p.locator('main')).to_contain_text('Brier score 0.2500')
    p.locator('#lag [name=delay]').fill('40')
    p.locator('#lag button').click()
    go('wealth')
    p.locator('#plan [name=years]').fill('7')
    p.locator('#plan .primary').click()
    expect(p.locator('main')).to_contain_text('At year 7')
    snap('wealth')
    click('extra')
    expect(p.locator('dialog')).to_contain_text('after 7 years')
    click('close')
    click('savePlan')
    go('forecast')
    expect(p.locator('#forecast')).to_be_visible()
    click('auditRange:58')
    expect(p.locator('main')).to_contain_text('0.2594')
    click('auditRange:0')
    click('recordAudit')
    go('graph')
    click('edge:2')
    click('hypothesis')
    go('council')
    click('recordDecision')
    if online:
        click('qwen')
        expect(p.locator('#dialogtitle')).to_contain_text('unavailable')
        click('close')
        go('desk')
        p.locator('[name=qty]').fill('20')
        p.locator('[name=thesis]').fill('Check bounds')
        p.locator('[name=exit]').fill('End of exercise')
        p.locator('#order button').click()
        expect(p.locator('#notice')).to_contain_text('20%')
        p.locator('[name=qty]').fill('1')
        p.locator('#order button').click()
        expect(p.locator('dialog')).to_contain_text('$0.14')
        click('confirm')
        expect(p.locator('main')).to_contain_text('$9,999.86')
        click('stop')
        expect(p.locator('#order button')).to_be_disabled()
        p.reload()
        go('desk')
        expect(p.locator('#order button')).to_be_disabled()
        click('stop')
        go('lab')
        p.locator('#ownPrices > summary').click()
        with p.expect_download() as example:
            click('sample')
        p.locator('[type=file]').set_input_files({'name':'LAB.csv','mimeType':'text/csv','buffer':example.value.path().read_bytes()})
        for name,value in {'name':'Fixture <b>v1</b>','source':'QA fixture','license':'Synthetic','asOf':'2025-06-13'}.items():
            p.locator('#upload [name='+name+']').fill(value)
        p.locator('#upload button').click()
        expect(p.locator('table')).to_contain_text('Fixture <b>v1</b>')
        click('verify')
        expect(p.locator('dialog')).to_contain_text('Verification passed')
        click('close')
        p.route('**/api',lambda r:r.fulfill(status=200, json={"verified":False}))
        click('verify')
        expect(p.locator('dialog')).to_contain_text('Verification failed')
        click('close')
        p.unroute('**/api')
        click('backup')
        expect(p.locator('dialog')).to_contain_text('sha256')
        click('close')
        p.locator('table tr:last-child button').click()
        expect(p.locator('#test')).to_be_visible()
        p.locator('#test button').click()
        expect(p.locator('#equity')).to_be_visible()
    go('journal')
    p.locator('#note textarea').fill('Preserve rejected hypothesis')
    p.locator('#note select').select_option(label='Reject')
    p.locator('#note button').click()
    expect(p.locator('main')).to_contain_text('Reject ·')
    with p.expect_download() as item:
        click('saveEvents')
    recorded=json.loads(item.value.path().read_text())['events']
    assert any(r['data'].get('type')=='outcome' for r in recorded)
    if online:
        assert len([r for r in recorded if r['kind']=='fill'])==1
        assert any(r['kind']=='deny' for r in recorded)
    go('stocks')
    tape=dict(symbol='TEST',source='Synthetic sample',basis='raw USD cents',bars=[],rows=[])
    for i,v in enumerate([100,100,50,49,49,49,49,49,49,49]):
        day=f'2020-01-{i+1:02}'
        tape['bars'].append(dict(date=day,open=v,high=v,low=v,close=v,volume=1000000))
        tape['rows'].append([day,v*100]+{2:[0,None,2,1],3:[100,'2020-01-06']}.get(i,[]))
    p.locator('#stockLoad input').set_input_files({'name':'test.json','mimeType':'application/json','buffer':json.dumps(tape).encode()})
    p.locator('#stockLoad button').click()
    click('sendLab')
    p.locator('#test select').select_option('hold')
    p.locator('#test button').click()
    expect(p.locator('main')).to_contain_text('Corporate actions · strategy')
    go('regimes')
    expect(p.locator('#fxPath')).to_be_visible()
    p.locator('#regimeForm select[name=code]').select_option('JPY')
    p.locator('#regimeForm select[name=period]').select_option('Recent')
    p.locator('#regimeForm select[name=bps]').select_option('20')
    p.locator('#regimeForm button').click()
    expect(p.locator('main')).to_contain_text('Growth of 100 JPY')
    p.locator('#fxPath').focus()
    p.keyboard.press('ArrowLeft')
    expect(p.locator('#fxPath .tip')).to_be_visible()
    go('stocks')
    p.locator('#terminal input[name=qty]').fill('2')
    p.locator('#terminal button').click()
    expect(p.locator('main')).to_contain_text('$108.40')
    if os.getenv('ORACLE_TEST_ARCHIVE'):
        p.locator('#stockLoad input').set_input_files(os.environ['ORACLE_TEST_ARCHIVE'])
        p.locator('#stockLoad button').click()
        expect(p.locator('main')).to_contain_text('428 stocks')
        p.locator('#auditDate input').fill('2014-07-10')
        p.locator('#auditDate button').click()
        expect(p.locator('main')).to_contain_text('428 had already exited')
        click('issue:3')
        expect(p.locator('main')).to_contain_text('TSLA · USD')
        click('sendLab')
        p.locator('#test select').select_option('hold')
        p.locator('#test button').click()
        expect(p.locator('main')).to_contain_text('survivor sample')
        expect(p.locator('#equity')).to_be_visible()
    go('statement16')
    expect(p.locator('#stLab')).to_contain_text('405')
    p.select_option('#stMode','study')
    expect(p.locator('#stLab')).to_contain_text('Brier')
    go('ghost')
    expect(p.locator('#ghostLab')).to_contain_text('433')
    p.select_option('#ghMode','bankruptcy')
    expect(p.locator('#ghostLab')).to_contain_text('20 of the 405')
    expect(p.locator('#ghostLab')).to_contain_text('hindsight, not an outcome')
    expect(p.locator('#ghostLab')).to_contain_text('TENGION')
    expect(p.locator('#ghostLab')).to_contain_text('from 2012-08-06 to 2012-08-04')
    p.select_option('#ghMode','terms')
    expect(p.locator('#ghCount')).to_be_visible()
    p.locator('#ghCount').fill('0')
    expect(p.locator('#ghValue')).to_contain_text('0.00')
    go('chronology')
    expect(p.locator('#crLab')).to_contain_text('1,574')
    p.select_option('#crMode','issuer')
    p.select_option('#crCompany',index=2)
    expect(p.locator('#crLab')).to_contain_text('Outcome hidden')
    p.select_option('#crMode','unknown')
    expect(p.locator('#crLab')).to_contain_text('94 original')
    go('population')
    expect(p.locator('#poLab')).to_contain_text('43 recoveries')
    p.select_option('#poMode','issuer')
    p.select_option('#poGroup','earlier')
    expect(p.locator('#poCompany option')).to_have_count(54)
    go('trajectory')
    expect(p.locator('#trLab')).to_contain_text('1,408')
    p.select_option('#trMode','issuer')
    p.select_option('#trWhen','later')
    p.select_option('#trMode','controls')
    expect(p.locator('#trLab')).to_contain_text('250 candidate pairs')
    go('proof')
    expect(p.locator('#pfLab')).to_contain_text('101')
    p.select_option('#pfMode','review')
    expect(p.locator('#pfLab')).to_contain_text('U.S. Pipe')
    go('reconstruction')
    p.select_option('#rcStep','2')
    expect(p.locator('#rcLab')).to_contain_text('Q2 estimate')
    p.select_option('#rcMode','study')
    expect(p.locator('#rcLab')).to_contain_text('Brier')
    go('xray')
    expect(p.locator('#xrLab')).to_contain_text('50,889')
    p.select_option('#xrField','cfo')
    p.select_option('#xrMode','study')
    expect(p.locator('#xrLab')).to_contain_text('6 / 8')
    p.select_option('#xrMode','debt')
    expect(p.locator('#xrLab')).to_contain_text('2,533,908')
    p.select_option('#xrMode','audit')
    go('coverageLab')
    expect(p.locator('#coverageLab')).to_contain_text('15,298')
    p.select_option('#cvStudy','A')
    expect(p.locator('#coverageLab')).to_contain_text('9,062')
    p.select_option('#cvMode','compare')
    expect(p.locator('#coverageLab')).to_contain_text('8 / 21')
    p.select_option('#cvMode','identity')
    expect(p.locator('#coverageLab')).to_contain_text('744.1000')
    check_size()
    go('recovery')
    expect(p.locator('#recoveryLab')).to_contain_text('8 / 21')
    p.select_option('#rcPeriod','Replication')
    expect(p.locator('#recoveryLab')).to_contain_text('0 / 1')
    p.select_option('#rcMode','replay')
    expect(p.locator('#recoveryLab')).not_to_contain_text('single draw')
    p.click('#rcNext')
    expect(p.locator('#recoveryLab')).to_contain_text('single draw')
    p.click('#rcNext')
    expect(p.locator('#recoveryLab')).to_contain_text('725 bp')
    check_size()
    go('capitalAudit')
    expect(p.locator('#capitalLab')).to_contain_text('3 missed gains')
    p.select_option('#raYear','2013')
    expect(p.locator('#capitalLab')).to_contain_text('No eligible warnings')
    p.select_option('#raMode','audit')
    expect(p.locator('#capitalLab')).to_contain_text('930,000')
    check_size()
    go('policy')
    expect(p.locator('#policyLab')).to_contain_text('December 17')
    p.select_option('#pfMode','debt')
    expect(p.locator('#policyLab')).to_contain_text('Old Dominion')
    p.select_option('#pfFraction','0')
    expect(p.locator('#policyLab')).to_contain_text('Other funding needed')
    check_size()
    go('macro')
    expect(p.locator('#macroLab')).to_contain_text('2015-11')
    p.click('#mcEarlier')
    expect(p.locator('#macroLab .metrics')).to_contain_text('2015-10')
    p.select_option('#mcMode','original')
    p.select_option('#mcMode','rates')
    expect(p.locator('#macroLab')).to_contain_text('121 bp')
    p.select_option('#mcMode','power')
    expect(p.locator('#macroLab')).to_contain_text('Equivalent cost')
    go('economic')
    expect(p.locator('#ecoLab')).to_contain_text('-53k')
    p.select_option('#ecMode','original')
    expect(p.locator('#ecoLab .metrics')).not_to_contain_text('-53k')
    p.select_option('#ecMode','audit')
    expect(p.locator('#ecoLab')).to_contain_text('774')
    p.select_option('#ecMode','known')
    p.click('#ecNext')
    p.click('#ecPrev')
    expect(p.locator('#ecoLab')).to_contain_text('Changed')
    go('payroll')
    expect(p.locator('#payLab')).to_contain_text('-524k')
    expect(p.locator('#payLab')).not_to_contain_text('27 / 439')
    p.click('#payAudit')
    expect(p.locator('#payLab')).to_contain_text('27 / 439')
    p.click('#payPrev')
    expect(p.locator('#payLab')).not_to_contain_text('27 / 439')
    p.click('#payNext')
    expect(p.locator('#payLab')).to_contain_text('2009-01-09')
    go('allocation')
    expect(p.locator('#alLab')).to_contain_text('8.85%')
    p.select_option('#alEra','1970-1999')
    expect(p.locator('#alLab')).to_contain_text('-0.44 pp')
    p.select_option('#alCost','50')
    p.select_option('#alRule','Blend')
    expect(p.locator('#alLab')).to_contain_text('Average the trend')
    go('timing')
    expect(p.locator('#timing29')).to_contain_text('Going concern')
    p.select_option('#tmEvent','Case-NKLA')
    p.click('#tmReveal')
    expect(p.locator('#timing29')).to_contain_text('No verified exit')
    p.select_option('#tmDays','1')
    p.click('#tmReveal')
    expect(p.locator('#timing29')).to_contain_text('Net if invested')
    p.select_option('#tmEvent','Original-YELL')
    expect(p.locator('#timing29')).to_contain_text('No licensed 2023 bars')
    go('surveillance')
    expect(p.locator('#watch27')).to_contain_text('-5.30 pp')
    p.select_option('#svCapital','dual')
    expect(p.locator('#watch27')).to_contain_text('-6.55 pp')
    p.select_option('#svCost','0')
    p.select_option('#svCategory','Cancellation')
    expect(p.locator('#svRows details')).to_have_count(1)
    p.select_option('#svCategory','')
    expect(p.locator('#svRows details')).to_have_count(148)
    p.select_option('#svIssuer','PTRA')
    expect(p.locator('#svRows details')).to_have_count(30)
    p.select_option('#svDays','30')
    expect(p.locator('#watch27')).to_contain_text('No events')
    go('quarterly')
    expect(p.locator('#qw')).to_contain_text('$125.4m')
    expect(p.locator('#qw')).not_to_contain_text('Waiver changes')
    p.select_option('#qwDay','2023-07-10')
    expect(p.locator('#qw')).to_contain_text('Waiver changes')
    p.select_option('#qwDay','2023-08-14')
    expect(p.locator('#qw')).to_contain_text('No prepetition countdown')
    p.select_option('#qwName','SAVE')
    expect(p.locator('#qw')).to_contain_text('2024-12-23')
    p.select_option('#qwDay','2024-08-01')
    expect(p.locator('#qw')).not_to_contain_text('2024-12-23')
    p.select_option('#qwName','JBHT')
    expect(p.locator('#qw')).to_contain_text('$918.1m')
    go('radar')
    expect(p.locator('#radarLab')).to_contain_text('$6.7m')
    p.locator("#radarLab summary").filter(has_text="Reveal subsequent").click()
    expect(p.locator("#radarLab")).to_contain_text("Emergency finance")
    p.click('#radarShock')
    expect(p.locator('#radarResult')).to_contain_text('INVESTIGATE')
    p.click('#radarReset')
    expect(p.locator('#radarResult')).to_contain_text('ANSWER')
    p.select_option('#radarName','PTRA')
    expect(p.locator('#radarResult')).to_contain_text('Principal unavailable')
    p.select_option('#radarName','DAL')
    p.select_option('#radarDate','DAL2020')
    expect(p.locator('#radarLab')).to_contain_text('payroll support')
    p.select_option('#radarHorizon','90')
    expect(p.locator('#radarScores')).to_contain_text('HTZ2019 · 87 days')
    go('physical')
    expect(p.locator('#physical')).to_contain_text('10,184')
    expect(p.locator('#freightStudy')).to_contain_text('6 retrospective')
    expect(p.locator('#fleetMonitor')).to_contain_text('Contraction')
    expect(p.locator('#equipmentFinance')).to_contain_text('1,218')
    if online:
        expect(p.locator('#fleetMonitor')).to_contain_text('Awaiting baseline')
        from fleet_watch import inbox
        from physical import COMPANIES
        for i in (1,2):
            text = "DOT_NUMBER,LEGAL_NAME,POWER_UNITS,TOTAL_DRIVERS,MCS150_DATE,STATUS_CODE\n"
            for c in COMPANIES.values():
                text += f"{c[2]},{c[3]},{i},2,2025010{i} 0000,A\n"
            (Path(tmp)/f"2025-01-0{i}.csv").write_text(text)
        inbox(Path(tmp),Path(tmp))
        p.locator('#fleetMonitor button').click()
        expect(p.locator('#fleetMonitor')).to_contain_text('Stale snapshot')
        expect(p.locator('#fleetMonitor table').first).to_contain_text('Expansion')
    expect(p.locator('#stateCredit')).to_contain_text('Connecticut')
    expect(p.locator('#stateCredit')).to_contain_text('Deere Credit, Inc.')
    p.locator('#creditTest summary').first.click()
    expect(p.locator('#creditTest details').first).to_contain_text('2019')
    expect(p.locator('#creditTest')).to_contain_text('17.26')
    expect(p.locator('#assetQuality')).to_contain_text('18 / 35')
    p.locator('#assetQuality summary').click()
    expect(p.locator('#assetQuality details')).to_contain_text('John Deere Capital')
    p.locator('#assetQuality summary').click()
    expect(p.locator('#distressStudy')).to_contain_text('ABSTAIN')
    p.locator('#distressStudy summary').click()
    expect(p.locator('#distressStudy details')).to_contain_text('PACCAR Financial')
    p.locator('#distressStudy summary').click()
    expect(p.locator('#returnStudy')).to_contain_text('REJECT')
    p.locator('#returnStudy summary').click()
    expect(p.locator('#returnStudy details')).to_contain_text('2014')
    p.locator('#historicalUcc summary').click()
    expect(p.locator('#historicalUcc details')).to_contain_text('20135162830')
    expect(p.locator('#failedCases')).to_contain_text('Hertz')
    snap('physical')
    click('economy:JBHT')
    click('economy:2019')
    click('economy:Canada')
    expect(p.locator('#freightStudy')).to_contain_text('0 retrospective')
    expect(p.locator('#physical')).to_contain_text('intermodal only')
    click('economy:2025')
    p.click('#main [data-action="export"]')
    with p.expect_download() as study:
        click('json')
    output=json.loads(study.value.path().read_text())
    if online:
        assert len(output['fleet']['events']) == 2
    else:
        assert output['fleet'] is None
    assert output['assetQuality']['tradeEligible'] is False
    assert len(output['assetQuality']['rows'])==49
    assert output['distressStudy']['tradeEligible'] is False
    assert output['distressStudy']['scores'][0]['fn']==3
    assert output['returnStudy']['verdict']=='REJECT'
    assert output['returnStudy']['failed']['yrc']['recovery'] is None
    assert output['creditStudy']['verdict']=='ABSTAIN'
    assert len(output['creditStudy']['issuers']['CAT']['earnings']['tests'])==7
    assert output['financing']['colorado']['mentioned']==98
    assert output['country']=='Canada' and output['ticker']=='JBHT'
    assert not output['tradeEligible'] and len(output['lab']['periods'])==6
    go('discovery')
    expect(p.locator('#terminalPanel')).to_contain_text('527 observations')
    expect(p.locator('#settlementPanel')).to_contain_text('IRBTQ · 19 prices')
    p.click('#sevenChecks summary')
    expect(p.locator('#sevenChecks tbody tr')).to_have_count(7)
    expect(p.locator('#sevenChecks tbody')).to_contain_text('$0.50')
    expect(p.locator('#sevenChecks tbody tr').filter(has_text='Open')).to_have_count(6)
    expect(p.locator('#sevenChecks tbody tr').filter(has_text='no ticker or identifier match')).to_have_count(5)
    p.click('#gapPanel summary')
    expect(p.locator('#gapCounts')).to_contain_text('6 covered · 16 interrupted · 0 too short')
    p.select_option('#gapForm select','60')
    p.click('#gapForm button[type=submit], #gapForm button:not([type])')
    expect(p.locator('#gapCounts')).to_contain_text('2 covered · 17 interrupted · 3 too short')
    with p.expect_download() as gaps:
        click('gapExport')
    report=json.loads(gaps.value.path().read_text())
    assert report['horizon']==60 and len(report['issues'])==22
    assert len(report['settlementSha256'])==64 and all('rows' not in x for x in report['issues'])
    assert sum(i['priced'] for i in report['issues'])==1961
    assert len(report['originalSeven']['cases'])==7
    assert report['originalSeven']['rawReplay'] is False
    assert sum(x['dateRows']==0 for x in report['originalSeven']['cases'])==1
    click('gapIssue:JOANQ')
    expect(p.locator('#settleForm select')).to_have_value('JOANQ')
    expect(p.locator('#planOutcome')).to_contain_text('cancelled without recovery')
    p.select_option('#settleForm select','EXPRQ')
    p.click('#settleForm button')
    expect(p.locator('#planOutcome')).to_contain_text('2024-12-31 · Notice 2025-01-02')
    p.select_option('#settleForm select','ENDPQ')
    p.click('#settleForm button')
    expect(p.locator('#planOutcome a')).to_have_count(3)
    p.select_option('#settleForm select','AUDAQ')
    p.click('#settleForm button')
    expect(p.locator('#planOutcome')).to_contain_text('cancelled without distribution')
    expect(p.locator('#otcChart svg')).to_be_visible()
    p.select_option('#settleForm select','SICPQ')
    p.click('#settleForm button')
    expect(p.locator('#planOutcome')).to_contain_text('reinstated')
    p.select_option('#settleForm select','CORZQ')
    p.click('#settleForm button')
    expect(p.locator('#planOutcome')).to_contain_text('0.253244')
    expect(p.locator('#otcChart svg')).to_be_visible()
    p.select_option('#settleForm select','FRCB')
    p.click('#settleForm button')
    expect(p.locator('#settlementPanel')).to_contain_text('FRCB · 232 prices')
    expect(p.locator('#otcChart svg')).to_be_visible()
    expect(p.locator('#runForm option').first).to_contain_text('67 sessions')
    p.select_option('#runForm select','1')
    p.click('#runForm button')
    expect(p.locator('#runForm select')).to_have_value('1')
    p.locator('#auditCloses summary').click()
    expect(p.locator('#auditCloses table').last.locator('tbody tr')).to_have_count(76)
    expect(p.locator('#auditCloses').locator('a').filter(has_text='cent-rounded')).to_have_count(4)
    expect(p.locator('#auditCloses').locator('a').filter(has_text='exact')).to_have_count(72)
    p.locator('#settlementRows summary').click()
    expect(p.locator('#settlementRows tbody tr')).to_have_count(450)
    expect(p.locator('#settlementRows tbody tr').filter(has_text='2025-01-09')).to_contain_text('Withheld')
    if os.getenv('ORACLE_TERMINAL'):
        p.locator('#tapeForm input').set_input_files(os.environ['ORACLE_TERMINAL'])
        p.click('#tapeForm button')
        expect(p.locator('#tapeChart svg')).to_be_visible()
        p.click('#forgetTape button')
        expect(p.locator('#tapeChart')).to_have_count(0)
    expect(p.locator('#scorePath svg')).to_be_visible()
    expect(p.locator('#dailyChart svg')).to_be_visible()
    expect(p.locator('#dailyPanel')).to_contain_text('62 sessions')
    p.select_option('#windowForm select','0001279363-WCG')
    p.click('#windowForm button')
    expect(p.locator('#dailyPanel')).to_contain_text('10 sessions')
    p.locator('#dailyPanel summary').first.click()
    expect(p.locator('#dailyPanel details').first.locator('tbody tr')).to_have_count(10)
    expect(p.locator('#attrition')).to_contain_text('Ranking denied')
    p.select_option('#evidenceForm [name=issue]', '0000719739-common')
    p.fill('#evidenceForm [name=day]', '2023-03-12')
    p.click('#evidenceForm button')
    expect(p.locator('#issueEvidence')).not_to_contain_text('$106.04')
    p.fill('#evidenceForm [name=day]', '2024-11-07')
    p.click('#evidenceForm button')
    expect(p.locator('#issueEvidence')).to_contain_text('$106.04')
    expect(p.locator('#issueEvidence')).to_contain_text('Terminal proceeds unknown')
    p.fill('#evidenceForm [name=day]', '2024-11-08')
    p.click('#evidenceForm button')
    expect(p.locator('#issueEvidence')).to_contain_text('Common equity cancelled')
    p.click('#reportedPrices summary')
    expect(p.locator('#reportedPrices tbody tr')).to_have_count(12)
    p.select_option('#evidenceForm [name=issue]', '0001166126-common-legacy')
    p.fill('#evidenceForm [name=day]', '2021-01-30')
    p.click('#evidenceForm button')
    expect(p.locator('#issueEvidence')).to_contain_text('Terminal proceeds unknown')
    p.fill('#evidenceForm [name=day]', '2021-02-01')
    p.click('#evidenceForm button')
    expect(p.locator('#issueEvidence')).to_contain_text('without distribution')
    p.select_option('#evidenceForm [name=issue]', '0000886158-common')
    p.fill('#evidenceForm [name=day]', '2023-09-29')
    p.click('#evidenceForm button')
    evidence=p.locator('#issueEvidence')
    expect(evidence).to_contain_text('cancelled without payment')
    p.fill('#evidenceForm [name=day]', '2023-09-28')
    p.click('#evidenceForm button')
    expect(evidence).to_contain_text('Terminal proceeds unknown')
    p.select_option('#evidenceForm [name=issue]', '0000320193-common')
    p.fill('#evidenceForm [name=day]', '2023-11-02')
    p.click('#evidenceForm button')
    expect(evidence).to_contain_text('No reviewed filing')
    p.fill('#evidenceForm [name=day]', '2023-11-03')
    p.click('#evidenceForm button')
    expect(evidence).to_contain_text('352,583,000,000')
    if os.getenv('ORACLE_TEST_ARCHIVE'):
        expect(evidence).to_contain_text('Private daily close')
    expect(p.locator('main')).to_contain_text('Review overlap')
    p.select_option('#scoreForm [name=symbol]','TWTR')
    p.click('#scoreForm button')
    expect(p.locator('main')).to_contain_text('No observation')
    p.select_option('#scoreForm [name=symbol]','AAPL')
    p.select_option('#scoreForm [name=day]','2023-11-01')
    p.click('#scoreForm button')
    expect(p.locator('tr').filter(has_text='AAPL').filter(has_text='0000320193-23-000106')).to_contain_text('Filed later')
    receipt=dict(schema='oracle-discovery-1',report=dict(kind='search',query='<b>probe</b>',results=[]))
    p.locator('#receiptForm input').set_input_files(dict(name='sample.json',mimeType='application/json',buffer=json.dumps(receipt).encode()))
    p.click('#receiptForm button')
    expect(p.locator('main')).to_contain_text('<b>probe</b>')
    listed=p.evaluate("Object.values(groups).flat()")
    assert sorted(listed)==sorted(p.evaluate("Object.keys(pages)")),listed
    assert p.locator('nav button').count()==len(listed)
    go('radar')
    assert p.locator('nav details').evaluate('d => d.open'), 'The archive stays open on its own pages'
    go('overview')
    assert not p.locator('nav details').evaluate('d => d.open'), 'Finished studies are folded away'
    go('radar')
    for slider in p.locator('#radarLab input[type=range]').all():
        expect(slider).to_have_accessible_name(re.compile(r'[A-Za-z]{3}'))
    for width in [390,820,1360]:
        p.set_viewport_size({'width':width,'height':900})
        for mode in ['overview','health','eventDesk','cpi','forward','stocks','regimes','wealth','lab','forecast','graph','replay','physical','radar','quarterly','discovery','council','data','journal','desk']:
            go(mode)
            p.wait_for_timeout(110)
            check_size()
    assert not errors,errors
    assert rejected==(['interpret','preview'] if online else []),rejected
    print('PASS', 'loopback' if online else 'offline', len(recorded), 'journal records')
    p.close()


if __name__=='__main__':
    os.environ.pop('ORACLE_LOCAL_QWEN',None)
    patch("automatic.Automatic.full", return_value=True).start()  # Every page is one press away. ui_reading.py checks the short menu.
    with tempfile.TemporaryDirectory() as tmp, OracleServer(Path(tmp)) as s,sync_playwright() as pw:
        threading.Thread(target=s.serve_forever,daemon=True).start()
        try:
            b=pw.chromium.launch(executable_path=os.getenv('ORACLE_TEST_BROWSER') or None)
            check_private_view(b)
            check_settings(b)
            check_connections(b)
            check_real_prices(b)
            check_practice(b)
            check_cpi_lock(b)
            check_managed(b)
            check_decisions(b)
            check_bad_day(b)
            check_arena(b)
            check_records(b)
            check_reading(b)
            check_moves(b)
            check_picture(b)
            check_strategies(b)
            check_odds(b)
            check_paper_orders(b)
            check_news(b, os.getenv('ORACLE_TEST_SCREENSHOTS'))
            preview=Path(tmp)/'offline.html'
            preview.write_text(build(),encoding='utf-8')
            check_journal_retry(b, s.launch_url)
            check_heatmap(b, preview.as_uri())
            for online,url in [(True,s.launch_url),(False,preview.as_uri())]:
                p=b.new_page(viewport={'width':1360,'height':950})
                exercise(p,url,online,os.getenv('ORACLE_TEST_SCREENSHOTS'))
            with tempfile.TemporaryDirectory() as other, OracleServer(Path(other)) as slow:
                threading.Thread(target=slow.serve_forever,daemon=True).start()
                try:
                    delayed_clicks(b.new_page(viewport={'width':1360,'height':950}), slow.launch_url)
                finally:
                    slow.shutdown()
            b.close()
        finally:
            s.shutdown()
