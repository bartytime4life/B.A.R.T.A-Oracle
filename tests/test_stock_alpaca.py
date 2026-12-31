"""Alpaca prices and the paper key. Invented replies, a fake password store, no outside request."""
from datetime import date
from decimal import Decimal
import io
import json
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
import eodhd
from key_store import Failure
import oracle
import price_net
import stock_evidence
import stock_feed
import stock_paper
import stock_prices as sm
from stock_public import Public

NOW = 1799074800  # 2027-01-04 15:00 UTC, 10:00 AM on a Monday in New York
IDENT, SECRET = "PKTESTTESTTEST" + "0" * 6, "marker" * 7
FIRST = date(2027, 1, 4)


class Store:
    data, state_now = None, None

    def __init__(self, service):
        assert service in ("alpaca", "eodhd")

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
        with patch("price_net.HTTPSConnection") as conn:
            conn.return_value.getresponse.return_value = reply
            try:
                return alpaca.getter({"id": IDENT, "key": SECRET})("/v2/stocks/snapshots", symbols="SPYM", feed="iex"), conn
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
                           ("response", (200, b" " * (price_net.MAX_BODY + 1))), ("response", (200, b"{}", "gzip"))):
            with self.subTest(args=args[0]):
                self.assertEqual(self.get(*args)[0], code)
        with patch("price_net.HTTPSConnection") as conn, self.assertRaisesRegex(Failure, "network"):
            conn.return_value.request.side_effect = OSError("private detail")
            alpaca.getter({"id": IDENT, "key": SECRET})("/x")


class KeyTests(unittest.TestCase):
    def setUp(self):
        for change in (patch.object(price_net, "PasswordStore", Store), patch.object(price_net, "require_desktop_user"),
                       patch.multiple(Store, data=None, state_now=None)):
            change.start()
            self.addCleanup(change.stop)

    def test_save_check_and_remove(self):
        for key, values in ((alpaca.KEY, {"id": IDENT, "key": SECRET}), (eodhd.KEY, {"key": "0123abc.45678"})):
            with self.assertRaisesRegex(Failure, "none"):
                key.status()
            key.save(**{name: f" {value}\n" for name, value in values.items()})
            self.assertEqual((key.status(), key.read()), ({"code": "saved"}, values))
            with patch.object(Store, "state_now", "locked"), self.assertRaisesRegex(Failure, "locked"):
                key.status()
            key.remove()
            self.assertIsNone(Store.data)

    def test_live_keys_and_broken_ones_are_refused_without_repeating_them(self):
        from stock_key_window import submit
        for service, values in (("alpaca", {"id": "AK" + IDENT[2:], "key": SECRET}), ("alpaca", {"id": "", "key": SECRET}),
                                ("alpaca", {"id": IDENT, "key": "short"}), ("alpaca", {"id": IDENT, "key": SECRET + "\nmore"}),
                                ("eodhd", {"key": "demo"}), ("eodhd", {"key": "marker&x=1"})):
            said = submit(service, **values)
            self.assertIn(said, stock_feed.HELPERS[service].values())
            self.assertNotIn("marker", said)
        self.assertIsNone(Store.data)
        self.assertEqual(submit("alpaca", id=IDENT, key=SECRET), "")
        with patch.object(price_net.json, "dumps", side_effect=ValueError(SECRET)):
            self.assertNotIn(SECRET, submit("alpaca", id=IDENT, key=SECRET))
        for data in (b"[]", b"{}", b"nope", json.dumps({"id": 1, "key": SECRET}).encode()):
            Store.data = data
            with self.assertRaises(Failure):
                alpaca.KEY.read()

    @unittest.skipIf(sys.platform == "win32", "Windows has no resource module, and the helpers run only on Linux")
    def test_the_helpers_print_no_key(self):
        self.addCleanup(patch.stopall)
        patch("eodhd.reserve").start()  # The budget has separate tests; never touch an operator's counter.
        for module, what, values in ((alpaca, None, {"id": IDENT, "key": SECRET}), (eodhd, "us", {"key": SECRET})):
            Store.data = json.dumps(values).encode()
            commands = {"status": module.KEY.status, "verify": module.verify,
                        "look": lambda _: module.look(module.getter(values if module is alpaca else SECRET), what, NOW)}
            for command in (["status"], ["look", "x"], ["look"], ["verify"], ["verify", "more"], ["other"], []):
                with patch("sys.argv", ["helper", *command]), patch("sys.stdout", io.StringIO()) as out, \
                        patch("sys.stderr", io.StringIO()) as err, patch("resource.setrlimit"), \
                        patch("price_net.HTTPSConnection", side_effect=OSError(SECRET)):
                    price_net.run(commands, module.ERRORS)
                said = out.getvalue() + err.getvalue()
                self.assertNotIn("marker", said)
                self.assertNotIn(IDENT, said)


class ClosingPriceTests(unittest.TestCase):
    """EODHD replies, for the AI only."""
    PAID = {"date": "2026-12-01", "unadjustedValue": Decimal("0.25"), "value": Decimal("0.125"), "currency": "USD"}

    @staticmethod
    def rows(last=date(2026, 12, 31), count=250):
        rows = []
        while len(rows) < count:
            rows.append({"date": str(last), "close": Decimal("86.421") + len(rows) % 3, "adjusted_close": 1})
            last = sm.before(last)
        return rows[::-1]

    def look(self, rows=None, dividends=(), splits=()):
        self.asked = []
        replies = {"eod": self.rows() if rows is None else rows, "div": list(dividends), "splits": list(splits)}

        def get(path, **query):
            self.asked.append((path, query["to"]))
            return replies[path.split("/")[2]]
        return eodhd.look(get, "us", NOW)

    def test_a_year_of_closes_and_payments_as_they_were(self):
        found = self.look(dividends=[self.PAID], splits=[{"date": "2026-12-15", "split": "2.000000/1.000000"}])
        self.assertEqual((len(found["closes"]), found["closes"][-1]), (250, ["2026-12-31", 8642]))
        self.assertEqual(found["actions"], [{"kind": "dividend", "day": "2026-12-01", "micros": 250_000},
                                            {"kind": "split", "day": "2026-12-15", "new": 2, "old": 1}])
        # At 10 AM the newest close anyone may use is the last session's.
        self.assertEqual(self.asked, [(f"/api/{part}/SPYM.US", "2026-12-31") for part in ("eod", "div", "splits")])

    def test_a_day_counts_only_once_its_close_is_posted(self):
        close = sm.stamp(FIRST, sm.CLOSE)
        self.assertEqual(eodhd.finished(close + 60), date(2026, 12, 31))
        self.assertEqual(eodhd.finished(close + eodhd.POSTED), FIRST)

    def test_old_broken_and_future_replies_are_refused(self):
        good = self.rows()
        for code, rows in (("old", good[:-5]), ("response", good[:100] + good[105:]), ("response", []), ("response", good[::-1]),
                           ("response", good + good[-1:]), ("response", good + [{"date": "2027-01-04", "close": 1}]),
                           ("response", good[:-1] + [{"date": "2026-12-31", "close": 0}]), ("response", [{"date": "2026-12-31"}]),
                           ("response", [{"date": "2026-01-03", "close": 1}] + good[-200:]), ("response", ["x"])):
            with self.subTest(code=code, rows=len(rows)), self.assertRaises(Failure) as caught:
                self.look(rows)
            self.assertEqual(str(caught.exception), code)
        self.look(good[:-2])  # One or two late days are fine.
        for broken in ({"dividends": [{**self.PAID, "currency": "EUR"}]}, {"splits": [{"date": "2026-12-15", "split": "2:1"}]},
                       {"splits": [{"date": "2026-12-15", "split": "0/1"}]}):
            with self.assertRaisesRegex(Failure, "response"):
                self.look(**broken)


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

    def test_the_ai_reads_and_is_scored_on_eodhd_and_never_sees_alpaca(self):
        clock, asked, shown = [NOW], [], []

        def helper(service, *command, env):
            asked.append(service)
            if service == "alpaca":  # A price that appears nowhere else, so a leak would show.
                quote = {"ap": Decimal("77.79"), "bp": Decimal("77.77"), "t": f"{sm.new_york_day(clock[0])}T14:59:59Z"}
                return alpaca.look(Service(snapshots=snapshot(**quote)), None, clock[0])
            rows = ClosingPriceTests.rows(eodhd.finished(clock[0]))
            for row in rows:
                if row["date"] >= "2027-01-04":  # The day it was asked, then every later day
                    row["close"] = 110 if row["date"] == "2027-01-04" else 99
            return eodhd.look(lambda path, **_: rows if "/eod/" in path else [], command[1], clock[0])

        def model(name, seen, usual):
            shown.append(json.dumps([name, seen, usual]))
            return "a" * 64, json.dumps({"reason": "x", "opposing": "y", "probability": 95,
                                         "sources": [e["id"] for e in seen], "horizon": 21})

        def account():
            desk = stock_paper.StockPaper(self.home, stock_feed.Alpaca(dict), study=stock_feed.Eodhd(dict), ask=model,
                                          public=Public(lambda: [{"published": "2026-12-30T12:00:00Z", "title": "Policy statement"}], lambda _: []))
            self.addCleanup(desk.close)
            return desk
        desk = account()
        setup = {"dollars": 10_000, "goal": "balance", "years": 10, "maxLossPct": 40, "reservePct": 5, "funds": ["us", "bonds"]}
        with patch("stock_paper._now", side_effect=lambda: clock[0]), \
                patch("stock_feed.ask", helper):
            desk.dispatch("managedSetup", {"setup": setup, "restart": False})
            desk.dispatch("managedAISwitch", {"on": True})
            with patch("analyst.version", return_value="a" * 64):
                desk.dispatch("managedLock", {"confirm": "lock"})
            made = desk.dispatch("managedForecast", {"fund": "us"})["forecasts"]["rows"][0]
            self.assertIn("EODHD", shown[0])
            for word in ("77.7", "777", "Alpaca"):
                self.assertNotIn(word, shown[0])
            self.assertEqual((made["by"]["prices"], made["twice"], made["result"]), ("eodhd-eod-1", None, None))
            plan = desk.dispatch("managedPlan", {})["plan"]
            for order in desk.dispatch("managedPlanOrders", {"plan": plan["id"]})["waiting"]:
                held = desk.dispatch("managedApprove", {"id": order["id"], "approved": True})
            self.assertEqual({p["fund"] for p in held["positions"]}, {"us", "bonds"})
            self.assertEqual((held["real"], held["names"]["us"]), (True, "SPYM"))
            # On the due day its close is not known yet.
            due = date.fromisoformat(made["due"])
            clock[0] = sm.stamp(due, (10, 0))
            self.assertIsNone(desk.dispatch("managedCheck", {})["forecasts"]["rows"][0]["result"])
            clock[0] = sm.stamp(sm.after(due, 1), (10, 0))
            with patch.object(desk.study, "load", side_effect=ValueError("No key.")):
                late = desk.dispatch("managedCheck", {})
            self.assertEqual((late["note"], late["forecasts"]["rows"][0]["result"]), ("No key.", None))
            done = desk.dispatch("managedCheck", {})["forecasts"]["rows"][0]["result"]
            # From the close on the day it was asked, 110, to the close on the due day, 99.
            self.assertEqual((done["day"], done["up"], round(done["change"], 6)), (made["due"], False, -10))
            desk.close()
            asked.clear()
            self.assertEqual(account().dispatch("managedStatus", {})["forecasts"]["rows"][0]["result"], done)
            self.assertEqual(asked, [])
        self.assertEqual([p.name for p in self.home.glob("stock*")], ["stock-real-prices.sqlite3"])

    def test_a_missing_due_day_waits_for_its_close(self):
        study, due = stock_feed.Eodhd(dict), "2027-01-06"
        days = [str(sm.after(date(2027, 1, 4), n)) for n in range(14)]

        def outcome(known):
            study._kept["us"] = {"closes": [[day, 100 + i] for i, day in enumerate(days) if day in known], "actions": []}
            return stock_evidence.outcome(study, "us", days[0], due, sm.stamp(date.fromisoformat(days[-1]), (18, 0)))
        self.assertIsNone(outcome(days[:2]))
        self.assertIsNone(outcome(days[:2] + days[3:6]))
        self.assertEqual(outcome(days[:6])["day"], due)
        # Still nothing two weeks later, so the market was closed that day.
        self.assertEqual(outcome(days[:2] + days[3:])["day"], days[3])

    def test_closing_prices_are_asked_for_once_a_day(self):
        study = stock_feed.Eodhd(dict)
        reply = {"closes": [["2026-12-30", 100], ["2026-12-31", 101]], "actions": [{"kind": "dividend", "day": "2026-12-31", "micros": 1}]}
        with patch("stock_feed.ask", return_value=reply) as ask:
            self.assertEqual((study.closes("us", NOW), study.actions("us", "2026-01-01", "2027-01-01")), ([], []))
            for _ in range(3):
                study.load("us", NOW)
            ask.assert_called_once()
            evening = sm.stamp(FIRST, sm.CLOSE) + eodhd.POSTED
            for _ in range(3):  # Not posted yet, so it waits an hour before asking again.
                study.load("us", evening)
            self.assertEqual(ask.call_count, 2)
            study.load("us", evening + study.AGAIN)
            self.assertEqual(ask.call_count, 3)
        self.assertEqual(study.actions("us", "2026-12-31", "2027-01-01"), [])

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
            self.assertEqual((shown["notice"], shown["services"][1]["state"]), ("Alpaca accepted the key.", "saved"))
            self.assertEqual([c.args for c in ask.call_args_list], [("alpaca", "verify"), ("alpaca", "status"), ("eodhd", "status")])
            desk.dispatch("connectionRemove", {"service": "alpaca", "confirm": "remove"})
            self.assertIn(("alpaca", "remove"), [c.args for c in ask.call_args_list])
            for bad in ({"service": "kalshi"}, {"service": "alpaca", "key": SECRET}):
                with self.assertRaises(ValueError):
                    desk.dispatch("connectionCheck", bad)
            ask.side_effect = ValueError(alpaca.ERRORS["auth"])
            with self.assertRaisesRegex(connections.Refused, "did not accept"):
                desk.dispatch("connectionCheck", {"service": "alpaca"})


if __name__ == "__main__":
    unittest.main()
