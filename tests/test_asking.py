"""Ask Oracle. The words, the answers, and that asking changes nothing."""
from datetime import date
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import asking
import arena
from reading import Reading
from ask_phrases import FRESH, LOOSE, PHRASES
import stock_prices as sm
from test_arena import MODEL, World
from test_stock_forecasts import reply
from test_stock_job import JobCase, MONDAY, NEXT

TODAY = date(2027, 1, 12)


class MatchTests(unittest.TestCase):
    def test_known_phrases(self):
        for words in (PHRASES, LOOSE):
            for kind, asked in words.items():
                for text in asked:
                    self.assertEqual(asking.match(text, TODAY)["kind"], None if kind == "none" else kind, text)

    def test_fresh_phrases_never_find_a_wrong_answer(self):
        """23 of these 30 were known when they were written. An "I don't know" is fine, a wrong answer is not."""
        found = [(asking.match(text, TODAY)["kind"], kind) for kind, asked in FRESH.items() for text in asked]
        self.assertEqual([pair for pair in found if pair[0] not in (None, pair[1])], [])
        self.assertGreaterEqual(sum(a == b for a, b in found), 23)

    def test_days(self):
        for text, day in (("on january 4", "2027-01-04"), ("dec 31", "2026-12-31"), ("jan 4 2026", "2026-01-04"), ("2027-01-04", "2027-01-04"),
                          ("february 31", "None"), ("2027-13-01", "None"), ("may i ask", "None")):
            self.assertEqual(str(asking.named_day(text, TODAY)), day, text)

    def test_the_nearest_questions_are_always_named(self):
        found = asking.match("zzz", TODAY)
        self.assertEqual((found["kind"], len(set(found["near"]))), (None, 3))


class AnswerTests(JobCase):
    def setUp(self):
        super().setUp()
        self.world = World()
        clock = patch("arena._now", lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.arena = arena.Arena(self.home, self.world, lambda q, way: json.dumps({"reason": "x", "chance": 60}), lambda: MODEL)
        self.addCleanup(self.arena.close)
        self.needs = SimpleNamespace(look=lambda: {"rows": [], "unknown": [], "next": {"at": sm.stamp(NEXT, (10, 0)), "what": "Weekly work"}},
                                     _weather=lambda now: ([], (sm.stamp(MONDAY, (10, 40)), "Weather check")))
        self.reading = Reading(self.home, None)
        self.addCleanup(self.reading.close)
        self.copies = {"state": "none", "problem": "", "records": []}
        self.ask_it = asking.Asking(SimpleNamespace(market=self.desk, managed=None, arena=self.arena, needs=self.needs, copies=SimpleNamespace(status=lambda: self.copies), reading=self.reading))

    def say(self, question):
        found = self.ask_it.dispatch("askOracle", {"question": question})
        self.assertIsNotNone(found["kind"], question)
        return found["answer"]

    def test_every_question_has_an_answer_on_the_first_day(self):
        for asked in PHRASES.values():
            for text in asked:
                found = self.ask_it.dispatch("askOracle", {"question": text})
                self.assertTrue(found["answer"] and " None" not in found["answer"], found)
        self.assertIn("not written an order", self.say("Why did you want to buy bonds this week?"))
        self.assertIn("None of my forecasts", self.say("How often have you been wrong?"))

    def test_the_answers_match_the_record(self):
        self.answer = reply(probability=90)
        self.job.tick()
        s = self.status()
        o = next(o for o in s["waiting"] if o["fund"] == "bonds")
        line = next(x for x in s["plans"][o["plan"]["saved"]]["lines"] if x["fund"] == "bonds")
        text = self.say("Why did you want to buy bonds this week?")
        self.assertIn(f"to buy {o['shares']:,} shares of the bond fund", text)
        self.assertIn(f"the target was {line['target']}%", text)
        self.assertIn(f"asked for {line['tilt']:+d} points" if line["tilt"] else "The AI asked for no change", text)
        self.assertIn(f"{len(s['waiting'])} orders wait for your answer", self.say("What are you waiting for?"))
        self.assertIn("a 90% chance", self.say("What do you think about bonds?"))
        self.assertIn("0 of 52 separate periods", self.say("How is the AI's test going?"))
        self.assertIn("I don’t give advice", self.say("Should I buy this?"))
        self.assertIn("No week was missed", self.say("Did you miss a week?"))
        self.approve_all()
        s = self.status()
        self.assertIn(asking.cash(s["equity"]), self.say("How much is my account worth?"))
        for p in s["positions"]:
            self.assertIn(f"{p['shares']:,} share", self.say("What do I own?"))
        gap = s["compare"]["rows"]["account"]["end"] - s["compare"]["rows"]["index"]["end"]
        self.assertIn("level with" if abs(gap) < 100 else asking.cash(abs(gap)), self.say("Am I doing better than the index fund?"))

    def test_a_past_day_opens_the_time_machine(self):
        self.at(NEXT)
        found = self.ask_it.dispatch("askOracle", {"question": "What did you know on January 4?"})
        self.assertEqual(found["link"]["day"], "2027-01-04")
        self.assertIsNone(self.ask_it.dispatch("askOracle", {"question": "What did you know on 2030-01-04?"})["link"])

    def test_weather_and_copies(self):
        self.assertIn("January 4, 2027 at 10:40 AM New York time", self.say("Are the weather checks running?"))
        self.assertIn("no second copy", self.say("Are my records backed up?"))
        self.copies = {"state": "ok", "problem": "", "records": [{"at": self.now, "name": "main ledger"}, {"at": None, "name": "practice arena"}]}
        self.assertRegex(self.say("Are my records backed up?"), "Not fully.*practice arena")
        self.copies = {"state": "ok", "problem": "", "records": [{"at": self.now}]}
        self.assertTrue(self.say("Are my records backed up?").startswith("Yes"))

    def test_asking_changes_nothing_and_asks_no_ai(self):
        self.job.tick()
        before = self.desk.path.read_bytes()
        with patch("analyst._call", side_effect=AssertionError("The AI must not be asked")):
            for asked in PHRASES.values():
                for text in asked:
                    self.ask_it.dispatch("askOracle", {"question": text})
        self.assertEqual((self.desk.path.read_bytes(), self.arena.path.exists()), (before, False))

    def test_articles_by_subject_and_month(self):
        keep = self.reading.store.keep
        for source, title, day in (("fed-news", "December decision", date(2026, 12, 9)), ("fed-speeches", "A speech on banks", date(2027, 1, 4)), ("eia", "Demo Widgets Inc. and gas", date(2026, 12, 20))):
            at = sm.stamp(day, (12, 0))
            with patch("reading._now", lambda at=at: at):
                keep(source, f"https://example.com/{title[:3]}", at, title, "", "Public domain", None, [["p", ["Invented words"]]], {"companies": [], "topics": []})
        ask = lambda text: self.ask_it.dispatch("askOracle", {"question": text})
        for text, titles in (("What did I read about Demo Widgets?", ["Demo Widgets Inc. and gas"]), ("What did the Fed say in December?", ["December decision"]), ("what did the fed say last month", ["December decision"]),
                             ("What did the Fed say about banks?", ["A speech on banks"]), ("Any articles in January?", ["A speech on banks"]), ("What did the Fed say on January 4, 2027?", ["A speech on banks"]), ("What did the Fed say on January 3, 2027?", []), ("News about Walmart", []), ("Show my articles", ["A speech on banks", "Demo Widgets Inc. and gas", "December decision"])):
            with self.subTest(text):
                found = ask(text)
                self.assertEqual([a["title"] for a in found["articles"]], titles)
                self.assertEqual(set(found["articles"][0]) if titles else set(), {"id", "title", "published", "received", "source", "link"} if titles else set())
        self.assertIn("It knows only articles it has loaded", ask("News about Walmart")["answer"])
        self.assertNotIn("Invented words", json.dumps(ask("Show my articles")))  # Titles, dates and links only

    def test_months(self):
        today = date(2027, 1, 4)
        for text, first in (("in december", date(2026, 12, 1)), ("last month", date(2026, 12, 1)), ("in may 2025", date(2025, 5, 1)), ("this month", date(2027, 1, 1)), ("may I ask", None), ("nothing", None), ("marching", None)):
            with self.subTest(text):
                found = asking.named_month(text, today)
                self.assertEqual(found and found[0], first)
        self.assertEqual(asking.named_month("in december", today)[1], date(2027, 1, 1))

    def test_bad_requests(self):
        for payload in ({}, {"question": ""}, {"question": 5}, {"question": "x" * 301}, {"question": "x", "y": 1}):
            with self.assertRaises(ValueError):
                self.ask_it.dispatch("askOracle", payload)


del JobCase  # Its own tests run elsewhere.

if __name__ == "__main__":
    unittest.main()
