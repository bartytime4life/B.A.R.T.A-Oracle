"""The study's rules, checked on invented companies only."""
import copy
import json
import math
from pathlib import Path
import random
import tempfile
import unittest
from unittest import mock
import zipfile

import investment_study as study

HEAD = ("adsh", "cik", "sic", "countryba", "form", "period", "accepted")
NUM = ("adsh", "tag", "version", "ddate", "qtrs", "uom", "segments", "coreg", "value")


def filing(cik, year, sales, capital=(10, 10), worn=10, assets=(1000, 1000), sic=3500, accepted=None, month="12-31", **more):
    """Invented 10-K for one fiscal year. Pairs are this year and last year, in millions."""
    end = f"{year}-{month}"
    before = study.shift(end, -1)
    raw = study.defaultdict(set)
    for tag, values in (("Revenues", sales), ("PaymentsToAcquirePropertyPlantAndEquipment", capital),
                        ("Depreciation", (worn,)), ("Assets", assets)):
        for day, value in zip((end, before), values):
            if value is not None:
                raw[tag, day].add(value * 1e6)
    return dict(dict(acc=f"{cik:010d}-{year % 100:02d}-000001", cik=cik, sic=sic, us=True, end=end,
                     accepted=accepted or f"{year + 1}-03-01 16:00:00.0", raw=raw), **more)


def world(effect, count=700, seed=7):
    """Invented companies whose next-year growth follows spending by the given strength."""
    rng, docs = random.Random(seed), []
    for cik in range(1, count + 1):
        sales, spent = 100.0, 10.0
        for year in range(2010, 2015):
            fresh = rng.choice((2.0, 10.0, 30.0))
            grown = sales * math.exp(effect * (spent - 14) / 14 + rng.gauss(0, .05))
            docs.append(filing(cik, year, (grown, sales), (fresh, spent), sic=2000 + 100 * (cik % 30)))
            sales, spent = grown, fresh
    return docs


class RowTests(unittest.TestCase):
    def only(self, *docs):
        return study.panel(list(docs))

    def test_formulas_use_one_filing(self):
        row = self.only(filing(1, 2012, (120, 100), (30, 10), 20, (1000, 500)))[0]
        self.assertAlmostEqual(row["growth"], math.log(1.2))
        self.assertAlmostEqual(row["intensity"], 1.5)
        self.assertAlmostEqual(row["change"], .03 - .02)

    def test_missing_is_never_zero(self):
        for doc, key in ((filing(1, 2012, (120, 100), worn=0), "intensity"),
                         (filing(1, 2012, (120, 100), capital=(None, 10)), "intensity"),
                         (filing(1, 2012, (120, 100), capital=(-1, 10)), "intensity"),
                         (filing(1, 2012, (120, 100), assets=(1000, 0)), "change"),
                         (filing(1, 2012, (120, 100), capital=(10, None)), "change")):
            self.assertIsNone(self.only(doc)[0][key])

    def test_entry_rules(self):
        self.assertEqual(self.only(filing(1, 2012, (120, 9)), filing(2, 2012, (120, 100), sic=6021),
                                   filing(3, 2012, (120, 100), us=False), filing(4, 2012, (120, None)),
                                   filing(5, 2012, (120, 100), sic=None)), [])

    def test_tags_need_every_year_and_conflicts_are_not_replaced(self):
        doc = filing(1, 2012, (120, None))
        doc["raw"]["SalesRevenueNet", "2012-12-31"].add(80e6)
        doc["raw"]["SalesRevenueNet", "2011-12-31"].add(70e6)
        self.assertAlmostEqual(self.only(doc)[0]["growth"], math.log(8 / 7))
        doc["raw"]["Revenues", "2011-12-31"].update((100e6, 101e6))
        self.assertEqual(self.only(doc), [])

    def test_outcome_comes_from_the_first_next_filing(self):
        start = filing(1, 2012, (120, 100))
        after = filing(1, 2013, (150, 125))
        late = filing(1, 2013, (900, 125), accepted="2015-03-01 16:00:00.0", acc="0000000001-15-000009")
        row = self.only(late, after, start)[0]
        self.assertAlmostEqual(row["outcome"], math.log(150 / 125))
        self.assertEqual(row["known"], after["accepted"])

    def test_reasons_for_missing_outcomes(self):
        start = filing(1, 2012, (120, 100))
        for more, reason in (([], 0), ([filing(1, 2013, (150, 125), month="06-30")], 1),
                             ([filing(1, 2013, (150, None))], 2),
                             ([filing(1, 2013, (150, 125), accepted="2013-01-01 09:00:00.0")], 0)):
            row = self.only(start, *more)[0]
            self.assertEqual((row["outcome"], row["missing"]), (None, study.MISSING[reason]))
        self.assertEqual(self.only(start, filing(1, 2013, (0, 125)))[0]["outcome"], -1.0)

    def test_leap_year_ends(self):
        self.assertEqual(study.shift("2011-02-28", 1), "2012-02-29")
        self.assertEqual(study.shift("2012-02-29", 1), "2013-02-28")

    def test_sealed_filing_is_refused(self):
        with self.assertRaisesRegex(ValueError, "Sealed"):
            self.only(filing(1, 2014, (120, 100), accepted="2016-01-01 00:00:00.0"))


class TimingTests(unittest.TestCase):
    def test_future_data_cannot_change_earlier_forecasts(self):
        docs = world(.3)

        def forecasts(items):
            rows = study.panel(items)
            train = [r for r in rows if r["accepted"] < study.SPLIT and r["outcome"] is not None
                     and r["known"] < study.SPLIT]
            model = study.fit(train, "intensity")
            return {r["acc"]: study.predict(model, r, "intensity") for r in rows if r["accepted"] < "2015"}

        changed = copy.deepcopy(docs)
        for doc in changed:
            if doc["accepted"] >= "2015":
                for values in doc["raw"].values():
                    values.clear()
                    values.add(5e9)
        # A late second 10-K for a training year, with restated sales, must not replace the first.
        changed.append(filing(1, 2011, (9000, 100), accepted="2014-06-01 09:00:00.0", acc="0000000001-14-000077"))
        before = forecasts(docs)
        self.assertGreater(len(before), 2000)
        self.assertEqual(before, forecasts(changed))
        self.assertEqual(before, forecasts([d for d in docs if d["accepted"] < "2015"]))

    def test_training_needs_an_outcome_known_before_2014(self):
        docs = world(0, 400)
        late = [dict(d, accepted="2014-02-01 09:00:00.0") if d["end"] == "2012-12-31" else d for d in docs]
        base, moved = (study.study(study.panel(x), "intensity") for x in (docs, late))
        self.assertEqual((base["train"], moved["train"]), (800, 400))


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(study, "DRAWS", 400))

    def test_planted_effect_passes_but_stays_abstain(self):
        result = study.report(world(.3), {1, 2})
        first = result["studies"][0]
        self.assertEqual((first["verdict"], first["decision"], result["state"]), ("passed", "ABSTAIN", "exploratory"))
        self.assertEqual((result["comparisons"], result["tradeEligible"]), (8, False))
        self.assertEqual(first["overlap"]["named"], 2)
        self.assertEqual(first["overlap"]["archive"], first["scored"])

    def test_no_effect_fails(self):
        first = study.report(world(0))["studies"][0]
        self.assertEqual((first["verdict"], first["decision"]), ("failed", "ABSTAIN"))
        self.assertFalse(first["checks"]["beatsAll"])

    def test_small_sample_is_not_scored(self):
        first = study.report(world(.3, 40))["studies"][0]
        self.assertEqual(first["verdict"], "insufficient data")
        self.assertNotIn("errors", first)

    def test_vanished_companies_are_counted_and_can_undo_a_pass(self):
        docs = world(.3)
        heavy = {d["cik"] for d in docs if d["end"] == "2013-12-31"
                 and d["raw"]["PaymentsToAcquirePropertyPlantAndEquipment", d["end"]] == {30e6}}
        docs = [d for d in docs if not (d["end"] == "2014-12-31" and d["cik"] in heavy)]
        first = study.report(docs)["studies"][0]
        self.assertEqual(first["missing"][study.MISSING[0]], len(heavy))
        self.assertEqual(first["eligible"], first["scored"] + len(heavy))
        self.assertTrue(first["checks"]["beatsAll"])
        self.assertFalse(first["checks"]["survivesMissing"])
        self.assertEqual(first["verdict"], "failed")

    def test_bounds_hold_for_every_possible_outcome(self):
        guess = dict(none=0.0, last=.4, median=.1, groups=.2, signal=-.3)
        row = {"outcome": .2}
        limits = study.bounds([(row, guess)], [(None, guess)])
        for step in range(-20, 21):
            error = study.errors([(row, guess), ({"outcome": step / 20}, guess)])
            for name in study.OTHERS:
                gain = error[name] - error["signal"]
                self.assertLessEqual(limits["hurt"][name], gain + 1e-12)
                self.assertGreaterEqual(limits["help"][name], gain - 1e-12)

    def test_intervals_repeat_exactly(self):
        rows = study.panel(world(.3, 300))
        self.assertEqual(study.study(rows, "change"), study.study(rows, "change"))


class FileTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def package(self, name, subs=(), nums=(), columns=NUM):
        with zipfile.ZipFile(self.folder / name, "w") as archive:
            for file, header, rows in (("sub.txt", HEAD, subs), ("num.txt", columns, nums)):
                archive.writestr(file, "".join("\t".join(r) + "\n" for r in (header, *rows)))
        return self.folder / name

    def test_reader_keeps_only_allowed_facts(self):
        sub = ("a-1", "7", "3500", "US", "10-K", "20121231", "2013-03-01 16:00:00.0")
        good = ("a-1", "Revenues", "us-gaap/2012", "20121231", "4", "USD", "", "", "120000000.0000")
        bad = [good[:i] + (v,) + good[i + 1:] for i, v in ((2, "a-1"), (4, "1"), (5, "EUR"), (6, "Parts"), (7, "Sub"), (8, ""))]
        path = self.package("2013q1.zip", [sub, ("a-2", *sub[1:4], "10-K/A", *sub[5:]),
                                           ("a-3", *sub[1:6], "2016-01-04 09:00:00.0")], [good, *bad])
        found = study.read_package(path)
        self.assertEqual([d["acc"] for d in found], ["a-1"])
        self.assertEqual(dict(found[0]["raw"]), {("Revenues", "2012-12-31"): {120e6}})
        old = [c for c in NUM if c != "segments"]
        path = self.package("2013q2.zip", [sub], [good[:6] + good[7:]], old)
        self.assertEqual(len(study.read_package(path)[0]["raw"]), 1)

    def test_reader_refuses_other_years_and_layouts(self):
        with self.assertRaisesRegex(ValueError, "2009 to 2015"):
            study.read_package(self.package("2016q1.zip"))
        with self.assertRaisesRegex(ValueError, "layout"):
            study.read_package(self.package("2013q1.zip", columns=NUM[:5]))

    def test_receipt_can_be_retried_after_an_incomplete_download(self):
        with self.assertRaisesRegex(ValueError, "28 packages"):
            study.main([str(self.folder), "--receipt"])
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_run_needs_a_matching_receipt(self):
        for name in study.PACKAGES:
            self.package(name)
        with self.assertRaisesRegex(ValueError, "receipt first"):
            study.main([str(self.folder), "--run"])
        study.main([str(self.folder), "--receipt"])
        with mock.patch("builtins.print"):
            study.main([str(self.folder), "--run"])
        result = json.loads((self.folder / "result.json").read_text())
        self.assertEqual({s["verdict"] for s in result["studies"]}, {"insufficient data"})
        with self.assertRaises(FileExistsError):
            study.main([str(self.folder), "--run"])
        self.package("2015q4.zip", [("a-1", "7", "3500", "US", "8-K", "", "")])
        with self.assertRaisesRegex(ValueError, "changed after"):
            study.main([str(self.folder), "--run"])

    def test_folder_stays_out_of_the_repository(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            study.main([str(study.ROOT / "data"), "--receipt"])

    def test_fetch_hides_the_contact_and_stops_on_failure(self):
        contact = "Invented Person research@example.invalid"
        download = mock.Mock(side_effect=OSError(contact))
        with self.assertRaises(ValueError) as caught:
            study.fetch(self.folder, contact, download)
        self.assertNotIn("example", str(caught.exception))
        self.assertEqual(download.call_count, 1)
        with self.assertRaisesRegex(ValueError, "not a ZIP"):
            study.fetch(self.folder, contact, lambda *a, **k: b"<html>")
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_protocol_is_frozen(self):
        study.frozen()
        with mock.patch.object(study, "DESIGN", "0" * 64), self.assertRaisesRegex(ValueError, "protocol"):
            study.main([str(self.folder), "--receipt"])

    def test_committed_evidence_names_companies(self):
        found = study.named()
        self.assertGreater(len(found), 2900)
        # One company from each table or index that has no "cik" label.
        self.assertLessEqual({4904, 700764, 1531477, 1497246, 94784}, found)


class ResultTests(unittest.TestCase):
    """The published totals from the one real run on 28 December 2026."""

    def test_summary_is_pinned(self):
        saved = json.loads((study.ROOT / "evidence/investment.json").read_text())
        self.assertEqual((saved["protocol"], saved["result"]["protocol"]), (study.DESIGN, study.DESIGN))
        self.assertEqual(sorted(saved["files"]), sorted(study.PACKAGES))
        receipt = study.canonical(dict(protocol=study.DESIGN, files=saved["files"])) + "\n"
        self.assertEqual(study.digest(receipt.encode()), saved["receiptSha256"])
        self.assertEqual(saved["result"]["receipt"], saved["receiptSha256"])
        result = study.canonical(saved["result"]) + "\n"
        self.assertEqual(study.digest(result.encode()), saved["resultSha256"])
        self.assertEqual(saved["resultSha256"], "df03fa4747a8e7874cd57a8477175b79bbad856c69b9a4dee7eba5841d0c1bdc")

    def test_both_signals_failed_and_the_guide_says_so(self):
        result = json.loads((study.ROOT / "evidence/investment.json").read_text())["result"]
        guide = (study.ROOT / "docs/INVESTMENT.md").read_text("utf-8")
        self.assertFalse(result["tradeEligible"])
        self.assertIn("**ABSTAIN**", guide)
        for item in result["studies"]:
            self.assertEqual((item["verdict"], item["decision"]), ("failed", "ABSTAIN"))
            self.assertLess(item["intervals"]["groups"][0], 0)
            for name, value in item["errors"].items():
                self.assertIn(f"{value:.5f}", guide, name)
            for name, (low, high) in item["intervals"].items():
                gain = item["errors"][name] - item["errors"]["signal"]
                self.assertIn(f"{gain:.5f}", guide)
                self.assertIn(f"({low:.5f} to {high:.5f})".replace("-", "−"), guide)
            for case in ("badly", "well"):
                gain = item["bounds"][case]["groups"] - item["bounds"][case]["signal"]
                self.assertIn(f"{gain:.5f}".replace("-", "−"), guide)
            for case in ("hurt", "help"):
                self.assertIn(f"{item['bounds'][case]['groups']:.5f}".replace("-", "−"), guide)
            for count in (item["train"], item["scored"], item["eligible"]):
                self.assertIn(f"{count:,}", guide)


if __name__ == "__main__":
    unittest.main()
