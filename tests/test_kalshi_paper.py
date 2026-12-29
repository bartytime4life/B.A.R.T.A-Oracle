"""Paper orders on synthetic contracts. No test makes an external request."""
from pathlib import Path
import json
import sqlite3
import subprocess
import shutil
import tempfile
import unittest
from unittest.mock import patch

import kalshi
import kalshi_paper as kp
from test_kalshi import market

ROOT = Path(kp.__file__).resolve().parent
NOW = 1893456000  # 2030-01-01 00:00 UTC, one and a half days before the synthetic close
FEE = {"series": {"ticker": "DEMO", "fee_type": "quadratic", "fee_multiplier": 1}}


class PaperOrderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.now = NOW
        for item in (patch("kalshi_paper._now", side_effect=lambda: self.now),
                     patch("kalshi._get", side_effect=self.reply)):
            item.start()
            self.addCleanup(item.stop)
        self.rows, self.fee = {}, FEE
        self.no, self.yes = [["0.5000", "100.00"], ["0.6000", "50.00"]], [["0.3000", "100.00"]]
        self.calls, self.during = [], None
        self.desk = self.open()

    def open(self):
        desk = kp.PaperOrders(self.home, kalshi.KalshiReader())
        self.addCleanup(desk.close)
        return desk

    def row(self, ticker):
        return self.rows.get(ticker) or market(ticker, rules_primary="Synthetic rules")

    def reply(self, url):
        self.calls.append(url)
        self.assertTrue(url.startswith("https://external-api-read.kalshi.com/trade-api/v2/"))
        if self.during:
            run, self.during = self.during, None
            run()
        if "/series/" in url:
            return self.fee
        if "/orderbook" in url:
            return {"orderbook_fp": {"yes_dollars": self.yes, "no_dollars": self.no}}
        return {"market": self.row(url.rsplit("/", 1)[1])}

    def ticket(self, ticker="DEMO-A-T1", **changes):
        payload = dict(ticker=ticker, side="yes", count=10, limit=4500, reason="Test the arithmetic",
                       strategy="My own idea", chance=None, forecast=None, optIn=True)
        return self.desk.dispatch("paperTicket", {**payload, **changes})["waiting"][0]

    def approve(self, number):
        return self.desk.dispatch("paperApprove", {"id": number, "approved": True, "optIn": True})

    def settle(self, value, ticker="DEMO-A-T1", result=None):
        self.rows[ticker] = market(ticker, status="finalized", settlement_value_dollars=value,
                                   result=result or {"1.0000": "yes", "0.0000": "no"}.get(value, "scalar"))
        return self.desk.dispatch("paperSettle", {"ticker": ticker, "optIn": True})

    def test_nothing_fills_before_approval_and_the_cost_is_exact(self):
        order = self.ticket()
        status = self.desk.dispatch("paperStatus", {})
        self.assertEqual((status["cash"], status["positions"]), (kp.START, []))
        filled = self.approve(order["id"])
        # Best Yes ask is 40 cents. Ten contracts cost $4 plus 0.07 x 10 x 0.4 x 0.6 = $0.168.
        self.assertEqual(filled["cash"], kp.START - 4_168_000)
        self.assertEqual(filled["positions"][0]["fees"], 168_000)
        self.assertEqual(filled["filledNow"], 10)
        with self.assertRaisesRegex(ValueError, "no longer waiting"):
            self.approve(order["id"])
        self.assertEqual(self.desk.dispatch("paperStatus", {})["cash"], filled["cash"])

    def test_wins_losses_and_partial_values_settle(self):
        for value, side, each in (("1.0000", "yes", 1), ("0.0000", "yes", 0), ("0.0000", "no", 1),
                                  ("0.2500", "no", .75)):
            with self.subTest(value=value, side=side):
                ticker = f"DEMO-{side.upper()}{value[2]}{value[0]}-T1"
                before = self.desk.dispatch("paperStatus", {})["cash"]
                filled = self.approve(self.ticket(ticker, side=side, limit=7500)["id"])
                cost = before - filled["cash"]
                done = self.settle(value, ticker)
                self.assertEqual(done["cash"], before - cost + round(each * 10_000_000))
                self.assertEqual(done["history"][0]["net"], round(each * 10_000_000) - cost)
                self.assertEqual(done["positions"], [])

    def test_only_a_final_result_settles(self):
        self.approve(self.ticket()["id"])
        for status in ("active", "closed", "determined", "disputed", "amended"):
            self.rows["DEMO-A-T1"] = market(status=status, result="yes", settlement_value_dollars="1.0000")
            waiting = self.desk.dispatch("paperSettle", {"ticker": "DEMO-A-T1", "optIn": True})
            self.assertEqual((waiting["pending"], len(waiting["positions"])), (status, 1))
        self.rows["DEMO-A-T1"] = market(status="finalized", result="yes", settlement_value_dollars="0.0000")
        with self.assertRaises(kalshi.Unavailable):
            self.desk.dispatch("paperSettle", {"ticker": "DEMO-A-T1", "optIn": True})
        self.settle("1.0000")
        with self.assertRaisesRegex(ValueError, "no paper position"):
            self.settle("1.0000")

    def test_worse_price_fills_nothing(self):
        order = self.ticket()
        self.no = [["0.5400", "100.00"]]
        result = self.approve(order["id"])
        self.assertEqual((result["cash"], result["history"][0]["state"]), (kp.START, "missed"))
        self.assertIn("past your limit", result["history"][0]["note"])

    def test_partial_fill_stops_at_the_limit_and_the_visible_size(self):
        self.no = [["0.5000", "100.00"], ["0.6000", "3.70"]]
        result = self.approve(self.ticket()["id"])
        self.assertEqual((result["filledNow"], result["positions"][0]["count"]), (3, 3))

    def test_changed_rules_or_fees_fill_nothing(self):
        order = self.ticket()
        self.rows["DEMO-A-T1"] = market(rules_primary="Different rules")
        self.assertIn("rules", self.approve(order["id"])["history"][0]["note"])
        self.rows.clear()
        order = self.ticket(limit=4000)
        self.fee = {"series": {**FEE["series"], "fee_multiplier": 2}}
        self.assertIn("Fees rose", self.approve(order["id"])["history"][0]["note"])

    def test_unknown_fee_models_and_closed_contracts_are_refused(self):
        for change in ({"fee_type": "flat"}, {"fee_multiplier": 11}, {"fee_multiplier": 1.001}):
            self.fee = {"series": {**FEE["series"], **change}}
            with self.subTest(change=change), self.assertRaisesRegex(kalshi.Unavailable, "fees"):
                self.ticket()
        self.fee = FEE
        self.rows["DEMO-A-T1"] = market(status="closed")
        with self.assertRaisesRegex(kalshi.Unavailable, "not open"):
            self.ticket()

    def test_stop_cancels_waiting_orders_even_while_kalshi_answers(self):
        order = self.ticket()
        self.during = lambda: self.desk.dispatch("paperStop", {"stopped": True})
        with self.assertRaisesRegex(ValueError, "no longer waiting"):
            self.approve(order["id"])
        with self.assertRaisesRegex(ValueError, "stopped"):
            self.ticket()
        status = self.desk.dispatch("paperStop", {"stopped": False})
        self.assertEqual((status["cash"], status["history"][0]["state"], len(status["denied"])),
                         (kp.START, "stopped", 1))

    def test_double_approval_fills_once(self):
        order = self.ticket()
        self.during = lambda: self.approve_on(order["id"])
        with self.assertRaisesRegex(ValueError, "no longer waiting"):
            self.approve(order["id"])
        self.assertEqual(self.desk.dispatch("paperStatus", {})["positions"][0]["count"], 10)

    def approve_on(self, number):
        # A second window has its own request, so give it its own reader.
        reader, self.desk._reader = self.desk._reader, kalshi.KalshiReader()
        try:
            self.approve(number)
        finally:
            self.desk._reader = reader

    def test_orders_expire(self):
        order = self.ticket()
        self.now += 86400
        self.assertEqual(self.desk.dispatch("paperStatus", {})["history"][0]["state"], "expired")
        calls = len(self.calls)
        with self.assertRaisesRegex(ValueError, "expired"):
            self.approve(order["id"])
        self.assertEqual(len(self.calls), calls)

    def test_position_limits(self):
        self.no = [["0.6000", "100000.00"]]
        with self.assertRaisesRegex(ValueError, "5%"):
            self.ticket(count=1300, limit=4000)
        for name in ("T1", "T2"):
            self.approve(self.ticket(f"DEMO-A-{name}", count=1100, limit=4000)["id"])
        with self.assertRaisesRegex(ValueError, "10%"):
            self.ticket("DEMO-A-T3", count=1100, limit=4000)
        with self.assertRaisesRegex(ValueError, "other side"):
            self.ticket("DEMO-A-T1", side="no", count=1, limit=8000)
        for event in "BCDEFGHIJ":
            last = event
            try:
                self.approve(self.ticket(f"DEMO-{event}-T1", count=1100, limit=4000)["id"])
            except ValueError as error:
                self.assertIn("50%", str(error))
                break
        self.assertEqual(last, "J")
        self.assertEqual(len(self.desk.dispatch("paperStatus", {})["denied"]), 4)

    def test_loss_limits_reset_with_time(self):
        self.no = [["0.6000", "100000.00"]]
        for event in "AB":
            self.approve(self.ticket(f"DEMO-{event}-T1", count=1150, limit=4000)["id"])
        waiting = self.ticket("DEMO-C-T1", count=1, limit=4000)
        for event in "AB":
            self.settle("0.0000", f"DEMO-{event}-T1")
        with self.assertRaisesRegex(ValueError, "Daily loss limit"):
            self.approve(waiting["id"])
        self.now += 86400
        self.assertEqual(self.desk.dispatch("paperStatus", {})["blocked"], "")
        self.ticket("DEMO-D-T1", count=1, limit=4000)

    def test_bad_requests_reach_neither_kalshi_nor_the_ledger(self):
        for change in ({"side": "sell"}, {"count": 0}, {"count": 1.0}, {"count": True}, {"limit": 10000},
                       {"limit": 0}, {"reason": " "}, {"strategy": "x" * 61}, {"chance": 10001},
                       {"optIn": 1}, {"ticker": "../orders"}, {"price": 1}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.ticket(**change)
        for action, payload in (("paperApprove", {"id": 2, "approved": 1, "optIn": True}),
                                ("paperApprove", {"id": 2, "optIn": True}), ("paperStop", {"stopped": 1}),
                                ("paperReject", {"id": True}), ("paperStatus", {"x": 1})):
            with self.subTest(action=action), self.assertRaises(ValueError):
                self.desk.dispatch(action, payload)
        self.assertEqual(self.calls, [])

    def test_records_survive_a_restart_and_reveal_edits(self):
        order = self.ticket(chance=6000)
        before = self.approve(order["id"])["cash"]
        backup = self.desk.dispatch("paperBackup", {})
        self.desk.close()
        self.desk = self.open()
        self.assertEqual(self.desk.dispatch("paperStatus", {})["cash"], before)
        self.desk.close()
        db = sqlite3.connect(self.desk.path)
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute("UPDATE events SET body='{}'")
        trigger = db.execute("SELECT sql FROM sqlite_master WHERE name='lock_events_UPDATE'").fetchone()[0]
        db.execute("DROP TRIGGER lock_events_UPDATE")
        db.execute("UPDATE events SET body=replace(body,'\"count\":10','\"count\":11') WHERE kind='fill'")
        db.execute(trigger)
        db.commit()
        db.close()
        with self.assertRaisesRegex(ValueError, "did not pass"):
            self.open().dispatch("paperStatus", {})
        copy = sqlite3.connect(self.home / "backups" / backup["name"])
        self.assertEqual(kp._replay(copy)[0].cash, before)
        copy.close()

    def test_clock_moving_backwards_is_refused(self):
        order = self.ticket()
        self.now -= 60
        with self.assertRaisesRegex(ValueError, "clock"):
            self.desk.dispatch("paperReject", {"id": order["id"]})

    @unittest.skipUnless(shutil.which("node"), "Node is not installed")
    def test_costs_match_the_browser_calculator(self):
        cases = []
        for count, multiplier, levels in ((1, 100, [["0.5000", "9.00"]]), (7, 100, [["0.6050", "2.33"], ["0.4111", "50.00"]]),
                                          (250, 50, [["0.9700", "1.01"], ["0.9000", "100.00"], ["0.1000", "900.00"]])):
            mine = kp.charge([[10000 - kalshi._price(p), round(float(s) * 100)] for p, s in levels], count, multiplier)
            cases.append((mine["paid"] / 1e6, count, multiplier, [[kalshi._price(p), s] for p, s in levels]))
        script = ("const C=require('./web/contract_math.js');for(const [paid,count,multiplier,no] of "
                  + json.dumps(cases) + "){const m={ticker:'X',bid:1,ask:9999,primary:'r',received:'2030-01-01T00:00:00Z',"
                  "close:'2030-01-02T00:00:00Z'};const r=C.evaluate(m,{ticker:'X',yes:[[1,'1.00']],no,received:m.received},"
                  "{side:'yes',count,yes:50,error:1,multiplier},Date.parse(m.received));"
                  "if(r.loss!==paid)throw Error(JSON.stringify([r,paid]))}")
        subprocess.run(["node", "-e", script], cwd=ROOT, check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
