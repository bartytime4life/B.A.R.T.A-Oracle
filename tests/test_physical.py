import json
from contextlib import closing
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

import physical as p


class PhysicalEvidence(unittest.TestCase):
    def test_frozen_release(self):
        d = p.release()
        self.assertFalse(d["tradeEligible"])
        self.assertEqual(len(d["sources"]), 24)
        self.assertEqual(len(d["contracts"]), 7)
        self.assertEqual(sum(map(len, d["trade"].values())), 288)
        for symbol, company in d["companies"].items():
            self.assertEqual([r["year"] for r in company["rows"]], list(p.YEARS))
            for row in company["rows"]:
                self.assertIn(row["accession"].replace("-", ""), d["sources"][row["key"]]["url"])
                self.assertEqual(int(row["accepted"][:4]), row["year"]+1)
            self.assertEqual(company["dot"], p.COMPANIES[symbol][2])

    def test_annual_only(self):
        row = dict(accn="a", form="10-K", start="2025-01-01", end="2025-12-31", val=17)
        rows = [row, dict(row, accn="restated"), dict(row, end="2025-03-31")]
        facts = {"Sales": {"units": {"USD": rows}}}
        self.assertEqual(p.amount(facts, "Sales", 2025, "a"), 17)
        rows.append(row)
        with self.assertRaises(ValueError):
            p.amount(facts, "Sales", 2025, "a")

    def test_tractor_scope(self):
        raw = b"At December 31, 2024, we owned 4,019 tractors. 700 trailers."
        self.assertEqual(p.fleet(raw, "ODFL", 2024), 4019)
        for other in [raw+raw, b"4,019 leased tractors"]:
            with self.assertRaises(ValueError):
                p.fleet(other, "ODFL", 2024)
        with self.assertRaises(ValueError):
            p.fleet(raw, "JBHT", 2024)

    def test_census_import(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            file = folder/"test.csv"
            rows = ("DOT_NUMBER,LEGAL_NAME,POWER_UNITS,TOTAL_DRIVERS,MCS150_DATE,STATUS_CODE,PHONE\n"
                    "80806,J B HUNT TRANSPORT INC,12,10,20250101 0000,A,private\n"
                    "90849,OLD DOMINION FREIGHT LINE INC,50,40,20250101 0000,A,private\n")
            def load(text, n):
                file.write_text(text, encoding="utf-8")
                return p.archive_fleet(folder, file, date(2025, 1, n))
            self.assertEqual(load(rows, 1)["changes"], {})
            self.assertTrue(load(rows, 1)["repeated"])
            new = rows.replace(",12,", ",15,")
            with self.assertRaises(ValueError):
                load(new, 1)
            receipt = load(new, 2)
            self.assertEqual(receipt["changes"]["JBHT"]["powerUnits"], 3)
            self.assertTrue(receipt["changes"]["JBHT"]["sameForm"])
            for bad in [rows.replace("20250101", "20250201"), rows.replace(",A,", ",I,")]:
                with self.assertRaises(ValueError):
                    load(bad, 3)
            for i, (bad, symbol) in enumerate([(rows.replace("HUNT", "OTHER"), "JBHT"), (rows.replace("12,", "-1,"), "JBHT"),
                                (rows.replace("90849", "0"), "ODFL"), (rows+rows.splitlines(True)[1], "JBHT")]):
                other = folder/str(i)
                other.mkdir()
                file.write_text(bad, encoding="utf-8")
                saved = p.archive_fleet(other, file, date(2025, 1, 3))
                self.assertIn(symbol, saved["held"])
                self.assertEqual(len(saved["carriers"]), 1)
            with closing(sqlite3.connect(folder/"fleet.sqlite3")) as db, db:
                saved = list(db.execute("select body from census"))
            db.close()
            self.assertEqual(len(saved), 2)
            self.assertNotIn("private", str(saved))

    def test_contract_scope_and_trade_gaps(self):
        data = dict(group="fiscal_year", results=[dict(time_period={"fiscal_year":str(i)},
            Contract_Obligations=1.23, aggregated_amount=1.23) for i in range(2019,2026)])
        self.assertEqual(p.procurement(json.dumps(data))["2025"], 123)
        data["results"][0]["aggregated_amount"] = 100
        with self.assertRaises(ValueError):
            p.procurement(json.dumps(data))
        with self.assertRaises(ValueError):
            p.trade(b"U.S. trade in goods with China not seasonally adjusted millions of U.S. dollars","China")
