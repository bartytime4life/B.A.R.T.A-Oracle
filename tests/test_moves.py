"""News beside prices. Invented replies, no outside request."""
from datetime import date, datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import alpaca
from key_store import Failure
import moves
import news
import reading
import reading_sources as sources
import stock_feed
import stock_prices as market
from test_news import CIK, DeskCase, row, submissions
from test_reading import Desk, feed

NOW = market.stamp(date(2027, 1, 6), (18, 0))
COMPANY = {"cik": "0000000101", "ticker": "DEMO-B", "name": "Demo Widgets Inc."}
FOLDER = "https://www.sec.gov/Archives/edgar/data/101/000000010127000001/"
FACTS = {"companies": [{"cik": COMPANY["cik"], "name": COMPANY["name"], "words": "Demo Widgets"}], "topics": []}


class Traded(unittest.TestCase):
    def test_the_first_close_that_could_know(self):
        for day, at, found in ((date(2027, 1, 6), (9, 0), date(2027, 1, 6)), (date(2027, 1, 6), (15, 59), date(2027, 1, 6)), (date(2027, 1, 6), (16, 0), date(2027, 1, 7)),
                               (date(2027, 1, 8), (17, 0), date(2027, 1, 11)), (date(2027, 1, 9), (12, 0), date(2027, 1, 11)), (date(2027, 11, 26), (13, 30), date(2027, 11, 29))):
            with self.subTest(day=day, at=at):
                self.assertEqual(moves.traded(market.stamp(day, at)), found)


class Chart(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.desk, self.asked, self.web = Desk([COMPANY]), [], {}
        self.desk.year = lambda cik: self.asked.append(cik) or [{"indexUrl": FOLDER + "a-index.html", "folder": FOLDER, "accepted": NOW - 86400, "items": ["Earnings results", "Other event"]}]
        self.room = reading.Reading(Path(folder.name), self.desk, get=self.get)
        self.addCleanup(self.room.close)
        self.now = NOW
        for target in ("moves._now", "reading._now"):
            p = patch(target, lambda: self.now)
            p.start()
            self.addCleanup(p.stop)
        self.chart = moves.Moves(self.desk, self.room, self.prices)

    def get(self, url, _limit):
        self.asked.append(url)
        found = self.web[url]
        if isinstance(found, Exception):
            raise found
        return found

    def prices(self, symbols):
        self.asked.append(tuple(symbols))
        return {s: [["2027-01-04", 10.0], ["2027-01-05", 11.0]] for s in symbols}

    def load(self, cik=COMPANY["cik"]):
        return self.chart.dispatch("movesLoad", {"cik": cik, "optIn": True})

    def test_a_company_with_its_filings_and_articles(self):
        keep = self.room.store.keep
        mine = keep("sec", FOLDER + "news.htm", NOW - 86400, "Demo: results", "", "SEC filing", None, [["p", ["x"]]], FACTS)
        other = keep("eia", sources.EIA + "todayinenergy/detail.php?id=1", NOW - 2 * 86400, "Widgets use less power", "", "Public domain", None, [["p", ["x"]]], FACTS)
        keep("eia", sources.EIA + "todayinenergy/detail.php?id=2", NOW - 2 * 86400, "Nothing to do with it", "", "Public domain", None, [["p", ["x"]]], {"companies": [], "topics": []})
        d = self.load()
        self.assertEqual([(e["title"], e["kind"], e["article"], e["day"]) for e in d["events"]],
                         [("Earnings results · Other event", "Earnings results", mine, "2027-01-06"), ("Widgets use less power", "Article", other, "2027-01-05")])
        self.assertEqual((d["name"], d["problem"], len(d["days"]), len(d["base"])), (COMPANY["name"], "", 2, 2))
        self.assertEqual(self.asked, [COMPANY["cik"], ("DEMO.B", "SPY")])
        self.room.dispatch("readingHide", {"source": "eia", "hidden": True})
        self.assertEqual(len(self.load()["events"]), 1)
        self.assertEqual(len(self.asked), 2)  # A moment later nothing is asked again.
        self.now += moves.AGAIN
        self.load()
        self.assertEqual(len(self.asked), 4)

    def test_every_news_day_is_kept(self):
        self.desk.year = lambda cik: [{"indexUrl": FOLDER + "a-index.html", "folder": FOLDER, "accepted": NOW - 86400 - n, "items": []} for n in range(300)]
        self.assertEqual(len(self.load()["events"]), 300)

    def test_a_ticker_that_moved_on_asks_for_no_prices(self):
        def moved(_cik):
            raise ValueError("The SEC no longer lists DEMO-B for this company.")
        self.desk.year = moved
        with self.assertRaisesRegex(ValueError, "no longer lists"):
            self.load()
        self.assertEqual(self.asked, [])

    def test_the_whole_market_and_the_fed(self):
        link = sources.FED + "newsevents/pressreleases/monetary2026{}a.htm"
        self.web[moves.FED_FEED] = feed([("Federal Reserve issues FOMC statement", link.format("1209"), NOW - 28 * 86400), ("A new schedule", link.format("1112"), NOW - 50 * 86400),
                                        ("Minutes of the Federal Open Market Committee, December 8-9, 2026", link.format("1230"), NOW - 7 * 86400)])
        known = self.room.store.keep("fed-news", link.format("1209"), NOW - 28 * 86400, "Federal Reserve issues FOMC statement", "", "Public domain", None, [["p", ["x"]]], FACTS)
        older = self.room.store.keep("fed-news", link.format("0610"), NOW - 200 * 86400, "Federal Reserve issues FOMC statement", "", "Public domain", None, [["p", ["x"]]], FACTS)
        d = self.load("")
        self.assertEqual([(e["kind"], e["article"]) for e in d["events"]], [("Minutes", None), ("Decision", known), ("Decision", older)])
        self.assertIsNone(d["base"])
        self.assertEqual(self.asked, [moves.FED_FEED, ("SPY",)])

    def test_missing_news_still_shows_prices(self):
        for problem in (HTTPError(moves.FED_FEED, 403, "no", {}, None), URLError("down"), TimeoutError()):
            self.chart._kept.clear()
            self.web[moves.FED_FEED] = problem
            d = self.load("")
            self.assertTrue(d["problem"] and d["days"])

        def refuse(_cik):
            raise news.Unavailable("The SEC refused the request.")
        self.desk.year = refuse
        self.assertEqual(self.load()["problem"], "The SEC refused the request.")

    def test_requests_that_do_not_fit(self):
        for payload in ({}, {"cik": ""}, {"cik": "", "optIn": False}, {"cik": 5, "optIn": True}, {"cik": "0000000999", "optIn": True}):
            with self.subTest(payload), self.assertRaises(ValueError):
                self.chart.dispatch("movesLoad", payload)
        self.assertEqual(self.asked, [])
        bare = moves.Moves(self.desk, self.room)
        self.assertEqual(bare.dispatch("moves", {}), {"companies": [COMPANY], "prices": False})
        with self.assertRaisesRegex(ValueError, "Linux desktop app"):
            bare.dispatch("movesLoad", {"cik": "", "optIn": True})
        self.chart.prices = lambda symbols: {s: [] for s in symbols}
        with self.assertRaisesRegex(ValueError, "no prices"):
            self.load()


class Year(DeskCase):
    def test_a_year_of_events(self):
        self.add()
        day = news._now().date().isoformat()
        self.replies[news.filings.endpoint(CIK)] = submissions([row("8-K", 5, filed=day, items="2.02,9.01", hour=1), row("10-K", 4), row("8-K", 2, filed="2028-02-20", period="2028-02-18", items="8.01")])
        found, = self.desk.year(CIK)
        self.assertEqual(found["items"], ["Earnings results"])
        self.assertTrue(found["indexUrl"].startswith(found["folder"]))
        with self.assertRaises(ValueError):
            self.desk.year("0000000999")
        self.replies[news.filings.endpoint(CIK)] = submissions([row("8-K", 5)], tickers=("OTHER",))
        with self.assertRaisesRegex(ValueError, "no longer lists DEMO"):
            self.desk.year(CIK)


class Prices(unittest.TestCase):
    def bars(self, *days, price="10.5"):
        return [{"t": f"{d}T05:00:00Z", "c": Decimal(price)} for d in days]

    def ask(self, bars, now=NOW, symbols=("DEMO", "SPY"), **more):
        asked = []

        def get(path, **query):
            asked.append((path, query))
            return {"bars": bars, "next_page_token": None, **more}
        return alpaca.history(get, symbols, now), asked

    def test_finished_sessions_only(self):
        bars = {"DEMO": self.bars("2027-01-04", "2027-01-05", "2027-01-06"), "SPY": self.bars("2027-01-05")}
        found, ((path, query),) = self.ask(bars)
        self.assertEqual((path, query["adjustment"], query["feed"], query["symbols"]), ("/v2/stocks/bars", "all", "sip", "DEMO,SPY"))
        self.assertEqual([d for d, _ in found["DEMO"]], ["2027-01-04", "2027-01-05", "2027-01-06"])
        found, _ = self.ask(bars, market.stamp(date(2027, 1, 6), (15, 0)))
        self.assertEqual([d for d, _ in found["DEMO"]], ["2027-01-04", "2027-01-05"])
        self.assertEqual(json.loads(json.dumps(found))["SPY"], [["2027-01-05", 10.5]])
        self.assertEqual(self.ask({})[0], {"DEMO": [], "SPY": []})

    def test_replies_and_symbols_that_do_not_fit(self):
        twice = {"DEMO": self.bars("2027-01-05", "2027-01-05")}
        for bars, more in ((twice, {}), ({"DEMO": self.bars("2027-01-05", price="0")}, {}), ({"DEMO": [{"t": "x", "c": 1}]}, {}), (None, {}), ({}, {"next_page_token": "x"})):
            with self.subTest(bars=bars), self.assertRaisesRegex(Failure, "response"):
                self.ask(bars, **more)
        for symbols in ((), ("A", "B", "C"), ("demo",), ("A,B",), ("../X",)):
            with self.subTest(symbols), self.assertRaises(Failure):
                self.ask({}, symbols=symbols)

    def test_the_helper_is_asked_by_name(self):
        with patch("stock_feed.ask", return_value={}) as ask:
            stock_feed.history(["DEMO", "SPY"], lambda: {"A": "B"})
        ask.assert_called_once_with("alpaca", "history", "DEMO", "SPY", env={"A": "B"})


if __name__ == "__main__":
    unittest.main()
