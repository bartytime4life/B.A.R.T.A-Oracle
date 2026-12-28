"""Offline operational acceptance. Uses generated station dates and mocked local services."""
from datetime import timedelta
import sys
import unittest
from unittest.mock import patch, Mock
from tempfile import TemporaryDirectory
from pathlib import Path

import field55 as field
import forecast55
import operations57 as ops
from test_forward55 import AT, fake


def day(i):
    return str(ops.START+timedelta(days=i))


def record(i, **changes):
    return dict(dict(day=day(i),lead="afternoon",status="resolved",actual=60+i%2),**changes)


class Review(unittest.TestCase):
    def test_disjoint_seasons_and_threshold(self):
        rows = [record(i) for i in range(731)]
        q = ops.qualification(rows[::-1])
        a,b = q["blocks"]
        self.assertEqual((a["n"],b["n"],q["extra"]),(365,365,1))
        self.assertEqual((a["first"],a["last"],b["first"],b["last"]),(day(0),day(364),day(365),day(729)))
        self.assertEqual((a["no"],a["yes"]),(183,182))
        self.assertTrue(a["countReady"] and b["countReady"])
        self.assertEqual(sum(a["seasons"].values()),365)
        self.assertEqual(q["verdict"],"ABSTAIN")

    def test_composition_failure_cannot_be_filled_with_extra_days(self):
        rows = [record(i,actual=60) for i in range(365)]+[record(365,actual=70)]
        a,b = ops.qualification(rows)["blocks"]
        self.assertEqual((a["yes"],b["yes"]),(0,1))
        self.assertFalse(a["countReady"])
        summer_only = [record(i) for i in range(2000) if day(i)[5:7] in ("06","07","08")][:365]
        a = ops.qualification(summer_only)["blocks"][0]
        self.assertEqual(a["n"],365)
        self.assertFalse(a["countReady"])

    def test_excludes_morning_and_disputes(self):
        result=ops.qualification([record(0),record(0,lead="morning"),record(1,status="disputed"),
                                  record(2,status="void"),record(3,status="pending")])
        self.assertEqual((result["blocks"][0]["n"],result["excluded"]),(1,2))
        with self.assertRaises(ValueError):
            ops.qualification([record(0),record(0)])
        with self.assertRaises(ValueError):
            ops.qualification([record(-1)])

    def test_clock_jump_and_sleep(self):
        ops.check_elapsed(AT,AT+timedelta(seconds=4),3.9)
        with self.assertRaises(ValueError):
            ops.check_elapsed(AT,AT-timedelta(seconds=1),1)
        with self.assertRaises(ValueError):
            ops.check_elapsed(AT,AT+timedelta(minutes=15),1)

    def test_clock_probe_and_fixed_alert(self):
        with patch("operations57.subprocess.run") as run:
            run.side_effect=OSError()
            self.assertEqual(ops.sync_state(),"unknown")
            self.assertFalse(ops.notify())
            run.side_effect=None
            run.return_value=Mock(stdout=b"no")
            self.assertEqual(ops.sync_state(),"unsynchronized")
            run.return_value=Mock(stdout=b"yes")
            self.assertEqual(ops.sync_state(),"synchronized")
            self.assertTrue(ops.notify())
            self.assertEqual(run.call_args.args[0][0],"/usr/bin/notify-send")
            self.assertNotIn("shell",run.call_args.kwargs)

    def test_economic_context_is_separate(self):
        study=forecast55.release()
        details=study["details"]
        self.assertIsNone(details["received"])
        self.assertEqual([e[0] for e in details["editions"]],[e[3] for e in study["context"]])
        self.assertEqual([g["n"] for g in study["cpi"]],[72,95])
        self.assertFalse(study["tradeEligible"])


@unittest.skipUnless(sys.platform=="linux","Linux station collector")
class Intake(unittest.TestCase):
    def setUp(self):
        sandbox=TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.home=Path(sandbox.name)

    def test_sleep_gap_never_creates_a_lock(self):
        field.collect(self.home,fake,lambda:AT,weather_only=True)
        until=AT+timedelta(days=2)
        data=field.report(self.home,until)
        self.assertEqual(len(data["rows"]),1)
        self.assertEqual(data["operations"]["missedCount"],3)
        self.assertFalse(any(r["attempted"] for r in data["operations"]["missed"]))
        self.assertEqual(field.audit(self.home)["locks"],1)

    def test_deadline_and_outage(self):
        when=AT.replace(hour=16,minute=31)
        field.collect(self.home,Mock(side_effect=TimeoutError()),lambda:when,weather_only=True)
        data=field.report(self.home,when)
        self.assertTrue(any("closes" in s for s in data["operations"]["alerts"]))
        self.assertTrue(any("feed" in s for s in data["operations"]["alerts"]))
        missed=field.report(self.home,when+timedelta(hours=1))["operations"]["missed"]
        self.assertEqual(len(missed),1)
        self.assertTrue(missed[0]["attempted"])

    def test_known_clock_failure_prevents_request(self):
        with patch("operations57.sync_state",return_value="unsynchronized"):
            fetch=Mock()
            with self.assertRaises(ValueError):
                field.collect(self.home,fetch,weather_only=True)
            fetch.assert_not_called()

    def test_separate_alert_consent(self):
        with patch("field55.scheduler",return_value="active") as start:
            with self.assertRaises(ValueError):
                field.api(self.home,dict(mode="alerts",confirm="enable-public-timer"))
            start.assert_not_called()
            field.api(self.home,dict(mode="alerts",confirm="alerts-public-timer"))
            start.assert_called_once_with(self.home,"enable",approved=True,alerts=True)
