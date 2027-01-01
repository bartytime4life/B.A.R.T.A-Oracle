import json
from pathlib import Path
import unittest

import macro

ROOT = Path(macro.__file__).resolve().parent


class RecoveredCpiTests(unittest.TestCase):
    def test_each_fits_the_next_archived_release_and_stays_out_of_the_archive(self):
        archive = macro.release()["cpi"]
        rows = json.loads((ROOT/"evidence/cpi-recovered.json").read_text("utf-8"))["rows"]
        missing, month = [], archive[0][0]
        while month < archive[-1][0]:
            missing += [] if month in {r[0] for r in archive} else [month]
            month = macro.shift(month, 1)
        self.assertEqual([r[0] for r in rows], missing)
        for month, _, _, headline, core, *_ in rows:
            with self.subTest(month=month):
                later = next(r for r in archive if r[0] > month)
                column = next(i for i in range(7) if macro.shift(later[0], i-6) == month)
                # January's release brings new seasonal factors, which moved core inflation for December 1996.
                shown = 2 if month == "1996-12" else core
                self.assertEqual((later[3][column], later[4][column]), (headline, shown))


if __name__ == "__main__":
    unittest.main()
