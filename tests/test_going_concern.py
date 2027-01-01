import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import going_concern as gc

ROOT = Path(gc.__file__).resolve().parent
WARNS = "These losses raise substantial doubt about our ability to continue as a going concern."


class GoingConcernTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = gc.release()

    def test_document_states_the_result(self):
        found, text = self.result, (ROOT/"docs/GOING-CONCERN.md").read_text("utf-8")
        self.assertEqual((found["linked"], found["warned"], found["blank"], sum(found["dropped"].values())), (1341, 616, 191, 105))
        self.assertEqual(found["review"], dict(flagged=60, right=60, quiet=40, missed=2))
        for name, label in (("training", "Training"), ("test", "2014 test")):
            c = found["counts"][name]
            self.assertIn(f"| {label} | {c['n']} | {c['positive']} | {c['warned']} | {c['warnedPositive']} |", text)
        self.assertIn(f"Another {found['counts']['unknown']['n']} test companies", text)
        result = found["result"]
        for value in [v for s in result["scores"].values() for v in s.values()]+[result["worst"]]:
            self.assertIn(f"{value:.5f}".lstrip("0"), text)
        for gap, low, high in result["gaps"].values():
            self.assertIn(f"by {-gap:.5f}".replace("0.", "."), text)
            self.assertIn(f"−{-low:.5f} to +{high:.5f}".replace("0.", "."), text)
        self.assertEqual((result["passed"], found["verdict"], found["tradeEligible"]), (False, "ABSTAIN", False))

    def test_wording(self):
        self.assertEqual(gc.warnings("We lost money. "+WARNS), [WARNS])
        for quiet in ("We may not find money, which could raise substantial doubt about our status as a going concern.",
                      "There is no longer substantial doubt about our ability to continue as a going concern.",
                      "Management evaluates whether there is substantial doubt about a going concern.",
                      "There is substantial doubt about the patent. We are a going concern."):
            with self.subTest(quiet=quiet):
                self.assertEqual(gc.warnings(quiet), [])

    def test_only_an_earlier_single_report_counts(self):
        early = ["10-K", "2013-03-01", "2012-12-31", "2013-03-01T10:00:00.000Z", "a", "x.htm"]
        same_year = ["10-K", "2014-03-01", "2013-12-31", "2014-03-01T10:00:00.000Z", "b", "y.htm"]
        self.assertEqual(gc.annual([early, same_year], 2012, "2013-05-01 09:00:00.0"), early)
        self.assertIsNone(gc.annual([early], 2012, "2013-03-01 09:00:00.0"))
        self.assertIsNone(gc.annual([early, early], 2012, "2013-05-01 09:00:00.0"))
        self.assertIsNone(gc.annual([["10-K/A", *early[1:]]], 2012, "2013-05-01 09:00:00.0"))

    def test_link_reads_the_prior_year_and_checks_its_date(self):
        signal = dict(cik=7, acc="s", accepted="2013-05-01 09:00:00.0")
        listed = [["10-K", "2013-03-01", "2012-12-31", "2013-03-01T10:00:00.000Z", "a", "x.htm"]]
        with tempfile.TemporaryDirectory() as folder, patch.object(gc, "signals", return_value=[signal]):
            lists = Path(folder)/"lists"
            lists.mkdir()
            (lists/"7.json").write_text(json.dumps(listed), "utf-8")
            (Path(folder)/"7_2013.json").write_text(json.dumps(dict(section_7="December 31, 2012 "+WARNS)), "utf-8")
            self.assertEqual(gc.link(folder, lists), ([], {"no report in the collection": 1}))
            path = Path(folder)/"7_2012.json"
            path.write_text(json.dumps(dict(section_7="December 31, 2011. "+WARNS)), "utf-8")
            self.assertEqual(gc.link(folder, lists), ([], {"the text does not show that year end": 1}))
            path.write_text(json.dumps(dict(section_7="December 31, 2012. "+WARNS)), "utf-8")
            self.assertEqual(gc.link(folder, lists)[0][0][:6], ["s", 7, 2012, "a", "2013-03-01", 1])

    def test_changed_evidence_stops(self):
        for name in ("PIN", "PROTOCOL"):
            with self.subTest(name=name), patch.object(gc, name, "0"*64), self.assertRaises(ValueError):
                gc.release()


if __name__ == "__main__":
    unittest.main()
