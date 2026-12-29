"""Strategy results and the paper test, on made-up orders."""
import unittest
import unittest.mock

import kalshi_paper as kp
import kalshi_score as score
import test_kalshi_paper as paper

START = kp.START
LOCK = {"strategy": "Demo", "rules": "Fixed", "proof": score.PROOF, "seq": 0, "time": 0}


def order(number, won, price=.5, count=10, event=None, **changes):
    paid = round(price * count * 1_000_000)
    payout = count * 1_000_000 if won else 0
    return {"id": number, "strategy": "Demo", "state": "settled", "filled": count, "paid": paid, "fees": 0,
            "payout": payout, "net": payout - paid, "settledSeq": number,
            "market": {"event": event or f"E{number}"}, **changes}


def judge(rows, lock=LOCK, tries=1):
    return score.scoreboard(rows, {"demo": lock}, tries, START)[0]["test"]


class ScoreTests(unittest.TestCase):
    def test_a_clear_edge_passes_and_a_fair_coin_does_not(self):
        self.assertEqual(judge([order(i, i % 5 < 3) for i in range(1, 201)])["state"], "passed")
        self.assertEqual(judge([order(i, i % 2) for i in range(1, 201)])["state"], "unproven")
        self.assertEqual(judge([order(i, i % 5 < 3) for i in range(1, 200)])["state"], "collecting")

    def test_range_matches_a_hand_calculation(self):
        # 120 wins of $5 and 80 losses of $5: mean $1, fair spread $5, so 1.95996 x 5 / sqrt(200).
        # The sample spread is smaller (4.91), so the fair one applies.
        test = judge([order(i, i % 5 < 3) for i in range(1, 201)])
        self.assertEqual(test["mean"], 1_000_000)
        self.assertAlmostEqual(test["low"], 1_000_000 - 692_951, delta=2)

    def test_a_perfect_run_on_near_certain_contracts_is_not_proof(self):
        test = judge([order(i, True, price=.99) for i in range(1, 201)])
        self.assertGreater(test["mean"], 0)
        self.assertEqual(test["state"], "unproven")

    def test_orders_on_one_event_are_one_result(self):
        rows = [order(i, i % 5 < 3, event=f"E{i % 50}") for i in range(1, 201)]
        self.assertEqual((judge(rows)["events"], judge(rows)["state"]), (50, "collecting"))
        rows.append(order(201, True, event="E1", state="filled"))
        self.assertEqual(judge(rows)["events"], 49)

    def test_more_tries_make_it_harder(self):
        rows = [order(i, i % 25 < 15) for i in range(1, 201)]
        self.assertGreater(judge(rows)["low"], judge(rows, tries=20)["low"])
        self.assertEqual((judge(rows)["state"], judge(rows, tries=20)["state"]), ("passed", "unproven"))

    def test_only_orders_after_the_lock_count(self):
        rows = [order(i, i % 5 < 3) for i in range(1, 201)]
        self.assertEqual(judge(rows, {**LOCK, "seq": 150})["events"], 50)

    def test_a_large_drop_fails_even_after_recovery(self):
        rows = [order(1, False, count=1700), order(2, False, count=1700)]
        self.assertEqual((judge(rows)["state"], judge(rows)["drop"]), ("failed", 1_700_000_000))
        rows += [order(i, True, count=1000) for i in range(3, 300)]
        self.assertEqual(judge(rows)["state"], "failed")

    def test_drop_follows_settlement_order_not_order_number(self):
        nets = {1: -400, 2: -400, 3: 400, 4: -400, 5: -400}
        rows = [order(i, True, net=net * 1_000_000, settledSeq=seq)
                for (i, net), seq in zip(nets.items(), (11, 12, 15, 13, 14))]
        self.assertEqual((judge(rows)["drop"], judge(rows)["state"]), (1_600_000_000, "failed"))
        together = [order(1, True, net=-9, settledSeq=7), order(2, True, net=9, settledSeq=7)]
        self.assertEqual(judge(together)["drop"], 0)

    def test_totals_keep_losses_and_unfilled_orders(self):
        rows = [order(1, True, price=.4, fees=200_000), order(2, False, price=.6), order(3, False, state="rejected"),
                {**order(4, False, state="expired"), "strategy": " DEMO "}]
        board = score.scoreboard(rows, {}, 0, START)
        self.assertEqual(len(board), 1)
        row = board[0]
        self.assertEqual((row["written"], row["won"], row["net"], row["test"]), (4, 1, 0, None))
        self.assertEqual((row["counts"]["rejected"], row["counts"]["expired"]), (1, 1))
        self.assertEqual((row["implied"], row["actual"]), (490_000, 500_000))


class RulesLedgerTests(unittest.TestCase):
    # Borrow the synthetic exchange without running that class's tests twice.
    for _name in ("setUp", "open", "row", "reply", "ticket", "approve", "settle"):
        locals()[_name] = getattr(paper.PaperOrderTests, _name)

    def lock(self, **changes):
        return self.desk.dispatch("paperRules", {"strategy": "Demo", "rules": "Buy below 45 cents", **changes})

    def test_locked_rules_are_saved_and_the_count_restarts(self):
        self.approve(self.ticket("DEMO-A-T1", strategy="Demo")["id"])
        self.settle("1.0000", "DEMO-A-T1")
        self.assertEqual(self.lock()["scoreboard"][0]["test"]["events"], 0)
        self.approve(self.ticket("DEMO-B-T1", strategy="demo")["id"])
        row = self.settle("0.0000", "DEMO-B-T1")["scoreboard"][0]
        self.assertEqual(row["test"]["drop"], 4_168_000)
        self.assertEqual((row["counts"]["settled"], row["test"]["events"], row["net"]),
                         (2, 1, 10_000_000 - 2 * 4_168_000))
        with unittest.mock.patch.dict(score.PROOF, events=300):
            self.desk.close()
            self.desk = self.open()
            row = self.desk.dispatch("paperStatus", {})["scoreboard"][0]
            self.assertEqual((row["test"]["proof"]["events"], row["test"]["tries"]), (200, 1))
            row = self.lock()["scoreboard"][0]
            self.assertEqual((row["test"]["proof"]["events"], row["test"]["tries"], row["test"]["events"]), (300, 2, 0))

    def test_bad_rules_are_refused(self):
        for change in ({"rules": " "}, {"rules": "x" * 2001}, {"strategy": ""}, {"proof": {}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.lock(**change)
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
