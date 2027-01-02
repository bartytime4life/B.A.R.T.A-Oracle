"""Invented station inputs, temporary private directories, and no external activity."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock
from zoneinfo import ZoneInfoNotFoundError

import council
import field55 as f
import forecast55 as m
import sources55 as s

AT = datetime(2027,1,5,15,10,tzinfo=timezone.utc)
PFM = """FOUS51 KOKX 051227
PFMOKX
727 AM EST TUE JAN 5 2027
NYZ072-052100-
CENTRAL PARK-NEW YORK NY
40.78N  73.97W
DATE             TUE 01/05/27            WED 01/06/27            THU 01/07/27
EST 3HRLY     04 07 10 13 16 19 22 01 04 07 10 13 16 19 22 01 04 07 10 13 16 19
MAX/MIN                      42          32          59          37          53
"""
CLI = """CDUS41 KOKX 070635
CLINYC
135 AM EST THU JAN 7 2027
CENTRAL PARK NY CLIMATE SUMMARY FOR JANUARY 6 2027
TEMPERATURE (F)
 YESTERDAY
 MAXIMUM         61R  242 AM
"""


def fake(url):
    if url==s.BULLETINS["forecast"]:
        return PFM.encode()
    if url==s.BULLETINS["climate"]:
        return CLI.encode()
    raise TimeoutError()


class Models(unittest.TestCase):
    def test_design_and_cpi_increment(self):
        study=m.release()
        self.assertEqual([g["n"] for g in study["cpi"]],[72,95])
        self.assertEqual(len(study["policy"]),24)
        self.assertFalse(study["tradeEligible"])
        self.assertEqual(len(study["disagreements"]),17)
        self.assertEqual(sum(r["fixed"] for r in study["disagreements"]),10)
        self.assertEqual(set(r["high"] for r in study["disagreements"]),{59,60})
        for g in study["cpi"]:
            self.assertTrue(all(r["source"]<r["cutoff"]<"2016" for r in g["rows"]))
            a,b=g["scores"]["core"]["delta"]["ci"]
            self.assertLess(a,0)
            self.assertGreater(b,0)
        with patch.object(m,"PROTOCOL","00"), self.assertRaises(ValueError):
            m.predict("2027-01-06",59)

    def test_coherent_extremes_and_stability(self):
        for temp in [-40,32,49,70,125]:
            record=m.predict("2027-01-06",temp)
            self.assertEqual(record["parameters"]["n"],724)
            for method in m.METHODS:
                probs=[e["probabilities"][method] for e in record["estimates"]]
                self.assertEqual(probs,sorted(probs,reverse=True))
        self.assertFalse(m.evaluate([],["x"],"x")["scores"])
        rows=[dict(day=str(AT.date()+timedelta(days=i)),y=int(i>=30),x=0) for i in range(60)]
        result=m.evaluate(rows,["x"],"x")["scores"]["x"]
        self.assertEqual(result["brier"],.5)
        self.assertTrue(result["degraded"])
        self.assertAlmostEqual(result["ece"],.5)
        self.assertLess(result["effective"],60)
        with self.assertRaises(ValueError):
            m.evaluate(rows+[rows[0]],["x"],"x")

    def test_local_review_never_accepts_custom_prompts(self):
        with patch.dict("os.environ",ORACLE_LOCAL_QWEN="1"), patch.object(council,"_select",return_value="next") as select:
            with self.assertRaises(ValueError):
                council.forward_review({"custom":"outside menu"})
            selection=council.forward_review({})
            self.assertEqual(selection["key"],"next")
            self.assertEqual(set(select.call_args.args[0]), {"classification","verdict","fixes","changedCalls","coreDeltas"})

    def test_effective_rate_and_conditions_remain_context(self):
        sample = b'<th id="col1" class="colhead">2026<br>Dec<br>10</th>Release date: sample<tr>Federal funds (effective)<td headers="id col1">&nbsp;3.12&nbsp;</td></tr>'
        data=s.economic("effective",sample)
        self.assertEqual((data["day"],data["value"],data["issued"]), ("2026-12-10",3.12,None))
        raw=b"date,FCI-G Index (baseline)\n2026-09-30,-0.21"
        obs=s.observation("conditions","sample",raw,"2026-12-01T00:00:00Z")
        self.assertEqual((obs["grade"],obs["value"]),("context",-.21))
        with self.assertRaises(ValueError):
            s.economic("conditions",raw.replace(b"-0.21",b"NaN"))

    def test_retry_bounded(self):
        with patch.object(s,"build_opener") as builder, patch.object(s.time,"sleep"):
            builder.return_value.open.side_effect=TimeoutError()
            with self.assertRaises(TimeoutError):
                s.read(s.BULLETINS["forecast"])
            self.assertEqual(builder.return_value.open.call_count,2)
        with patch.object(s,"build_opener") as builder:
            builder.return_value.open.side_effect=s.HTTPError("test",429,"later",{},None)
            with self.assertRaises(s.HTTPError):
                s.read(s.BULLETINS["forecast"])
            builder.return_value.open.assert_called_once()


@unittest.skipUnless(sys.platform=="linux","Linux collection")
class Collection(unittest.TestCase):
    def setUp(self):
        try:
            s.eastern()
        except ZoneInfoNotFoundError:
            self.skipTest("Missing time zone data")
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name)

    def collect(self,at=AT,provider=fake):
        return f.collect(self.home,provider,lambda:at)

    def test_disconnected_malformed_and_wrong_station(self):
        self.assertEqual(self.collect()["curve"],"unavailable")
        for key,val in (("NYZ072","NYZ073"),("01/06/27","01/09/27"),("051227","051247"),("59","MM")):
            with self.assertRaises(ValueError):
                s.pfm(PFM.replace(key,val))
        results=self.collect(AT+timedelta(hours=1),lambda _:b"bad format")
        self.assertEqual(results["climate"],"rejected")
        with self.assertRaises(s.Partial):
            s.nws("climate",CLI.replace("JANUARY 6","JANUARY 7").replace("YESTERDAY","VALID TODAY AS OF").encode())
        self.assertEqual(len(f.report(self.home,AT+timedelta(hours=2))["rows"]),1)

    def test_immediate_duplicate_and_lock_exclusion(self):
        self.collect()
        self.assertEqual(self.collect(),{})
        with f.guard(f.directory(self.home)), self.assertRaises(ValueError):
            self.collect()
        with self.assertRaises(ValueError):
            self.collect(AT-timedelta(minutes=1))
        later=AT+timedelta(minutes=30)
        self.collect(later,lambda _:PFM.replace("59","64").encode())
        report=f.report(self.home,later)
        self.assertEqual(len(report["rows"]),1)
        self.assertEqual(report["rows"][0]["high"],59)
        self.assertEqual(report["observations"][-1]["revision"],"new edition")
        self.assertEqual(report["comparisons"]["morning"]["60"]["n"],0)

    def test_chronological_outcome_dispute_and_recovery(self):
        self.collect()
        night=datetime(2027,1,7,4,45,tzinfo=timezone.utc)
        partial = (CLI.replace("070635","062135").replace("135 AM EST THU JAN 7","435 PM EST WED JAN 6")
                   .replace("YESTERDAY","VALID TODAY AS OF"))
        for i in range(5):
            self.collect(night+timedelta(minutes=30*i),lambda _:partial.encode())
        self.assertEqual(f.report(self.home,night+timedelta(hours=2))["rows"][0]["status"],"awaiting evidence")
        at=night+timedelta(minutes=150)
        self.collect(at)
        report=f.report(self.home,at)
        self.assertEqual(report["rows"][0]["status"],"resolved")
        self.assertIn("Overnight maximum",report["rows"][0]["conditions"])
        self.assertEqual(report["comparisons"]["morning"]["60"]["n"],1)
        self.assertEqual(report["comparisons"]["afternoon"]["60"]["n"],0)
        later=at+timedelta(minutes=30)
        self.collect(later,lambda _:CLI.replace("61R","60").encode())
        disputed=f.report(self.home,later)
        self.assertEqual(disputed["rows"][0]["status"],"disputed")
        self.assertEqual(disputed["comparisons"]["morning"]["60"]["n"],0)
        name,h=f.backup(self.home)
        path=f.directory(self.home)/name
        dest=self.home/"new"
        with self.assertRaises(ValueError):
            f.restore(path,dest,"0"*64)
        f.restore(path,dest,h)
        self.assertEqual(disputed["head"],f.report(dest,later)["head"])
        self.assertEqual(f.audit(dest)["outcomes"],2)
        with self.assertRaises(ValueError):
            f.restore(path,dest,h)

    def test_no_coverage_no_score_and_expiry(self):
        self.collect()
        at=datetime(2027,1,7,6,45,tzinfo=timezone.utc)
        self.collect(at)
        self.assertEqual(f.report(self.home,at)["rows"][0]["status"],"disputed")
        self.home=self.home/"alternate"
        self.collect()
        later=at+timedelta(days=4)
        self.collect(later,lambda _:b"missing")
        self.assertEqual(f.report(self.home,later)["rows"][0]["status"],"void")

    def test_interruption_rollback_and_tamper(self):
        def loss(url):
            if "CLI" in url:
                raise KeyboardInterrupt()
            return fake(url)
        with self.assertRaises(KeyboardInterrupt):
            self.collect(AT,loss)
        self.assertEqual(f.report(self.home,AT)["count"],0)
        self.collect()
        with f.database(f.directory(self.home)/"public.sqlite3",True) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM receipts")
            db.execute("DROP TRIGGER fixed")
            db.execute("UPDATE receipts SET payload='{}' WHERE seq=1")
            db.commit()
        with self.assertRaisesRegex(ValueError,"Receipt mismatch"):
            f.report(self.home,AT)

    def test_dst_and_cutoff_boundaries(self):
        self.assertEqual(s.utc(f.local_time("2027-03-14",18)),"2027-03-14T22:00:00Z")
        self.assertEqual(s.utc(f.local_time("2027-11-07",18)),"2027-11-07T23:00:00Z")
        item=s.observation("forecast",s.BULLETINS["forecast"],PFM.encode(),f.stamp(AT))
        self.assertIsNotNone(f.attempt(item,AT))
        self.assertIsNone(f.attempt(item,datetime(2027,1,5,17,tzinfo=timezone.utc)))
        self.assertIsNone(f.attempt(item,AT+timedelta(hours=5)))
        self.assertIsNone(f.attempt(item,AT-timedelta(minutes=1)))
        with self.assertRaises(ValueError):
            s.observation("forecast","",PFM.encode(),f.stamp(AT-s.DAY))

    def test_terms_address_is_a_label_outside_the_fingerprint(self):
        # The old Treasury address gave 404 on January 1, 2027.
        self.assertEqual(s.TERMS["treasury"],"https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics")
        item=s.observation("forecast",s.BULLETINS["forecast"],PFM.encode(),f.stamp(AT))
        with patch.dict(s.TERMS,nws="https://example.invalid/moved"):
            moved=s.observation("forecast",s.BULLETINS["forecast"],PFM.encode(),f.stamp(AT))
        self.assertEqual(moved["terms"],"https://example.invalid/moved")
        self.assertEqual((moved["fingerprint"],moved["hash"]),(item["fingerprint"],item["hash"]))

    def test_declined_fallback_and_interruption(self):
        with patch("field55.collect") as run, patch("field55.scheduler",return_value="unavailable"):
            with self.assertRaises(ValueError):
                f.watch(self.home)
            run.assert_not_called()
            with self.assertRaises(KeyboardInterrupt):
                f.watch(self.home,True,wait=Mock(side_effect=KeyboardInterrupt()))
            run.assert_called_once_with(self.home,weather_only=True)

    def test_rejected_and_insufficient_evidence_count_only_attempts(self):
        self.collect(AT,lambda _:b"malformed")
        self.collect(AT+timedelta(minutes=30),Mock(side_effect=TimeoutError()))
        report=f.report(self.home,AT+timedelta(hours=1))
        self.assertEqual(report["rows"],[])
        self.assertEqual([e["status"] for e in report["gaps"]],["rejected","insufficient evidence"])

    @patch("field55.subprocess.run")
    def test_scheduler_requires_consent(self,run):
        run.return_value=Mock(stdout=b"active",returncode=0)
        with self.assertRaises(ValueError):
            f.scheduler(self.home,"enable")
        with self.assertRaises(ValueError):
            f.api(self.home,{"mode":"enable","confirm":"wrong"})
        run.assert_not_called()
        self.assertEqual(f.scheduler(self.home,"enable",True),"active")
        self.assertIn("--user",run.call_args_list[0].args[0])
        self.assertIn("collect",run.call_args_list[0].args[0])
        f.scheduler(self.home,"disable")
        self.assertIn("stop",run.call_args_list[2].args[0])
