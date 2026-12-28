"""Public, pinned fixtures and synthetic clocks. No remote calls or private ledger."""
from copy import deepcopy
import json
import math
import os
from statistics import fmean
import unittest
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import council
import cpi_lab
import event_lab as lab
from event_sources import bulletin


class EventStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = lab.release()

    def test_clocks_populations_and_corrections(self):
        self.assertEqual(self.data["verdict"], "ABSTAIN")
        self.assertFalse(self.data["tradeEligible"])
        cpi, nyc = self.data["cpi"], self.data["nyc"]
        self.assertEqual((nyc["eligible"], len(nyc["excluded"])), (724, 5))
        self.assertEqual(nyc["audit"], dict(raw=19,fitted=16,improved=10,worse=7))
        self.assertAlmostEqual(nyc["mae"], 2.806, places=3)
        self.assertEqual((len(cpi["recent"]), sum(r[-1] is None for r in cpi["recent"])), (24, 2))
        for panel, size, hits, minimum in ((cpi, 95, 33, 60), (nyc, 361, 215, 180)):
            self.assertEqual(len(panel["rows"]), size)
            self.assertEqual(panel["total"]["hits"], hits)
            self.assertEqual(sum(g["n"] for g in panel["splits"].values()), size)
            for row in panel["rows"]:
                self.assertLess(max(row["last"], row["issue"]), row["cutoff"])
                self.assertLess(row["cutoff"], row["published"])
                self.assertLess(row["published"], "2016")
                self.assertGreaterEqual(row["n"], minimum)
                self.assertEqual(row["y"], int(row["actual"] > (2 if panel is cpi else 60)))
        for row, old in zip(cpi["rows"], cpi_lab.release()["rows"], strict=True):
            self.assertEqual((row["day"], row["rolling"], row["expanding"]),
                             (old["month"], old["year"], old["expanding"]))

    def test_independent_losses_and_screen(self):
        for family, best, expected in (("cpi", "expanding", .21708), ("nyc", "seasonal", .028341)):
            panel = self.data[family]
            scores = panel["total"]["scores"]
            for key, result in scores.items():
                p = [r[key] if r["y"] else 1-r[key] for r in panel["rows"]]
                self.assertAlmostEqual(fmean((1-v)**2 for v in p), result["brier"])
                self.assertAlmostEqual(-fmean(map(math.log, p)), result["log"])
                self.assertEqual(sum(b["n"] for b in result["bins"]), len(p))
                self.assertEqual(result["brierBest"], best)
            self.assertAlmostEqual(scores["logistic"]["brier"], expected, places=6)
            self.assertEqual(scores["logistic"]["screen"], "Retest only")
            self.assertEqual(scores["blend"]["screen"], "Reject" if family=="cpi" else "Retest only")

    def test_gradient_and_future_invariance(self):
        # Two symmetric points have intercept 0 and slope b = 2*(1-sigmoid(b)).
        points = [dict(x=[-1],y=0), dict(x=[1],y=1)]
        p = lab.logistic(points, [1])
        self.assertAlmostEqual(math.log(p/(1-p)), 2*(1-p), places=9)
        rows = self.data["nyc"]["rows"]
        target, past = rows[200], rows[:200]
        expected = lab.compare(past, target, "nyc")
        late = dict(rows[0], published=target["cutoff"])
        changed = dict(target, y=1-target["y"], actual=-1)
        self.assertEqual(expected, lab.compare(past+[late]+rows[200:], changed, "nyc"))
        with self.assertRaises(ValueError):
            lab.compare(past[:179], target, "nyc")

    def test_report_order_missing_forecast_and_late_values(self):
        entry = ["2015-01-02","2015-01-01T23:00:00Z",[["2015-01-01T22:00:00Z",61,False]],
                 [["2015-01-03T06:00:00Z",60,False],["2015-01-03T07:00:00Z",62,True]]]
        row, reason = lab.weather_pair(entry)
        self.assertIsNone(reason)
        self.assertEqual((row["actual"],row["y"],row["corrected"]), (60,0,True))
        for index, replacement in ((2, []),(3, []),(3,[["2015-01-04T06:00:00Z",60,False]]),
                (2,[["2015-01-01T23:00:00Z",61,False]]),(2,[["invalid",61,False]]),
                (2,[["2015-01-01T22:00:00Z",True,False]]),(3,entry[3][::-1]),
                (3,[entry[3][0],["2015-01-03T06:00:00Z",62,True]])):
            test = deepcopy(entry)
            test[index] = replacement
            self.assertIsNone(lab.weather_pair(test)[0])

    def test_station_record_flag_and_incomplete_cli(self):
        try:
            ZoneInfo("America/New_York")
        except ZoneInfoNotFoundError:
            self.skipTest("Source reconstruction needs an installed IANA database")
        message = ("CDUS41 KOKX 030635 CCA\nCLINYC\n135 AM EST SAT JAN 3 2015\n"
                   "CENTRAL PARK NY CLIMATE SUMMARY FOR JANUARY 2 2015\n"
                   "TEMPERATURE (F)\n YESTERDAY\n MAXIMUM 62R 100 PM")
        self.assertEqual(bulletin(message), ("2015-01-02","CLINYC",["2015-01-03T06:35:00Z",62,True]))
        for term, value in (("CENTRAL PARK","OTHER"), ("62R","MM"), ("030635","030655"),
                            ("YESTERDAY","VALID TODAY"), ("JANUARY 2","JANUARY 1")):
            self.assertIsNone(bulletin(message.replace(term,value)))

    def test_no_fitted_fed_and_distinct_implementation(self):
        fed = self.data["fed"]
        self.assertNotIn("total", fed)
        self.assertEqual(len(fed["decisions"]), 40)
        self.assertTrue(all(lab.valid_time(d[1]) for d in fed["decisions"]))
        self.assertEqual(fed["decisions"][0][1], "2012-01-25T17:30:00Z")
        self.assertEqual(fed["decisions"][1][1], "2012-03-13T18:15:00Z")
        self.assertEqual(fed["decisions"][31][2:], ["2015-12-17",25,50,"raise"])
        self.assertEqual([r[0] for r in fed["decisions"][32:] if r[-1]=="raise"],
                         ["2026-09-16","2026-12-09"])
        self.assertEqual(sum(r[-1] is not None for r in fed["indicators"]),27)

    def test_pin_failure(self):
        with patch.dict(lab.PINS, weather="0"*64):
            with self.assertRaises(ValueError):
                lab.release()

    @patch("council.HTTPConnection")
    def test_local_model_off_by_default_and_no_custom_payload(self, http):
        with patch.dict(os.environ, ORACLE_LOCAL_QWEN="0"), self.assertRaises(ValueError):
            council.event_review({"family":"cpi"})
        with patch.dict(os.environ, ORACLE_LOCAL_QWEN="1"), self.assertRaises(ValueError):
            council.event_review({"family":"nyc","prompt":"extra"})
        http.assert_not_called()

    @patch("council.HTTPConnection")
    def test_remote_model_and_numeric_output_denied(self, http):
        def response(content):
            return Mock(status=200, read=Mock(return_value=json.dumps(content).encode()))
        conn = http.return_value
        info = dict(details=dict(format="gguf",family="qwen3"))
        conn.getresponse.side_effect = [response(dict(info,remote_model="other")),response(info),
            response(dict(model=council.MODEL,done=True,response='{"question":"validation","p":1}'))]
        with patch.dict(os.environ, ORACLE_LOCAL_QWEN="1"), patch("event_lab.release",return_value=self.data):
            for i in range(2):
                with self.assertRaises(ValueError):
                    council.event_review({"family":"fed"})
        http.assert_called_with("127.0.0.1",11434,timeout=45)
        self.assertEqual([r.args[1] for r in conn.request.call_args_list],["/api/show","/api/show","/api/generate"])
