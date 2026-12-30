from contextlib import closing
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import tempfile
import unittest
from urllib.error import HTTPError

import financing as f
import fleet_watch as w
from physical import COMPANIES


class FleetTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.now = datetime(2025,1,1,12,tzinfo=timezone.utc)
        self.meta = dict(id="az4n-8mr2",rowsUpdatedAt=self.now.timestamp(),
                         metadata={"custom_fields":{"Common Core 3":{"Rights":"public"}}})
        self.rows = [dict(dot_number=c[2],legal_name=c[3],power_units="100",
                          total_drivers="98",status_code="A",mcs150_date="20250101 0000")
                     for c in COMPANIES.values()]

    def fetch(self,url):
        self.assertIn(url, (w.API,w.META))
        return json.dumps(self.meta if url==w.META else self.rows).encode()

    def test_success_changes_silence_and_restart(self):
        self.assertEqual(w.tick(self.folder,self.now,self.fetch)["status"],"OK")
        self.assertTrue(w.tick(self.folder,self.now,self.fail)["skipped"])
        self.assertEqual(w.report(self.folder)["events"],[])
        self.rows[0]["power_units"]="90"
        self.rows[1]["power_units"]="101"
        self.now+=timedelta(days=1)
        self.meta["rowsUpdatedAt"]=self.now.timestamp()
        for r in self.rows:
            r["mcs150_date"]="20250102 0000"
        self.assertEqual(w.tick(self.folder,self.now,self.fetch)["status"],"OK")
        w.tick(self.folder,self.now+timedelta(days=1),self.fetch)
        out=w.report(self.folder,self.now.date()+timedelta(days=1))
        self.assertFalse(out["tradeEligible"] or out["stale"])
        self.assertEqual({e["direction"]:e["percent"] for e in out["events"]},
                         {"Expansion":1.0,"Contraction":-10.0})
        self.assertTrue(w.report(self.folder,date(2025,2,1))["stale"])

    def test_throttle_stale_incomplete_and_access(self):
        def throttle(url):
            raise HTTPError(url,429,"wait",{"Retry-After":"86400"},None)
        r=w.tick(self.folder,self.now,throttle)
        self.assertEqual(r["status"],"HTTP 429")
        self.assertTrue(w.tick(self.folder,self.now+timedelta(hours=23),self.fail)["skipped"])
        self.assertEqual(w.tick(self.folder,self.now+timedelta(days=8),self.fetch)["status"],"REVIEW")
        self.rows.clear()
        with self.assertRaises(ValueError):
            w.collect(self.folder,self.now,self.fetch)
        self.meta["metadata"]["custom_fields"]["Common Core 3"]["Rights"]="restricted"
        with self.assertRaisesRegex(ValueError,"access"):
            w.collect(self.folder,self.now,self.fetch)
        self.assertIsNone(w.report(self.folder)["latest"])

    def test_rejected_reply_says_which_check_failed(self):
        good = json.dumps(self.meta), json.dumps(self.rows)
        cases = [
            (lambda: self.meta.update(rowsUpdatedAt=self.now.timestamp()-8*86400), "Release details: more than seven days old"),
            (lambda: self.meta.update(rowsUpdatedAt=self.now.timestamp()+8*86400), "Release details: dated in the future"),
            (lambda: self.meta.update(id="other"), "Release details: different dataset"),
            (lambda: self.meta["metadata"].clear(), "Release details: a field is missing or unreadable"),
            (lambda: self.meta["metadata"]["custom_fields"]["Common Core 3"].update(Rights="secret"), "Release details: public access is not stated"),
            (lambda: self.rows.clear(), "No valid carrier: not in the reply"),
            (lambda: self.rows.append("secret"), "A field is missing or unreadable"),
            (lambda: self.rows.extend(self.rows*9), "Carrier records: unexpected list"),
        ]
        for i,(change,reason) in enumerate(cases):
            with self.subTest(reason):
                self.meta, self.rows = map(json.loads, good)
                change()
                folder = self.folder/str(i)
                found = w.tick(folder,self.now,self.fetch)
                self.assertEqual((found["status"],found["reason"]),("REVIEW",reason))
                out = w.report(folder)
                self.assertEqual(out["attempt"]["reason"],reason)
                self.assertIsNone(out["latest"])

    def test_reason_belongs_to_its_own_attempt_and_old_journals_open(self):
        with closing(sqlite3.connect(self.folder/"fleet.sqlite3")) as db, db:
            db.execute("CREATE TABLE attempts(at TEXT PRIMARY KEY, status TEXT, due TEXT)")
            db.execute("INSERT INTO attempts VALUES(?,?,?)",("2024-12-01T00:00:00+00:00","REVIEW","2024-12-01T06:00:00+00:00"))
        self.assertIsNone(w.report(self.folder)["attempt"]["reason"])
        self.meta["id"] = "other"
        w.tick(self.folder,self.now,self.fetch)
        self.meta["id"] = "az4n-8mr2"
        self.now += timedelta(days=1)
        self.assertEqual(w.tick(self.folder,self.now,self.fetch)["status"],"OK")
        self.assertIsNone(w.report(self.folder)["attempt"]["reason"])
        with closing(sqlite3.connect(self.folder/"fleet.sqlite3")) as db, db:
            db.execute("INSERT INTO attempts VALUES(?,?,?)",("2025-02-01","PENDING","2025-02-02"))

    def test_unchanged_vintage_cannot_gain_units_or_freshness(self):
        w.collect(self.folder,self.now,self.fetch)
        self.rows[0]["power_units"]="55"
        self.assertEqual(w.tick(self.folder,self.now+timedelta(days=1),self.fetch)["status"],"OK")
        latest=w.report(self.folder)["latest"]
        self.assertNotIn("ODFL",latest["carriers"])
        self.assertEqual(latest["reasons"]["ODFL"],"values changed within one release")
        self.rows[0]["power_units"]="100"
        w.collect(self.folder,self.now+timedelta(days=4),self.fetch)
        result=w.report(self.folder,date(2025,1,5))
        self.assertTrue(result["stale"])
        self.assertEqual(result["events"],[])

    def test_revision_stale_and_zero(self):
        a=dict(form="2025-01-01",units=3,drivers=1)
        b=dict(a,units=4)
        self.assertEqual(w.classify(a,b,self.now.date())["direction"],"Review revision")
        self.assertEqual(w.classify(a,b,date(2026,3,1))["direction"],"Stale form")
        self.assertEqual(w.classify(a,dict(b,units=0,form="2025-01-02"),date(2025,1,2))["direction"],"Review zero")

    def test_csv_replay_no_contact_fields(self):
        for i in (1,2):
            text="DOT_NUMBER,LEGAL_NAME,POWER_UNITS,TOTAL_DRIVERS,MCS150_DATE,STATUS_CODE,PHONE\n"
            for c in COMPANIES.values():
                text+=f"{c[2]},{c[3]},{i},2,2025010{i} 0000,A,private\n"
            (self.folder/f"2025-01-0{i}.csv").write_text(text)
        for _ in range(2):
            w.inbox(self.folder,self.folder)
        data=w.report(self.folder)
        self.assertEqual(len(data["events"]),2)
        self.assertNotIn("private",json.dumps(data))
        self.assertEqual(len(list(self.folder.glob("*.csv"))),2)


class FinancingTests(unittest.TestCase):
    def test_sample_and_license(self):
        r=f.release()
        self.assertFalse(r["tradeEligible"])
        self.assertEqual(r["cat"]["usdMillions"]["2025"], [19218,6870])
        self.assertEqual(r["colorado"]["linked"],1218)
        self.assertEqual(r["colorado"]["mentioned"],98)
        for k in f.IDS:
            with self.assertRaises(ValueError):
                f.rights(dict(id=f.IDS[k],licenseId="unknown",attribution="CDOS"),k)

    def test_ambiguous_links_amendments_inactive_and_double_counting(self):
        a=dict(fileid="1",filingtype="ucc",transactiontype="Initial Filing",
               documenttype="UCC financing statement",transactionid="4",masterdocumentid="4",
               terminationflag=False,continuation=False,filingdate="2025-01-01")
        b=dict(fileid="1",collateralid="3",actiontypecode="A",recordstatuscode="A",
               collateraldescription="truck TRUCKS truckload trailers private")
        rows=[b,dict(b,collateralid="4"),dict(b,fileid="2",collateralid="5"),
              dict(b,collateralid="6",recordstatuscode="I",collateraldescription="tractor")]
        s=f.summarize([a,dict(a,fileid="2",transactiontype="Amendment")],rows,date(2025,1,2))
        self.assertEqual((s["linked"],s["counts"]["truck"],s["counts"]["tractor"],s["mentioned"]),(1,1,0,1))
        self.assertNotIn("private",json.dumps(s))
        for filings,collateral in [([a,a],rows),([a],[b,b]),([dict(a,terminationflag=True)],rows)]:
            with self.assertRaises(ValueError):
                f.summarize(filings,collateral,date(2025,1,2))
