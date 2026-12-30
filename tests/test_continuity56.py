"""Simulated receipts and dates only. Do not contact a feed or user service."""
from datetime import date, timedelta, timezone
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import field55 as f
import sources55 as s
from test_forward55 import AT, CLI, fake

MIN = timedelta(minutes=1)


class Context(unittest.TestCase):
    def test_aligned_h15_with_unavailable_or_bad_optional_cell(self):
        raw = (b'<th id="col1" class="colhead">2026<br>Dec<br>10</th>'
               b'<th id="col2" class="colhead">2026<br>Dec<br>11</th>'
               b'Release date: sample<tr>Federal funds (effective)'
               b'<td headers="id col1">&nbsp;3.10&nbsp;</td><td headers="id col2">&nbsp;3.12&nbsp;</td></tr>'
               b'<tr>Bank prime loan<td headers="id col1">&nbsp;n.a.&nbsp;</td>'
               b'<td headers="id col2">&nbsp;5.25&nbsp;</td></tr>')
        r = s.observation("effective","sample",raw,"2026-12-12T12:00:00Z")
        self.assertEqual(r["daily"]["effective"],{"2026-12-10":3.1,"2026-12-11":3.12})
        self.assertEqual(r["daily"]["prime"],{"2026-12-10":None,"2026-12-11":5.25})
        self.assertEqual((r["grade"],r["issued"]),("context",None))
        bad = raw.replace(b"5.25",b"NaN")
        self.assertNotIn("prime",s.economic("effective",bad)["daily"])
        for wrong in [raw.replace(b"3.12",b"n.a."),raw.replace(b"11</th>",b"10</th>")]:
            with self.assertRaises(ValueError):
                s.economic("effective",wrong)

    def test_yield_panel_and_duplicate_dates(self):
        def entry(d):
            return (f"<entry><d:NEW_DATE>2026-12-{d:02d}</d:NEW_DATE>"
                    f"<d:BC_3MONTH>3</d:BC_3MONTH><d:BC_2YEAR>3.25</d:BC_2YEAR>"
                    f"<d:BC_10YEAR>4</d:BC_10YEAR></entry>").encode()
        raw=b"".join(entry(i) for i in range(1,7))
        r=s.economic("curve",raw)
        self.assertEqual(len(r["daily"]["10YEAR"]),5)
        self.assertEqual(r["daily"]["2YEAR"][r["day"]],3.25)
        with self.assertRaises(ValueError):
            s.economic("curve",raw+entry(6))


@unittest.skipUnless(sys.platform=="linux","Linux user collection")
class Continuity(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)

    def test_recompute_predictions_even_if_chain_is_consistent(self):
        f.collect(self.home,fake,lambda: AT,weather_only=True)
        data=f.audit(self.home)
        self.assertEqual((data["locks"],data["outcomes"]),(1,0))
        with f.database(f.directory(self.home)/"public.sqlite3") as db:
            events=f.replay(db)
        other=self.home/"new"
        with f.database(f.directory(other)/"public.sqlite3",True) as db:
            rewritten=[]
            for event in events:
                if event["kind"]=="lock":
                    event["body"]["estimates"][0]["probabilities"]["errors"]=.123
                f.append(db,rewritten,AT,event["kind"],event["body"])
            db.commit()
            self.assertEqual(len(f.replay(db)),len(events))
        with self.assertRaisesRegex(ValueError,"Forecast replay"):
            f.audit(other)

    def test_weather_scope_and_window_states(self):
        fetch=Mock(side_effect=fake)
        f.collect(self.home,fetch,lambda: AT,weather_only=True)
        self.assertEqual([c.args[0] for c in fetch.call_args_list],list(s.BULLETINS.values()))
        def states(t):
            return [w["state"] for w in f.report(self.home,t)["intake"]["windows"]]
        self.assertEqual(states(AT),["locked","upcoming"])
        self.assertEqual(states(AT.replace(hour=19)),["locked","open"])
        self.assertEqual(states(AT.replace(hour=23)),["locked","missed"])
        self.assertEqual(f.collect(self.home,fetch,lambda: AT,weather_only=True),{})
        with self.assertRaises(ValueError):
            f.api(self.home,{"mode":"weather","confirm":"public-once"})
        with patch("field55.collect",return_value={}) as run:
            f.api(self.home,{"mode":"weather","confirm":"weather-once"})
            run.assert_called_once_with(self.home,weather_only=True)

    def test_retain_lock_if_economic_reader_interrupted(self):
        def interrupt(url):
            if url not in s.BULLETINS.values():
                raise KeyboardInterrupt()
            return fake(url)
        with self.assertRaises(KeyboardInterrupt):
            f.collect(self.home,interrupt,lambda: AT)
        before=f.report(self.home,AT)
        self.assertEqual(len(before["rows"]),1)
        self.assertEqual(set(before["latest"]),set(s.BULLETINS))
        self.assertNotIn("forecast",f.collect(self.home,fake,lambda: AT))
        self.assertEqual(before["rows"],f.report(self.home,AT)["rows"])

    def test_climate_receipts_before_midnight_and_at_exact_limit(self):
        for day in [date(2027,1,6),date(2027,3,13),date(2027,11,6)]:
            midnight=f.local_time(day+s.DAY,0).astimezone(timezone.utc)
            def run(offset, status="unchanged"):
                t=midnight+offset*MIN
                return dict(stamp=f.stamp(t+3*MIN),checks={"climate":f.stamp(t)},results={"climate":status})
            self.assertTrue(f.overnight([run(-1)],day,f.stamp(midnight+64*MIN)))
            self.assertFalse(f.overnight([run(-1)],day,f.stamp(midnight+65*MIN)))
            self.assertFalse(f.overnight([run(0)],day,f.stamp(midnight+30*MIN)))
            self.assertFalse(f.overnight([run(-1),run(33,"rejected")],day,f.stamp(midnight+70*MIN)))
            self.assertTrue(f.overnight([run(-1),run(30,"partial")],day,f.stamp(midnight+75*MIN)))
            self.assertEqual(f.coverage([run(-1),run(68)],day,midnight+90*MIN)["state"],"gap")

    def test_malformed_stale_or_future_partial_cannot_bridge_a_gap(self):
        partial=CLI.replace("JANUARY 6","JANUARY 7").replace("YESTERDAY","VALID TODAY AS OF").encode()
        for dt in [AT,AT+5*s.DAY]:
            with self.assertRaises(ValueError) as error:
                s.observation("climate","sample",partial,f.stamp(dt))
            self.assertNotIsInstance(error.exception,s.Partial)
        with self.assertRaises(ValueError):
            s.observation("climate","sample",partial.replace(b"070635",b"070735"),f.stamp(AT+2*s.DAY))

    def test_slow_end_of_run_does_not_shift_receipt(self):
        # Responses at 15:10. The last feed times out afterwards.
        t=[AT]
        def fetch(url):
            if url==s.BULLETINS["hourly"]:
                t[0]+=2*MIN
            return fake(url)
        f.collect(self.home,fetch,lambda:t[0],weather_only=True)
        view=f.report(self.home,t[0])
        self.assertEqual(view["latest"]["climate"][0],f.stamp(AT))
        self.assertEqual(view["runs"][0]["stamp"],f.stamp(t[0]))

    def test_reversal_during_fetch(self):
        values=iter([AT,AT,AT,AT,AT-MIN,AT])
        with self.assertRaises(ValueError):
            f.collect(self.home,fake,lambda:next(values),weather_only=True)
        self.assertEqual(f.report(self.home,AT)["count"],0)

    def test_watch_excludes_timer_and_timer_restricts_feeds(self):
        worker=f.directory(self.home)/"watch"
        worker.mkdir(mode=0o700)
        with patch("field55.subprocess.run",return_value=Mock(returncode=0,stdout=b"active")) as run:
            with f.guard(worker):
                with self.assertRaises(ValueError):
                    f.scheduler(self.home,"enable",True)
                run.assert_not_called()
                self.assertTrue(f.report(self.home,AT)["watching"])
            self.assertEqual(f.scheduler(self.home,"enable",True),"active")
            self.assertIn("--weather-only",run.call_args_list[0].args[0])
            self.assertFalse(f.report(self.home,AT)["watching"])


@unittest.skipUnless(sys.platform=="linux","Linux desktop")
class Metadata(unittest.TestCase):
    def test_only_metadata_and_no_unlock(self):
        from scripts import desktop_check as check
        import key_store
        with TemporaryDirectory() as temp:
            root = Path(temp)
            self.assertEqual(check.folder_state(root),"absent")
            for n in (key_store.KEY_FILE,key_store.ID_FILE):
                (root/n).touch(mode=0o600)
            with patch.object(Path,"open",side_effect=AssertionError),patch("os.open",side_effect=AssertionError):
                self.assertEqual(check.folder_state(root),"pair present, contents unchecked")
            (root/key_store.KEY_FILE).chmod(0o644)
            self.assertEqual(check.folder_state(root),"check file permissions")
            link=root/"alias"
            link.symlink_to(root)
            self.assertEqual(check.folder_state(link),"check location or permissions")
        with patch.object(key_store.PasswordStore,"_items",return_value=[Mock(get_locked=lambda:True)]), \
                patch.object(key_store.PasswordStore,"unlock",side_effect=AssertionError), \
                patch.object(key_store.PasswordStore,"read",side_effect=AssertionError):
            self.assertEqual(check.store_state(),"locked")

    def test_health_uses_selected_home_without_creating_it(self):
        from scripts import desktop_check as check
        with TemporaryDirectory() as tmp:
            home = Path(tmp)/"private workspace"
            with patch.dict(check.os.environ, {"ORACLE_HOME": str(home)}):
                self.assertEqual(check.ledger_state(), "directory absent")
                self.assertFalse(home.exists())
                home.mkdir()
                self.assertEqual(check.ledger_state(), "directory accessible")
                with patch.object(check.os, "access", return_value=False):
                    self.assertEqual(check.ledger_state(), "check directory access")
        with patch.object(check.storage, "ledger_home", side_effect=ValueError):
            self.assertEqual(check.ledger_state(), "check ledger selection")
