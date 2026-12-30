"""Alpaca prices and the paper key. Invented replies, a fake password store, no outside request."""
from datetime import date
from decimal import Decimal
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import alpaca
import connections
from key_store import Failure
import oracle
import stock_feed
import stock_paper
import stock_prices as sm

NOW = 1799074800  # 2027-01-04 15:00 UTC, 10:00 AM on a Monday in New York
IDENT, SECRET = "PKTESTTESTTEST" + "0" * 6, "marker" * 7
FIRST = date(2027, 1, 4)


class Store:
    data, state_now = None, None

    def __init__(self, service):
        assert service == "alpaca"

    def state(self):
        return Store.state_now or ("saved" if Store.data else "absent")

    def read(self):
        if not Store.data:
            raise Failure("none")
        return Store.data

    def write(self, data):
        Store.data = data

    def delete(self):
        Store.data = None


def snapshot(**changes):
    quote = {"ap": Decimal("86.42"), "as": 300, "bp": Decimal("86.40"), "bs": 200, "t": "2027-01-04T14:59:59.999999999Z"}
    return {name: {"latestQuote": {**quote, **changes}} for name in alpaca.FUNDS.values()}


class Service:
    """Answers by path and keeps what was asked."""

    def __init__(self, **replies):
        self.replies, self.asked = {"snapshots": snapshot(), "corporate-actions": self.events(), **replies}, []

    @staticmethod
    def events(**kinds):
        return {"corporate_actions": kinds, "next_page_token": None}

    def __call__(self, path, **query):
        self.asked.append((path, query))
        return self.replies[path.rsplit("/", 1)[1]]


def bars(day="2027-01-04", close=Decimal("86.42"), **extra):
    return {"bars": {n: [{"t": f"{day}T05:00:00Z", "c": close}] for n in alpaca.FUNDS.values()}, "next_page_token": None, **extra}


class PriceTests(unittest.TestCase):
    def refused(self, code, now=NOW, first=None, **replies):
        with self.assertRaises(Failure) as caught:
            alpaca.look(Service(**replies), first, now)
        self.assertEqual(str(caught.exception), code)

    def test_a_live_quote_is_rounded_against_the_account(self):
        service = Service(snapshots=snapshot(ap=Decimal("86.411"), bp=Decimal("86.409")))
        found = alpaca.look(service, None, NOW)
        self.assertEqual(found["quotes"]["us"], {"bid": 8640, "ask": 8642, "bidSize": 200, "askSize": 300,
                                                 "time": NOW - 1, "halted": False})
        self.assertEqual((set(found["quotes"]), found["actions"], len(service.asked)), ({"us", "world", "bonds"}, [], 1))
        self.assertEqual(service.asked[0][1]["feed"], "iex")

    def test_missing_old_wide_and_broken_quotes_are_refused(self):
        for code, change in (("quote", {"ap": 0}), ("quote", {"bp": 0}), ("quote", {"bp": 87}),
                             ("old", {"t": "2027-01-04T14:58:59Z"}), ("clock", {"t": "2027-01-04T15:00:06Z"}),
                             ("wide", {"ap": Decimal("87.40")}), ("response", {"t": "soon"}), ("response", {"ap": "86"}),
                             ("response", {"bp": -1}), ("response", {"as": None}), ("response", {"ap": True})):
            with self.subTest(change=change):
                self.refused(code, snapshots=snapshot(**change))
        for broken in ({}, {"SPYM": None}, {"SPYM": {}}):
            self.refused("response", snapshots=broken)

    def test_the_last_close_is_shown_after_hours_and_nothing_is_on_offer(self):
        close = sm.stamp(FIRST, sm.CLOSE)
        self.refused("closing", now=close + 60)
        for now in (close + alpaca.SETTLED, sm.stamp(date(2027, 1, 5), (9, 0))):
            service = Service(bars=bars())
            found = alpaca.look(service, None, now)["quotes"]["bonds"]
            self.assertEqual(found, {"bid": 8642, "ask": 8642, "bidSize": 0, "askSize": 0, "time": close, "halted": False})
            query = service.asked[0][1]
            self.assertEqual((query["start"], query["feed"], query["adjustment"]), ("2027-01-04", "sip", "raw"))
        late = close + 3600
        self.refused("quote", now=late, bars=bars("2026-12-31"))
        self.refused("quote", now=late, bars={"bars": {}, "next_page_token": None})
        self.refused("response", now=late, bars=bars(next_page_token="more"))

    def test_fund_events_use_the_day_they_take_effect(self):
        later = NOW + 86400
        fresh = snapshot(t="2027-01-05T14:59:59Z")
        paid = [{"symbol": "BND", "rate": Decimal("0.25"), "ex_date": "2027-01-05", "process_date": "2027-01-08"},
                {"symbol": "BND", "rate": Decimal("0.0312345"), "ex_date": "2027-01-05", "process_date": "2027-01-08"},
                {"symbol": "SPYM", "rate": 1, "ex_date": "2027-01-04", "process_date": "2027-01-07"},
                {"symbol": "SPYM", "rate": 1, "ex_date": "2027-01-06", "process_date": "2027-01-09"},
                {"symbol": "OTHER", "rate": 1, "ex_date": "2027-01-05", "process_date": "2027-01-08"}]
        split = [{"symbol": "VXUS", "new_rate": Decimal("1.5"), "old_rate": 1, "ex_date": "2027-01-05", "process_date": "2027-01-05"}]
        service = Service(snapshots=fresh, **{"corporate-actions": Service.events(cash_dividends=paid, forward_splits=split,
            stock_mergers=[{"acquirer_symbol": "SPYM", "acquiree_symbol": "OTHER", "process_date": "2027-01-05"}])})
        self.assertEqual(alpaca.look(service, FIRST, later)["actions"], [
            {"fund": "world", "kind": "split", "day": "2027-01-05", "new": 3, "old": 2},
            {"fund": "bonds", "kind": "dividend", "day": "2027-01-05", "micros": 281_234}])
        query = service.asked[0][1]
        self.assertEqual((query["start"], query["end"]), ("2027-01-04", "2027-05-05"))
        rename = [{"old_symbol": "SPYM", "new_symbol": "NEW", "process_date": "2027-01-05"}]
        self.refused("event", later, FIRST, snapshots=fresh, **{"corporate-actions": Service.events(name_changes=rename)})
        for broken in ({"next_page_token": "more", "corporate_actions": {}}, {}, Service.events(cash_dividends=[{"symbol": "BND"}])):
            self.refused("response", later, FIRST, snapshots=fresh, **{"corporate-actions": broken})

    def test_a_closed_fund_needs_no_quote(self):
        shown = snapshot(t="2027-01-05T14:59:59Z")
        del shown["VXUS"]
        gone = Service.events(redemptions=[{"symbol": "VXUS", "rate": Decimal("70.5"), "process_date": "2027-01-05"}])
        found = alpaca.look(Service(snapshots=shown, **{"corporate-actions": gone}), FIRST, NOW + 86400)
        self.assertEqual(found["actions"], [{"fund": "world", "kind": "closed", "day": "2027-01-05", "micros": 70_500_000}])
        self.assertEqual(set(found["quotes"]), {"us", "bonds"})


class RequestTests(unittest.TestCase):
    def get(self, status=200, body=b"{}", encoding=None):
        headers = SimpleNamespace(get=lambda name, other=None: encoding or other)
        reply = io.BytesIO(body)
        reply.status, reply.headers = status, headers
        with patch("alpaca.HTTPSConnection") as conn:
            conn.return_value.getresponse.return_value = reply
            try:
                return alpaca.getter(IDENT, SECRET)("/v2/stocks/snapshots", symbols="SPYM", feed="iex"), conn
            except Failure as failure:
                return str(failure), conn

    def test_one_address_and_the_key_only_in_headers(self):
        found, conn = self.get()
        self.assertEqual(found, {})
        self.assertEqual(conn.call_args.args, ("data.alpaca.markets",))
        method, url = conn.return_value.request.call_args.args
        self.assertEqual((method, parse_qs(urlsplit(url).query)), ("GET", {"symbols": ["SPYM"], "feed": ["iex"]}))
        self.assertNotIn(SECRET, url)
        self.assertEqual(conn.return_value.request.call_args.kwargs["headers"]["APCA-API-SECRET-KEY"], SECRET)
        conn.return_value.close.assert_called_once()

    def test_bad_replies_become_fixed_codes(self):
        for code, args in (("auth", (401,)), ("auth", (403,)), ("limit", (429,)), ("response", (302,)), ("response", (500,)),
                           ("response", (200, b"[]")), ("response", (200, b"{")), ("response", (200, b'{"a":1,"a":2}')),
                           ("response", (200, b" " * (alpaca.MAX_BODY + 1))), ("response", (200, b"{}", "gzip"))):
            with self.subTest(args=args[0]):
                self.assertEqual(self.get(*args)[0], code)
        with patch("alpaca.HTTPSConnection") as conn, self.assertRaisesRegex(Failure, "network"):
            conn.return_value.request.side_effect = OSError("private detail")
            alpaca.getter(IDENT, SECRET)("/x")


class KeyTests(unittest.TestCase):
    def setUp(self):
        for change in (patch.object(alpaca, "PasswordStore", Store), patch.object(alpaca, "require_desktop_user"),
                       patch.multiple(Store, data=None, state_now=None)):
            change.start()
            self.addCleanup(change.stop)

    def test_save_check_and_remove(self):
        with self.assertRaisesRegex(Failure, "none"):
            alpaca.status()
        alpaca.save(f" {IDENT}\n", SECRET + "\n")
        self.assertEqual((alpaca.status(), alpaca.credentials()), ({"code": "saved"}, (IDENT, SECRET)))
        with patch.object(Store, "state_now", "locked"), self.assertRaisesRegex(Failure, "locked"):
            alpaca.status()
        alpaca.remove()
        self.assertIsNone(Store.data)

    def test_live_keys_and_broken_ones_are_refused_without_repeating_them(self):
        import alpaca_window
        for ident, secret in (("AK" + IDENT[2:], SECRET), ("", SECRET), (IDENT, "short"), (IDENT, SECRET + "\nmore")):
            said = alpaca_window.submit(ident, secret)
            self.assertIn(said, alpaca.ERRORS.values())
            self.assertNotIn("marker", said)
        self.assertIsNone(Store.data)
        self.assertEqual(alpaca_window.submit(IDENT, SECRET), "")
        with patch.object(alpaca, "save", side_effect=ValueError(SECRET)):
            self.assertNotIn(SECRET, alpaca_window.submit(IDENT, SECRET))
        for data in (b"[]", b"{}", b"nope", json.dumps({"id": 1, "key": SECRET}).encode()):
            Store.data = data
            with self.assertRaisesRegex(Failure, "key"):
                alpaca.credentials()

    @unittest.skipIf(sys.platform == "win32", "Windows has no resource module, and the helper runs only on Linux")
    def test_the_helper_prints_no_key(self):
        Store.data = json.dumps({"id": IDENT, "key": SECRET}).encode()
        for command in (["status"], ["look", "new"], ["look", "bad"], ["verify"], ["other"], []):
            with patch("sys.argv", ["alpaca.py", *command]), patch("sys.stdout", io.StringIO()) as out, \
                    patch("sys.stderr", io.StringIO()) as err, patch("resource.setrlimit"), \
                    patch("alpaca.HTTPSConnection", side_effect=OSError(SECRET)):
                alpaca.main()
            self.assertNotIn("marker", out.getvalue() + err.getvalue())
            self.assertNotIn(IDENT, out.getvalue() + err.getvalue())


class FeedTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)

    def test_the_helper_gets_only_a_date_and_its_words_are_fixed(self):
        feed = stock_feed.Alpaca(lambda: {"HOME": "/nowhere"})
        with patch("stock_feed.subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, b'{"quotes":{},"actions":[]}', b"")
            feed.look(FIRST, NOW)
            self.assertEqual(run.call_args.args[0][1:3] + run.call_args.args[0][-2:], ["-I", "-B", "look", "2027-01-04"])
            self.assertEqual(run.call_args.kwargs["env"], {"HOME": "/nowhere"})
            for reply, words in (((1, b"", b"old"), alpaca.ERRORS["old"]), ((1, b"", b"private"), alpaca.ERRORS["failed"]),
                                 ((0, b"private", b""), alpaca.ERRORS["failed"]), ((0, b"[]", b""), alpaca.ERRORS["failed"])):
                run.return_value = subprocess.CompletedProcess([], *reply)
                with self.assertRaises(ValueError) as caught:
                    feed.look(None, NOW)
                self.assertEqual(str(caught.exception), words)
            run.side_effect = subprocess.TimeoutExpired("x", 1)
            with self.assertRaisesRegex(ValueError, "could not be read"):
                feed.look(None, NOW)

    def test_real_prices_run_the_account_and_the_ai_stays_off(self):
        feed = stock_feed.Alpaca(dict)
        desk = stock_paper.StockPaper(self.home, feed)
        self.addCleanup(desk.close)
        setup = {"dollars": 10_000, "goal": "balance", "years": 10, "maxLossPct": 40, "reservePct": 5, "funds": ["us", "bonds"]}
        with patch("stock_paper._now", return_value=NOW), patch.dict(os.environ, ORACLE_LOCAL_QWEN="1"), \
                patch("stock_feed.ask", lambda *_, env: alpaca.look(Service(), None, NOW)):
            desk.dispatch("managedSetup", {"setup": setup, "restart": False})
            plan = desk.dispatch("managedPlan", {})["plan"]
            for order in desk.dispatch("managedPlanOrders", {"plan": plan["id"]})["waiting"]:
                shown = desk.dispatch("managedApprove", {"id": order["id"], "approved": True})
            self.assertEqual({p["fund"] for p in shown["positions"]}, {"us", "bonds"})
            self.assertEqual((shown["real"], shown["names"]["us"], shown["ai"]["allowed"]), (True, "SPYM", False))
            asked = []
            desk._ask = lambda *a: asked.append(a)
            with self.assertRaisesRegex(ValueError, "may not read"):
                desk.dispatch("managedForecast", {"fund": "us"})
            self.assertEqual(asked, [])
        self.assertEqual([p.name for p in self.home.glob("stock*")], ["stock-real-prices.sqlite3"])

    def test_the_server_keeps_the_accounts_apart(self):
        with oracle.OracleServer(self.home / "plain") as server:
            self.assertIsNone(server.market)
        with oracle.OracleServer(self.home / "desktop", kalshi_balance=True) as server:
            self.assertTrue(server.market.prices.real)
            self.assertFalse(server.managed.prices.real)

    def test_connections_pass_on_only_fixed_words(self):
        desk = connections.Connections()
        with patch.object(desk, "_status", return_value={"state": "none"}), \
                patch("connections.stock_feed.ask", return_value={"code": "saved"}) as ask:
            shown = desk.dispatch("connectionCheck", {"service": "alpaca"})
            self.assertEqual((shown["notice"], shown["services"][1]["state"]), ("Alpaca accepted the paper key.", "saved"))
            self.assertEqual([c.args for c in ask.call_args_list], [("verify",), ("status",)])
            desk.dispatch("connectionRemove", {"service": "alpaca", "confirm": "remove"})
            self.assertIn(("remove",), [c.args for c in ask.call_args_list])
            for bad in ({"service": "kalshi"}, {"service": "alpaca", "key": SECRET}):
                with self.assertRaises(ValueError):
                    desk.dispatch("connectionCheck", bad)
            ask.side_effect = ValueError(alpaca.ERRORS["auth"])
            with self.assertRaisesRegex(connections.Refused, "did not accept"):
                desk.dispatch("connectionCheck", {"service": "alpaca"})


if __name__ == "__main__":
    unittest.main()
