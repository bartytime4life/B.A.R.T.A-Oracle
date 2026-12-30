"""Synthetic weather only. No workstation services or provider calls."""
from contextlib import closing
from datetime import timedelta
from email.utils import format_datetime
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch,Mock

import field55 as f
import forecast55 as model
import sources55 as src
import station58 as station
from test_forward55 import fake,AT


class Timing(unittest.TestCase):
    def test_backoff_only_transient_gateway(self):
        with patch.object(src,"build_opener") as builder, patch.object(src.time,"sleep") as wait:
            request=builder.return_value.open
            request.side_effect=src.HTTPError("test",503,"busy",{},None)
            with self.assertRaises(src.HTTPError):
                src.read(src.BULLETINS["forecast"])
            self.assertEqual([c.args[0] for c in wait.call_args_list],[1,2])
            self.assertEqual(request.call_count,3)
            request.reset_mock()
            request.side_effect=src.HTTPError("test",503,"busy",{"Retry-After":"3600"},None)
            with self.assertRaises(src.HTTPError):
                src.read(src.BULLETINS["forecast"])
            self.assertEqual(request.call_count,1)

    def test_dates_and_rounding(self):
        end=AT+timedelta(hours=2)
        self.assertEqual(station.retry_after(format_datetime(end,usegmt=True),AT),end)
        self.assertEqual(station.retry_after("7200",AT),end)
        self.assertIsNone(station.retry_after(None,AT))
        self.assertEqual(station.rounded(AT+timedelta(microseconds=1)),AT+timedelta(seconds=1))
        self.assertEqual(station.rounded(AT),AT)

    def test_volume_estimate_requires_history(self):
        def row(n):
            return {"stamp":f.stamp(AT+timedelta(days=n)),"results":{"forecast":"recorded"}}
        self.assertFalse(station.describe(AT,[row(0)],None,1000)["annualProjection"])
        info=station.describe(AT+timedelta(days=8),[row(0),row(8)],None,8000)
        self.assertEqual(info["longGaps"],1)
        self.assertEqual(info["annualProjection"],{"1":365250,"5":1826250,"10":3652500})

    def test_energy_context_does_not_change_predictors(self):
        s=model.release()
        self.assertFalse(s["energy"]["predictor"])
        self.assertEqual(len(s["energy"]["rows"]),3)
        self.assertAlmostEqual(s["energy"]["rows"][-1][1]-s["energy"]["rows"][-2][1],-.069)
        self.assertAlmostEqual(s["energy"]["rows"][-1][2]-s["energy"]["rows"][-2][2],-.229)
        self.assertEqual([r["n"] for r in s["cpi"]],[72,95])


@unittest.skipUnless(sys.platform=="linux","Linux station")
class Station(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name)

    def run_once(self,clock=AT,provider=fake):
        return f.collect(self.home,provider,lambda:clock,weather_only=True)

    def test_per_feed_delay_survives_restart(self):
        def limited(url):
            if url==src.BULLETINS["forecast"]:
                error = src.HTTPError("test",429,"busy",{"Retry-After":"3600"},None)
                self.addCleanup(error.close)
                raise error
            return fake(url)
        self.run_once(provider=limited)
        check=Mock(side_effect=fake)
        self.assertEqual(self.run_once(AT+timedelta(seconds=899),check),{})
        check.assert_not_called()
        self.assertEqual(set(self.run_once(AT+timedelta(seconds=900),check)),{"hourly","climate"})
        data=f.report(self.home,AT+timedelta(seconds=900))
        self.assertIn("45m 00s",station.summary(data))
        self.assertIsNone(data["station"]["feeds"]["forecast"]["success"])
        self.assertIn("forecast",self.run_once(AT+timedelta(hours=1)))
        self.assertEqual(f.audit(self.home)["locks"],1)

    def test_rejected_hourly_reading_records_which_check_failed(self):
        def reading(**change):
            t=dict(unitCode="wmoUnit:degC",value=4.4,qualityControl="V")
            props=dict(stationId="KNYC",timestamp="2027-01-05T14:51:00+00:00",temperature=t)
            for key,value in change.items():
                (t if key in t else props)[key]=value
            return json.dumps(dict(properties=props)).encode()
        cases=[(reading(value=None,qualityControl="Z"),"The reading has no temperature"),
               (reading(qualityControl="Z"),"The agency's quality code is not accepted"),
               (reading(unitCode="wmoUnit:degF"),"The temperature unit is not Celsius"),
               (reading(value=True),"The temperature is not a plausible number"),
               (reading(value=60),"The temperature is not a plausible number"),
               (reading(stationId="KJFK"),"The reading is from another station"),
               (reading(timestamp="2027-01-05T14:51:00"),"The reading has no time zone"),
               (reading(timestamp="private words"),"The reply did not pass its checks"),
               (reading(timestamp="2027-01-06T14:51:00+00:00"),"The time given is in the future"),
               (b"private words","The reply is unreadable or a field is missing"),
               (b"{}","The reply is unreadable or a field is missing")]
        for raw,reason in cases:
            with self.subTest(reason=reason), TemporaryDirectory() as folder:
                def provider(url):
                    return raw if url==src.BULLETINS["hourly"] else fake(url)
                result=f.collect(Path(folder),provider,lambda:AT,weather_only=True)
                self.assertEqual(result,{"forecast":"recorded","climate":"rejected","hourly":"rejected"})
                data=f.report(Path(folder),AT)
                self.assertEqual(data["runs"][-1]["reasons"]["hourly"],reason)
                self.assertNotIn("private words",json.dumps(data))
                self.assertEqual(data["station"]["feeds"]["hourly"]["reason"],reason)
                self.assertIsNone(data["station"]["feeds"]["forecast"]["reason"])
                self.assertIn("Hourly rejected at the last check. "+reason+".",station.summary(data))
                self.assertEqual(f.audit(Path(folder))["locks"],1)

    def test_reason_clears_after_a_good_reading_and_old_runs_have_none(self):
        body=json.dumps(dict(properties=dict(stationId="KNYC",timestamp="2027-01-05T14:51:00+00:00",
                        temperature=dict(unitCode="wmoUnit:degC",value=4.4,qualityControl="V")))).encode()
        self.run_once(provider=lambda url:b"bad")
        self.run_once(AT+timedelta(minutes=30),lambda url:body if url==src.BULLETINS["hourly"] else fake(url))
        feeds=f.report(self.home,AT+timedelta(minutes=30))["station"]["feeds"]
        self.assertEqual((feeds["hourly"]["result"],feeds["hourly"]["reason"]),("recorded",None))
        old=dict(stamp=AT.isoformat(),results={"hourly":"rejected"})
        self.assertIsNone(station.describe(AT,[old],None,0)["feeds"]["hourly"]["reason"])

    def test_failed_attempt_does_not_reset_success(self):
        self.run_once()
        then=AT+timedelta(hours=2)
        self.run_once(then,Mock(side_effect=TimeoutError()))
        details=f.report(self.home,then)["station"]
        self.assertEqual(details["longGaps"],1)
        self.assertEqual(details["feeds"]["forecast"]["success"],AT.isoformat())
        self.assertEqual(details["feeds"]["forecast"]["last"],then.isoformat())
        self.assertEqual(f.audit(self.home)["locks"],1)

    def test_double_start_and_confirmed_restart(self):
        with patch("field55.subprocess.run",return_value=Mock(returncode=0,stdout=b"active")) as runner:
            with self.assertRaises(ValueError):
                f.scheduler(self.home,"restart")
            with self.assertRaises(ValueError):
                f.api(self.home,{"mode":"restart","confirm":"enable-public-timer"})
            runner.assert_not_called()
            result=f.api(self.home,{"mode":"restart","confirm":"restart-public-timer"})
            self.assertEqual(result["timer"],"active")
            self.assertIn("try-restart",runner.call_args_list[0].args[0])
            self.assertEqual(f.scheduler(self.home,"enable",True),"active")
            args=runner.call_args_list[2].args[0]
            self.assertIn("--weather-only",args)
            self.assertIn("--on-calendar=*-*-* *:10,40:00",args)
            self.assertNotIn("--notify",args)

    def test_no_partial_backup_publication(self):
        self.run_once()
        folder=f.directory(self.home)
        with patch("field55.os.link",side_effect=OSError("interrupted")),self.assertRaises(OSError):
            f.backup(self.home)
        self.assertFalse(list(folder.glob("receipt-*")))
        self.assertFalse(list(folder.glob(".copy-*")))
        self.assertEqual(f.audit(self.home)["locks"],1)

    def test_verified_checkpoint_and_recovery(self):
        self.run_once()
        with self.assertRaises(ValueError):
            f.api(self.home,{"mode":"checkpoint","confirm":"yes"})
        before=f.audit(self.home)
        check=f.api(self.home,{"mode":"checkpoint","confirm":"checkpoint-public-journal"})
        path=next(f.directory(self.home).glob("receipt-*.sqlite3"))
        self.assertEqual(path.stat().st_mode&0o777,0o600)
        self.assertEqual(before["entries"],check["entries"])
        self.assertEqual(f.verify_copy(self.home),(before["entries"],0))
        dest=self.home/"test"
        f.restore(path,dest,check["digest"])
        self.assertEqual(before,f.audit(dest))
        with self.assertRaises(ValueError):
            f.restore(path,dest,check["digest"])
        with self.assertRaises(ValueError):
            f.restore(path,self.home/"bad","0"*64)
        with self.assertRaises(FileNotFoundError):
            f.restore(path.with_name("absent"),self.home/"missing",check["digest"])

    def test_reject_bad_schema_and_low_capacity(self):
        with patch("field55.shutil.disk_usage",return_value=Mock(free=12)),self.assertRaises(ValueError):
            self.run_once()
        self.run_once()
        with closing(sqlite3.connect(f.directory(self.home)/"public.sqlite3")) as db, db:
            db.execute("PRAGMA user_version=900")
        with self.assertRaisesRegex(ValueError,"Unsupported research schema"):
            f.audit(self.home)

    def test_mismatched_copy_and_storage_warning(self):
        self.run_once()
        foreign=self.home/"different"
        f.collect(foreign,Mock(side_effect=TimeoutError()),lambda:AT,weather_only=True)
        name,_=f.backup(foreign)
        (f.directory(foreign)/name).rename(f.directory(self.home)/name)
        with self.assertRaises(ValueError):
            f.verify_copy(self.home)
        with patch("field55.shutil.disk_usage",return_value=Mock(free=100)):
            self.assertIn("128 MiB",f.report(self.home,AT)["operations"]["alerts"][-1])

    def test_read_only_summary(self):
        self.run_once()
        before=f.audit(self.home)
        with patch("field55.now",return_value=AT),patch("field55.scheduler",return_value="off"),patch("field55.ops.sync_state",return_value="unknown"):
            snap=f.snapshot(self.home)
            self.assertIsNone(snap["nextTick"])
            self.assertIn("ABSTAIN",station.summary(snap))
        self.assertEqual(before,f.audit(self.home))

@unittest.skipUnless(sys.platform=="linux","Linux station")
class Update(unittest.TestCase):
    def test_changed_revision_and_busy_ledger_prevent_update(self):
        from scripts import station_update as u
        from storage import exclusive_ledger
        base="a"*40
        target="b"*40
        def git(*args):
            return {"remote":next(iter(u.ORIGINS)),"branch":"main","status":"","rev-parse":
                    target if args[-1]=="FETCH_HEAD" else base}.get(args[0],"")
        with TemporaryDirectory() as t, patch.object(u,"git",side_effect=git) as commands, \
                patch.object(u,"ledger_home",return_value=Path(t)), patch.object(f,"scheduler",return_value="off"):
            with self.assertRaises(ValueError):
                u.update("c"*40)
            with exclusive_ledger(Path(t)),self.assertRaises(ValueError):
                u.update(target)
            self.assertFalse(any(c.args[0]=="merge" for c in commands.call_args_list))

    def test_interrupted_fetch_never_applies(self):
        from scripts import station_update as u
        with patch.object(u,"git",side_effect=[next(iter(u.ORIGINS)),"main","","a"*40,TimeoutError()]) as calls:
            with self.assertRaises(TimeoutError):
                u.update("b"*40)
            self.assertEqual(calls.call_args.args[0],"fetch")
