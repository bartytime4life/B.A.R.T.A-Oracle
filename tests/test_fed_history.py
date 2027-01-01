import json
from pathlib import Path
import unittest
from unittest.mock import patch

import fed_history as fed
import macro

ROOT = Path(fed.__file__).resolve().parent


class FedHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = fed.release()

    def test_document_states_the_result(self):
        found, text = self.result, (ROOT/"docs/FED-HISTORY.md").read_text("utf-8")
        self.assertEqual((found["decisions"], found["rises"], found["cuts"], found["between"], found["silent"],
                          found["forecasts"], found["result"]["rises"]), (176, 31, 23, 7, 30, 86, 11))
        for row in found["result"]["scores"].values():
            for value in row.values():
                self.assertIn(f"{value:.5f}".lstrip("0"), text)
        for metric in found["result"]["against"].values():
            for gap in metric.values():
                for value in gap[1:]:
                    self.assertIn(("−" if value < 0 else "+") + f"{abs(value):.5f}".lstrip("0"), text)
        self.assertEqual((found["result"]["passed"], found["verdict"], found["tradeEligible"]), (False, "ABSTAIN", False))

    def test_forecasts_see_only_the_past(self):
        rows = fed.decisions(json.loads((ROOT/"evidence/fed-history.json").read_bytes()))
        prices = macro.release()["cpi"]
        full = self.result["rows"]
        cut = full[40]["day"]
        later = [dict(r, move=-r["move"] or 1) if r["day"] >= cut else r for r in rows]
        moved = [p if p[1][:10] < cut else [*p[:3], [99]*8, p[4]] for p in prices]
        _, changed = fed.replay(later, moved)
        for before, after in zip(full[:41], changed[:41]):
            self.assertEqual({k: v for k, v in before.items() if k != "y"}, {k: v for k, v in after.items() if k != "y"})
        self.assertTrue(all(r["n"] >= 60 and r["day"] < "2016" for r in full))

    def test_printed_rates_and_tables(self):
        self.assertEqual([fed.points(t) for t in ("5-3/4", "1/4", "2", "1-1/2")], [575, 25, 200, 150])
        for bad in ("5-1/3", "x", ""):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                fed.points(bad)
        page = b"2008 Date Increase Decrease Level (%) December 16 ... 75-100 0-0.25 October 8 ... 50 1.50 Back to top"
        self.assertEqual(fed.table(page), {"2008-12-16": (25, -1), "2008-10-08": (150, -1)})
        with self.assertRaises(ValueError):
            fed.table(page.replace(b"... 50", b"25 50"))

    def test_changed_evidence_stops(self):
        with patch.object(fed, "PIN", "0"*64), self.assertRaises(ValueError):
            fed.release()
        source = json.loads((ROOT/"evidence/fed-history.json").read_bytes())
        source["rows"].reverse()
        with self.assertRaises(ValueError):
            fed.decisions(source)


if __name__ == "__main__":
    unittest.main()
