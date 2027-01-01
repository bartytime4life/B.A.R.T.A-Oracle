from pathlib import Path
import unittest

import exceptions_review as review

ROOT = Path(review.__file__).resolve().parent


def fact(start, end, val, accn, filed="2013-05-01"):
    return dict(start=start, end=end, val=val, accn=accn, filed=filed)


def case(earlier, direct, ytd, *later, radius=1500):
    old, half = ("2012-01-01", "2012-03-31"), ("2012-01-01", "2012-06-30")
    row = dict(first="a", follow="b", earlier=earlier, direct=direct, ytd=ytd, delta=ytd-direct-earlier, radius=radius)
    facts = [fact(*old, earlier, "a"), fact("2012-04-01", "2012-06-30", direct, "b"), fact(*half, ytd, "b"), *later]
    return review.line(row, {"Tag": facts})["kind"]


class ExceptionTests(unittest.TestCase):
    def test_document_states_the_counts(self):
        found, text = review.release(), (ROOT/"docs/EXCEPTIONS.md").read_text("utf-8")
        labels = dict(restated="Restated", recast="Recast", cumulative="Wrong period", scale="Wrong scale",
                      rounding="Rounding", open="Open")
        for kind, label in labels.items():
            line = next(l for l in text.splitlines() if l.startswith(f"| **{label}."))
            self.assertEqual([int(n) for n in line.split("|")[2:4]],
                             [found["counts"][g].get(kind, 0) for g in ("lines", "controls")])
        self.assertEqual([len(found[g]) for g in ("lines", "controls", "debt")], [78, 20, 49])
        self.assertEqual(found["counts"]["debt"], {"open": 44, "agrees": 5})
        self.assertIn("**59 of 78 quarterly gaps and 10 of 20 cash flow gaps", text)

    def test_every_restated_amount_closes_its_gap(self):
        asked, found = review.questions(), review.release()
        for group in ("lines", "controls"):
            for row, result in zip(asked[group], found[group]):
                if result["kind"] == "restated":
                    (_, _, amount), = result["later"]
                    self.assertLessEqual(abs(row["ytd"]-row["direct"]-amount), float(row["radius"]))
                    self.assertNotIn(row["first"], [r[0] for r in result["later"]])

    def test_each_kind(self):
        old = ("2012-01-01", "2012-03-31")
        new = (fact("2012-01-01", "2012-06-30", 900_000, "c"), fact("2012-04-01", "2012-06-30", 500_000, "c"))
        for expected, *args in (
                ("open", 400_000, 500_000, 800_000),
                ("open", 400_000, 500_000, 800_000, fact(*old, 400_000, "c")),
                ("open", 400_000, 500_000, 800_000, fact(*old, 350_000, "c")),
                ("restated", 400_000, 500_000, 800_000, fact(*old, 300_000, "c")),
                ("recast", 300_000, 500_000, 850_000, *new, fact(*old, 400_000, "c")),
                ("cumulative", 400_000, 500_000, 500_000),
                ("rounding", 400_000, 500_000, 902_000),
                ("scale", 400_000_000, 500, 900, fact("2012-01-01", "2012-06-30", 900_000_000, "c"))):
            with self.subTest(expected=expected, args=args):
                self.assertEqual(case(*args), expected)

    def test_debt_needs_the_same_filing_and_amount(self):
        row = dict(acc="a", end="2012-12-31")
        due = dict(val=5, accn="a", end="2012-12-31")
        line = "LongTermDebtCurrent"
        self.assertEqual(review.debt(row, {review.SCHEDULE: [due], line: [due]})["kind"], "agrees")
        for other in (dict(due, val=6), dict(due, accn="b"), dict(due, end="2011-12-31")):
            self.assertEqual(review.debt(row, {review.SCHEDULE: [due], line: [other]})["kind"], "open")
        none = dict(due, val=0)
        self.assertEqual(review.debt(row, {review.SCHEDULE: [none], line: [none]})["kind"], "open")


if __name__ == "__main__":
    unittest.main()
