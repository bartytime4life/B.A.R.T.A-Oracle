"""The proposed plan: sizes from fixed rules, every limit kept, and one approval per order."""
import ast
from itertools import product
from pathlib import Path
import unittest

import baseline
import planner
import stock_paper as sp
from test_stock_forecasts import ForecastCase, reply
from test_stock_paper import SETUP

QUOTES = {"us": {"bid": 9_990, "ask": 10_000, "halted": False}, "world": {"bid": 4_995, "ask": 5_000, "halted": False},
          "bonds": {"bid": 7_995, "ask": 8_000, "halted": False}}
FALLS = sp.POLICY["falls"]


def view(fund, tilt, day="2027-01-04", number=1):
    return {"id": number, "fund": fund, "tilt": tilt, "day": day}


class RuleTests(unittest.TestCase):
    def plan(self, rows=(), held=None, cash=1_000_000, quotes=QUOTES, blocked="", **changes):
        return planner.propose({**SETUP, "maxLossPct": 60, **changes}, sp.POLICY, quotes, held or {}, cash,
                               list(rows), "2027-01-04", blocked)

    def test_no_forecast_means_the_plain_mix(self):
        plan = self.plan()
        self.assertEqual([(r["plain"], r["target"], r["tilt"]) for r in plan["lines"]], [(42, 42, 0), (18, 18, 0), (34, 34, 0)])
        self.assertFalse(plan["tilted"])
        self.assertEqual(self.plan([view("us", 0)])["orders"], plan["orders"])

    def test_a_forecast_moves_the_target_and_the_weakest_fund_gives_way(self):
        rows = {r["fund"]: r["target"] for r in self.plan([view("us", 8), view("bonds", -3)])["lines"]}
        self.assertEqual(rows, {"us": 50, "world": 18, "bonds": 26})

    def test_a_view_on_one_fund_does_not_empty_another(self):
        rows = {r["fund"]: r["target"] for r in self.plan([view("us", 10)])["lines"]}
        self.assertEqual(rows, {"us": 52, "world": 18, "bonds": 24})

    def test_only_the_newest_recent_view_counts(self):
        old = view("us", 8, "2026-12-27")
        self.assertFalse(self.plan([old])["tilted"])
        self.assertFalse(self.plan([view("us", 0), view("us", 8, "2026-12-31")])["tilted"])
        self.assertTrue(self.plan([view("us", 8, "2026-12-28")])["tilted"])

    def test_every_plan_keeps_every_limit(self):
        for goal, loss, reserve, tilts, held in product(
                baseline.GOAL, (5, 25, 60), (1, 40, 90), ((10, 10, 10), (-10, 10, 0), (10, -10, -10)),
                ({}, {"us": [60, 0]}, {"us": [10, 0], "world": [100, 0], "bonds": [20, 0]})):
            with self.subTest(goal=goal, loss=loss, reserve=reserve, tilts=tilts, held=held):
                worth = sum(n * QUOTES[f]["bid"] for f, (n, _) in held.items())
                cash = 1_000_000 - worth
                plan = self.plan([view(f, t) for f, t in zip(FALLS, tilts)], held, cash, goal=goal, maxLossPct=loss, reservePct=reserve)
                target = {r["fund"]: r["target"] for r in plan["lines"]}
                self.assertTrue(all(t >= 0 for t in target.values()))
                self.assertLessEqual(sum(target.values()), 100 - reserve - baseline.SPARE)
                self.assertLessEqual(sum(t * FALLS[f] for f, t in target.items()), loss * 100)
                buys = [o for o in plan["orders"] if o["side"] == "buy"]
                self.assertTrue(all(o["shares"] * o["limit"] <= 250_000 for o in buys))
                if buys:
                    self.assertGreaterEqual(cash - sum(o["shares"] * o["limit"] for o in buys), 10_000 * reserve)
                    risk = sum(n * QUOTES[f]["bid"] * FALLS[f] for f, (n, _) in held.items())
                    self.assertLessEqual(risk + sum(o["shares"] * o["limit"] * FALLS[o["fund"]] for o in buys), 1_000_000 * loss)
                for o in plan["orders"]:
                    if o["side"] == "sell":
                        self.assertLessEqual(o["shares"], held[o["fund"]][0])

    def test_sales_come_first_and_small_changes_are_skipped(self):
        plan = self.plan(held={"us": [90, 0]}, cash=100_900)
        self.assertEqual((plan["orders"][0]["side"], plan["orders"][0]["limit"]), ("sell", 9_940))
        self.assertGreater(plan["cost"], 0)
        close = self.plan(held={"us": [42, 0], "world": [36, 0], "bonds": [42, 0]}, cash=64_810)
        self.assertEqual((close["orders"], close["notes"]), ([], []))

    def test_a_loss_limit_leaves_only_sales_and_a_halt_is_left_alone(self):
        plan = self.plan(held={"us": [90, 0]}, cash=100_900, blocked="Weekly loss limit reached.")
        self.assertEqual({o["side"] for o in plan["orders"]}, {"sell"})
        self.assertIn("Weekly loss limit reached.", plan["notes"])
        halted = {**QUOTES, "us": {**QUOTES["us"], "halted": True}}
        self.assertNotIn("us", {o["fund"] for o in self.plan(quotes=halted)["orders"]})

    def test_the_planner_cannot_write_or_approve(self):
        tree = ast.parse(Path(planner.__file__).read_text(encoding="utf-8"))
        found = {n.module if isinstance(n, ast.ImportFrom) else n.names[0].name
                 for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))}
        self.assertEqual(found, {"__future__", "datetime", "baseline", "holdings"})


class PlanTests(ForecastCase):
    def plan(self):
        return self.desk.dispatch("managedPlan", {})["plan"]

    def write(self, plan):
        return self.desk.dispatch("managedPlanOrders", {"plan": plan["id"]})["waiting"]

    def test_from_forecast_to_separate_approvals(self):
        self.answer = reply(probability=90)
        self.forecast()
        plan = self.plan()
        self.assertEqual((self.status()["waiting"], plan["lines"][0]["tilt"]), ([], 10))
        waiting = self.write(plan)
        self.assertEqual(len(waiting), len(plan["orders"]))
        us = next(o for o in waiting if o["fund"] == "us")
        self.assertEqual(us["plan"]["forecast"], plan["lines"][0]["forecast"])
        self.assertIn("AI forecast +10", us["reason"])
        s = self.approve(us)
        self.assertEqual((len(s["positions"]), len(s["waiting"])), (1, len(waiting) - 1))
        with self.assertRaises(ValueError):
            self.desk.dispatch("managedApprove", {"id": [o["id"] for o in s["waiting"]], "approved": True})

    def test_the_cost_shown_is_what_the_account_loses(self):
        plan = self.plan()
        for o in self.write(plan):
            self.approve(o)
        self.assertEqual(1_000_000 - self.status()["equity"], plan["cost"])

    def test_repeated_plans_reach_the_target_and_then_stop(self):
        for _ in range(6):
            plan = self.plan()
            if not plan["orders"]:
                break
            for o in self.write(plan):
                self.approve(o)
            self.assertTrue(all(o["state"] == "filled" for o in self.status()["history"]))
        self.assertEqual((plan["orders"], plan["notes"]), ([], []))
        self.assertTrue(all(abs(r["now"] - r["target"]) < planner.SMALL for r in plan["lines"]))

    def test_a_plan_cannot_be_reused_changed_or_kept(self):
        plan = self.plan()
        for bad in ("", None, "0" * 16, [plan["id"]]):
            with self.assertRaisesRegex(ValueError, "out of date"):
                self.desk.dispatch("managedPlanOrders", {"plan": bad})
        self.now += sp.PLAN_AGE + 1
        with self.assertRaisesRegex(ValueError, "out of date"):
            self.write(plan)
        plan = self.plan()
        self.write(plan)
        with self.assertRaisesRegex(ValueError, "out of date"):
            self.write(plan)
        with self.assertRaisesRegex(ValueError, "waiting orders first"):
            self.plan()

    def test_stop_and_start_over_end_a_plan(self):
        plan = self.plan()
        self.desk.dispatch("managedStop", {"stopped": True})
        for act in (self.plan, lambda: self.write(plan)):
            with self.assertRaisesRegex(ValueError, "stopped"):
                act()
        self.now += 1
        self.start(restart=True)
        with self.assertRaisesRegex(ValueError, "out of date"):
            self.write(plan)

    def test_the_ledger_checks_a_plan_again(self):
        plan = self.plan()
        self.desk._plan["orders"][0]["shares"] = 90
        with self.assertRaisesRegex(ValueError, "25%"):
            self.write(plan)
        self.assertEqual(self.status()["waiting"], [])
