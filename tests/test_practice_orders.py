"""Alpaca's practice account. An invented Alpaca in memory, no outside request and no key."""
from decimal import Decimal
import io
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

import alpaca
import alpaca_orders as ao
from key_store import Failure
import oracle
import practice_orders as po
import price_net
from test_stock_paper import Case, NOW

KEY = {"id": "PKTESTTESTTEST" + "0" * 6, "key": "marker" * 7}
NAME = "oracle-5-1799074800"


class Broker:
    """Answers like Alpaca's practice service. A test can lose replies, delay fills or refuse orders."""

    def __init__(self):
        self.orders, self.held, self.asked = {}, {"us": 0, "world": 0, "bonds": 0}, []
        self.cash, self.ident, self.status = Decimal("100000"), "account-one", "ACTIVE"
        self.fills, self.lose, self.refuse, self.down, self.race = None, "", 0, False, False

    def fill(self, name, shares):
        o = self.orders[name]
        role = next(r for r, s in ao.FUNDS.items() if s == o["symbol"])
        way = 1 if o["side"] == "buy" else -1
        o["filled_qty"] = str(int(o["filled_qty"]) + shares)
        o["filled_avg_price"] = o["limit_price"]
        o["status"] = "filled" if o["filled_qty"] == o["qty"] else "partially_filled"
        self.held[role] += way * shares
        self.cash -= way * shares * Decimal(o["limit_price"])

    def __call__(self, method, path, query=None, body=None):
        self.asked.append((method, path, body))
        if self.down:
            raise Failure("network")
        if path == "/v2/account":
            return 200, {"id": self.ident, "status": self.status, "cash": str(self.cash), "trading_blocked": False,
                         "account_blocked": False, "trade_suspended_by_user": False}
        if path == "/v2/positions":
            return 200, [{"symbol": ao.FUNDS[r], "qty": str(n)} for r, n in self.held.items() if n] + [{"symbol": "OTHER", "qty": "1"}]
        if path == "/v2/orders:by_client_order_id":
            found = self.orders.get(query["client_order_id"])
            return (200, dict(found)) if found else (404, None)
        if method == "DELETE":
            o = next(o for o in self.orders.values() if path.endswith("/" + o["id"]))
            if self.race:  # It fills just before the cancellation arrives.
                self.fill(o["client_order_id"], int(o["qty"]) - int(o["filled_qty"]))
                return 422, None
            o["status"] = "canceled"
            return 204, None
        if self.lose == "before":
            raise Failure("network")
        if self.refuse:
            return self.refuse, None
        name = body["client_order_id"]
        if name in self.orders:
            return 422, None
        self.orders[name] = {**{k: body[k] for k in ("symbol", "qty", "side", "type", "limit_price", "client_order_id")},
                             "id": str(uuid.uuid4()), "status": "new", "filled_qty": "0", "filled_avg_price": None}
        shares = int(body["qty"]) if self.fills is None else self.fills
        if shares:
            self.fill(name, shares)
        if self.lose == "after":
            raise Failure("network")
        return 200, dict(self.orders[name])

    def posts(self):
        return [b for m, _, b in self.asked if m == "POST"]


class OneOrderTests(unittest.TestCase):
    def setUp(self):
        self.broker = Broker()

    def send(self, fund="us", side="buy", shares=3, limit=8642, name=NAME):
        return ao.checked(lambda: ao.send(self.broker, name, fund, side, shares, limit, wait=lambda _: None))

    def refused(self, code, **kwargs):
        with self.assertRaises(Failure) as caught:
            self.send(**kwargs)
        self.assertEqual(str(caught.exception), code)

    def test_what_is_sent(self):
        found = self.send()
        self.assertEqual((found["state"], found["filled"], found["price"]), ("filled", 3, "86.42"))
        self.assertEqual(self.broker.posts(), [{"symbol": "SPYM", "qty": "3", "side": "buy", "type": "limit", "time_in_force": "day",
                                               "limit_price": "86.42", "client_order_id": NAME, "extended_hours": False, "position_intent": "buy_to_open"}])

    def test_the_same_order_is_never_sent_twice(self):
        self.send()
        self.send()
        self.assertEqual(len(self.broker.posts()), 1)
        self.refused("other", shares=4)
        self.assertEqual(self.broker.held["us"], 3)

    def test_a_lost_reply_is_looked_up_and_not_repeated(self):
        self.broker.lose = "after"
        self.assertEqual(self.send()["state"], "filled")
        self.assertEqual(len(self.broker.posts()), 1)
        self.broker.lose = "before"
        self.refused("unsure", name="oracle-6-1")
        self.assertEqual(len(self.broker.posts()), 2)

    def test_it_never_sells_more_than_alpaca_holds(self):
        self.refused("short", side="sell")
        self.broker.held["us"] = 3
        self.assertEqual(self.send(side="sell")["state"], "filled")
        self.assertEqual(self.broker.posts()[0]["position_intent"], "sell_to_close")

    def test_refusals_and_blocked_accounts(self):
        for status, code in ((403, "refused"), (422, "refused"), (401, "auth"), (429, "limit"), (500, "unsure"), (302, "unsure")):
            with self.subTest(status=status):
                self.broker.refuse = status
                self.refused(code)
        self.broker.status, self.broker.asked = "INACTIVE", []
        self.refused("blocked")
        self.assertEqual(self.broker.posts(), [])

    def test_replies_that_make_no_sense_are_refused(self):
        self.send()
        for change in ({"filled_qty": "4"}, {"qty": "2.5"}, {"status": "odd"}, {"symbol": "ABC"}, {"id": "../account"}, {"type": "market"}, {"limit_price": 86.42}):
            with self.subTest(change=change), patch.dict(self.broker.orders[NAME], change), self.assertRaisesRegex(Failure, "response"):
                ao.checked(ao.find, self.broker, NAME)

    def test_a_cancellation_that_comes_too_late(self):
        self.broker.fills = 1
        self.send()
        self.broker.race = True
        found = ao.cancel(self.broker, NAME)
        self.assertEqual((found["state"], found["filled"]), ("filled", 3))
        self.broker.race = False
        self.send(name="oracle-7-1")
        found = ao.cancel(self.broker, "oracle-7-1")
        self.assertEqual((found["state"], found["filled"]), ("cancelled", 1))

    def test_the_command_accepts_only_its_own_kind_of_order(self):
        for args in (("x", "us", "buy", "1", "1"), (NAME, "gold", "buy", "1", "1"), (NAME, "us", "short", "1", "1"),
                     (NAME, "us", "buy", "0", "1"), (NAME, "us", "buy", "1.5", "1"), (NAME, "us", "buy", "100001", "1")):
            with self.subTest(args=args), patch("alpaca_orders.KEY") as key, self.assertRaisesRegex(Failure, "failed"):
                key.read.return_value = KEY
                ao._send(*args)


class AddressTests(unittest.TestCase):
    def call(self, status=200, body=b"{}", method="POST"):
        reply = io.BytesIO(body)
        reply.status, reply.headers = status, SimpleNamespace(get=lambda name, other=None: other)
        with patch("alpaca_orders.HTTPSConnection") as conn:
            conn.return_value.getresponse.return_value = reply
            return ao.caller(KEY)(method, "/v2/orders", body={"a": 1}), conn

    def test_only_the_practice_address_and_a_practice_key(self):
        found, conn = self.call()
        self.assertEqual(found, (200, {}))
        self.assertEqual(conn.call_args.args, ("paper-api.alpaca.markets",))
        self.assertNotIn(KEY["key"], str(conn.return_value.request.call_args.args) + str(conn.return_value.request.call_args.kwargs["body"]))
        for path in oracle.Path(oracle.__file__).parent.glob("*.py"):
            self.assertNotRegex(path.read_text("utf-8"), r"(?<!paper-)(?<!\w)api\.alpaca\.markets", path.name)
        with self.assertRaisesRegex(Failure, "id"):
            alpaca.KEY.check({**KEY, "id": "AK" + KEY["id"][2:]})

    def test_redirects_are_not_followed_and_errors_repeat_nothing(self):
        self.assertEqual(self.call(302, b"private detail")[0], (302, None))
        self.assertEqual(self.call(204, b"", "DELETE")[0], (204, None))
        for body in (b"{", b'{"a":1,"a":2}', b" " * (price_net.MAX_BODY + 1)):
            with self.assertRaisesRegex(Failure, "response"):
                self.call(200, body)


class PracticeTests(Case):
    def setUp(self):
        super().setUp()
        self.broker = Broker()
        clock = patch("practice_orders._now", side_effect=lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.start()
        self.practice = self.fresh()

    def fresh(self):
        return po.Practice(self.home, self.status, self.ask)

    def ask(self, command, *args):
        """Runs the helper's own code against the invented Alpaca, and passes on only its fixed words."""
        try:
            if command == "send":
                name, fund, side, shares, limit = args
                done = ao.checked(lambda: ao.send(self.broker, name, fund, side, int(shares), int(limit), wait=lambda _: None))
            else:
                done = ao.checked({"look": ao.look, "cancel": ao.cancel}[command], self.broker, *args)
            return json.loads(json.dumps(done))
        except Failure as failure:
            raise ValueError(ao.ERRORS[str(failure)]) from None

    def on(self):
        return self.practice.dispatch("practiceSwitch", {"on": True})

    def check(self):
        return self.practice.dispatch("practiceCheck", {})

    def approved(self, **kwargs):
        order = self.order(**kwargs)
        return order["id"], self.practice.after("managedApprove", {"id": order["id"], "approved": True}, self.approve(order))

    def test_nothing_is_sent_while_it_is_off(self):
        number, found = self.approved()
        self.assertNotIn("practice", found)
        self.assertEqual(self.broker.asked, [])
        self.assertFalse(self.practice.path.exists())
        self.now += 1
        self.assertEqual(self.on()["unsent"], [])  # Approved before it was on
        self.assertEqual(self.broker.posts(), [])

    def test_only_an_approved_and_filled_order_is_sent(self):
        self.on()
        order = self.order()
        self.assertEqual(self.broker.posts(), [])
        with self.assertRaises(ValueError):
            self.practice.dispatch("practiceSend", {"id": order["id"]})
        self.feed.size = 4  # Oracle fills 4 of 10, so Alpaca gets 4.
        found = self.practice.after("managedApprove", {"id": order["id"]}, self.approve(order))
        self.assertEqual(found["practice"], {"problem": "", "order": "filled"})
        self.assertEqual([(b["qty"], b["limit_price"]) for b in self.broker.posts()], [("4", "100.00")])
        found = self.check()
        self.assertEqual(found["holdings"][0], {"fund": "us", "oracle": 4, "expected": "4", "alpaca": "4"})
        self.assertEqual((found["paused"], found["cash"]), ("", 9_960_000))
        missed = self.order()
        self.feed.price["us"] = (10_990, 11_000)
        found = self.practice.after("managedApprove", {"id": missed["id"]}, self.approve(missed))
        self.assertEqual((found["practice"]["order"], len(self.broker.posts())), (None, 1))

    def test_a_problem_at_alpaca_leaves_the_ledger_as_it_is(self):
        self.on()
        self.broker.refuse = 403
        number, found = self.approved()
        self.assertEqual(found["history"][0]["state"], "filled")
        self.assertEqual(found["practice"]["problem"], ao.ERRORS["refused"])
        self.assertEqual([o["id"] for o in self.practice.status()["unsent"]], [number])
        self.broker.refuse = 0
        self.assertEqual(self.practice.dispatch("practiceSend", {"id": number})["orders"][0]["state"], "filled")
        with self.assertRaises(ValueError):
            self.practice.dispatch("practiceSend", {"id": number})

    def test_after_a_timeout_it_looks_before_it_sends_again(self):
        self.on()
        self.broker.lose = "before"
        number, found = self.approved()
        self.assertEqual(self.practice.status()["orders"][0]["state"], "unsure")
        self.assertEqual(self.practice.status()["unsent"], [])
        with self.assertRaises(ValueError):
            self.practice.dispatch("practiceSend", {"id": number})
        self.assertEqual(self.check()["orders"][0]["state"], "unsure")  # It could still be on its way.
        self.now += 61
        self.assertEqual([o["id"] for o in self.check()["unsent"]], [number])
        self.broker.lose = ""
        self.practice.dispatch("practiceSend", {"id": number})
        self.assertEqual(self.broker.held["us"], 10)

    def test_a_crash_while_sending_is_settled_by_asking(self):
        self.on()
        with patch.object(self, "ask", side_effect=self.ask) as ask:
            self.practice = self.fresh()
            real = ask.side_effect

            def crash(command, *args):
                done = real(command, *args)
                if command == "send":
                    raise KeyboardInterrupt
                return done
            ask.side_effect = crash
            with self.assertRaises(KeyboardInterrupt):
                self.approved()
        self.practice = self.fresh()
        self.assertEqual(self.practice.status()["orders"][0]["state"], "sending")
        self.assertEqual(self.check()["orders"][0]["state"], "filled")
        self.assertEqual(len(self.broker.posts()), 1)

    def test_partial_fills_are_followed_to_the_end(self):
        self.on()
        self.broker.fills = 3
        number, found = self.approved()
        self.assertEqual(found["practice"]["order"], "open")
        found = self.check()
        self.assertEqual((found["orders"][0]["filled"], found["paused"]), (3, ""))
        found = self.practice.dispatch("practiceCancel", {"id": number})
        self.assertEqual((found["orders"][0]["state"], found["orders"][0]["filled"]), ("cancelled", 3))
        found = self.check()
        self.assertEqual((found["paused"], found["holdings"][0]["oracle"], found["holdings"][0]["alpaca"]), ("", 10, "3"))

    def test_stopping_the_account_cancels_what_is_open(self):
        self.on()
        self.broker.fills = 0
        number, _ = self.approved()
        found = self.practice.after("managedStop", {"stopped": True}, self.desk.dispatch("managedStop", {"stopped": True}))
        self.assertEqual(found["practice"]["problem"], "")
        self.assertEqual(self.practice.status()["orders"][0]["state"], "cancelled")
        self.broker.down = True
        found = self.practice.after("managedStop", {"stopped": True}, self.desk.dispatch("managedStop", {"stopped": True}))
        self.assertTrue(found["stopped"])

    def test_a_stop_during_the_request_sends_nothing(self):
        self.on()
        order = self.order()
        filled = self.approve(order)
        self.desk.dispatch("managedStop", {"stopped": True})
        found = self.practice.after("managedApprove", {"id": order["id"]}, filled)
        self.assertTrue(found["practice"]["problem"])
        self.assertEqual(self.broker.posts(), [])

    def test_any_difference_stops_sending_until_the_owner_starts_again(self):
        self.on()
        self.approved()
        self.broker.held["us"] += 1  # Someone traded at Alpaca itself.
        self.assertTrue(self.check()["paused"])
        self.assertEqual(self.approved()[1]["practice"]["problem"], po.PAUSED)
        self.assertEqual(len(self.broker.posts()), 1)
        self.now += 1
        found = self.on()
        self.assertEqual((found["paused"], found["holdings"][0]["expected"], found["unsent"]), ("", "11", []))
        self.broker.ident = "account-two"
        self.assertEqual(self.check()["paused"], po.OTHER)

    def test_old_orders_are_not_sent_later(self):
        self.on()
        self.broker.refuse = 403
        number, _ = self.approved()
        self.now += 86400
        self.assertEqual(self.practice.status()["unsent"], [])
        self.now = NOW + 7 * 3600  # After the close, so Alpaca would keep it for the next day.
        with self.assertRaisesRegex(ValueError, "closed"):
            self.practice.dispatch("practiceSend", {"id": number})

    def test_turning_it_off_always_works(self):
        self.on()
        self.broker.fills = 0
        self.approved()
        self.broker.down = True
        found = self.practice.dispatch("practiceSwitch", {"on": False})
        self.assertEqual((found["on"], found["problem"]), (False, ao.ERRORS["network"]))
        with self.assertRaisesRegex(ValueError, "off"):
            self.check()

    def test_an_order_left_open_is_never_forgotten(self):
        self.on()
        self.broker.fills = 0
        number, _ = self.approved()
        self.broker.down = True
        self.practice.dispatch("practiceSwitch", {"on": False})
        self.assertEqual(self.practice.status()["left"], 1)
        with self.assertRaises(ValueError):  # Connecting again would forget it.
            self.on()
        found = self.practice.after("managedStop", {"stopped": True}, self.desk.dispatch("managedStop", {"stopped": True}))
        self.assertEqual(found["practice"]["problem"], ao.ERRORS["network"])
        self.broker.down = False
        self.practice.after("managedStop", {"stopped": True}, self.desk.dispatch("managedStop", {"stopped": True}))
        self.assertEqual([o["status"] for o in self.broker.orders.values()], ["canceled"])
        self.assertEqual((self.practice.status()["left"], self.on()["on"]), (0, True))

    def test_connecting_again_cancels_what_was_left(self):
        self.on()
        self.broker.fills = 0
        self.approved()
        self.broker.down = True
        self.practice.dispatch("practiceSwitch", {"on": False})
        self.broker.down = False
        self.assertTrue(self.on()["on"])
        self.assertEqual([o["status"] for o in self.broker.orders.values()], ["canceled"])

    def test_an_order_alpaca_never_got_does_not_block_a_new_start(self):
        self.on()
        self.broker.lose = "before"
        self.approved()
        self.practice.dispatch("practiceSwitch", {"on": False})
        with self.assertRaises(ValueError):
            self.on()
        self.now += 61
        self.assertTrue(self.on()["on"])

    def test_a_damaged_file_never_undoes_an_approval(self):
        self.on()
        self.practice.path.write_bytes(b"not a database, and long enough to be noticed as one" * 20)
        _, found = self.approved()
        self.assertEqual((found["history"][0]["state"], found["practice"]["problem"]), ("filled", ao.ERRORS["failed"]))
        with self.assertRaisesRegex(ValueError, "could not be read"):
            self.practice.dispatch("practice", {})

    def test_requests_have_exact_fields(self):
        self.on()
        for action, payload in (("practice", {"x": 1}), ("practiceSwitch", {"on": 1}), ("practiceSend", {"id": "5"}), ("practiceCancel", {"id": 99})):
            with self.subTest(action=action), self.assertRaises(ValueError):
                self.practice.dispatch(action, payload)


class ServerTests(Case):
    def test_only_the_desktop_app_has_it(self):
        with oracle.OracleServer(self.home / "plain") as server:
            self.assertIsNone(server.practice)
        with oracle.OracleServer(self.home / "desktop", kalshi_balance=True) as server:
            self.assertFalse(server.practice.dispatch("practice", {})["on"])


if __name__ == "__main__":
    unittest.main()
