"""The market odds page's data. Invented contracts and prices, no outside request."""
from datetime import date, datetime, timedelta, timezone
import unittest
from unittest.mock import Mock, patch

import feeds
import kalshi
import odds
import oracle
import stock_prices as market
from test_kalshi import KalshiTests

NOW = market.stamp(date(2027, 2, 10), (12, 0))


def contract(event, n=0, **more):
    return {"ticker": f"{event}-{n}", "event": event, "close": "2027-03-01T00:00:00+00:00", "title": "Example?", "label": "Yes", "strike": None, "bid": 2000, "ask": 2200,
            "primary": "", "secondary": "", "volume24h": "1", "openInterest": "1", "expected": None, **more}


def desk(events=None, **more):
    """A reader with one contract for each event of each series."""
    events = events or {"KXRECSSNBER": ["KXRECSSNBER-26", "KXRECSSNBER-27"], "KXINXY": ["KXINXY-27DEC31H1600", "KXINXY-28DEC31H1600"], "KXGDP": ["KXGDP-27APR29", "KXGDP-27JUL29"]}
    reader = Mock()
    reader.read.side_effect = lambda p: {"markets": [contract(e) for e in events.get(p["series"], [])], "partial": False}
    reader.past.side_effect = lambda tickers, start, end, minutes: {t: [[end - 60, 0.2, 0.22]] for t in tickers}
    moves = Mock()
    moves.dispatch.return_value = {"companies": [{"cik": "1", "ticker": "AB-C", "name": "Invented"}], "prices": True}
    rows = [{"date": f"2027-01-{k:02}", "values": [3.0 + (f == "BC_10YEAR") for f in feeds.FIELDS]} for k in range(1, 29)]
    found = odds.Odds(reader, moves, **{"prices": Mock(side_effect=lambda symbols: {s: [["2027-02-08", 10.0], ["2027-02-10", 11.0]] for s in symbols}), "yields": lambda day: rows, **more})
    found.now = lambda: NOW
    return found


class OddsTests(unittest.TestCase):
    def test_it_asks_only_when_pressed_and_keeps_the_answer(self):
        d = desk()
        for action, wrong in (("oddsLoad", {}), ("oddsLoad", {"optIn": 1}), ("oddsLoad", {"optIn": True, "series": "X"}), ("oddsFirst", {"cik": 1, "optIn": True}), ("oddsFirst", {"cik": ""}), ("odds", {"x": 1})):
            with self.assertRaises(ValueError):
                d.dispatch(action, wrong)
        d.reader.read.assert_not_called()
        self.assertIs(d.dispatch("oddsLoad", {"optIn": True}), d.dispatch("oddsLoad", {"optIn": True}))
        self.assertEqual((d.reader.read.call_count, d.reader.past.call_count), (6, 1))

    def test_it_reads_this_year_or_the_next_event(self):
        s = desk().dispatch("oddsLoad", {"optIn": True})
        self.assertEqual([s["signals"][k]["event"] for k in ("recession", "index", "growth", "jobs")], ["KXRECSSNBER-27", "KXINXY-27DEC31H1600", "KXGDP-27APR29", None])
        self.assertIn("no open market", s["signals"]["jobs"]["problem"])
        self.assertEqual(s["signals"]["recession"]["rows"][0]["past"], [[NOW - 60, 0.2, 0.22]])
        self.assertEqual(s["bonds"], {"gap": 1.0, "through": "2027-01-28"})

    def test_one_failure_leaves_the_rest(self):
        d = desk(yields=Mock(side_effect=OSError("secret")))
        d.reader.past.side_effect = kalshi.Unavailable("No past prices.")
        s = d.dispatch("oddsLoad", {"optIn": True})
        self.assertEqual((s["problem"], s["bonds"], s["signals"]["growth"]["rows"][0]["past"]), ("No past prices.", None, []))
        d = desk()
        d.reader.read.side_effect = kalshi.Unavailable("Could not reach Kalshi.")
        with self.assertRaisesRegex(kalshi.Unavailable, "Could not reach"):
            d.dispatch("oddsLoad", {"optIn": True})

    def test_more_than_a_hundred_contracts_take_two_requests(self):
        d = desk()
        d.reader.read.side_effect = lambda p: {"markets": [contract("KXGDP-27APR29", k) for k in range(130)] if p["series"] == "KXGDP" else [], "partial": False}
        d.dispatch("oddsLoad", {"optIn": True})
        self.assertEqual([len(c.args[0]) for c in d.reader.past.call_args_list], [100, 30])

    def test_a_stock_beside_the_recession_contract(self):
        d = desk()
        found = d.dispatch("oddsFirst", {"cik": "1", "optIn": True})
        d.prices.assert_called_once_with(["AB.C"])
        self.assertEqual(d.reader.past.call_args.args, (["KXRECSSNBER-27-0"], NOW - odds.LONG, NOW, 60))
        self.assertEqual([r[:2] for r in found["days"]], [["2027-02-08", 10.0], ["2027-02-09", None], ["2027-02-10", 11.0]])
        self.assertEqual(found["days"][0][2], market.stamp(date(2027, 2, 8), (16, 0)))
        with self.assertRaisesRegex(ValueError, "Follow"):
            d.dispatch("oddsFirst", {"cik": "2", "optIn": True})
        with self.assertRaisesRegex(ValueError, "Alpaca key"):
            desk(prices=None).dispatch("oddsFirst", {"cik": "", "optIn": True})

    def test_nothing_that_forecasts_or_trades_reads_it_and_it_writes_nothing(self):
        root = oracle.Path(oracle.__file__).parent
        self.assertEqual([p.name for p in root.glob("*.py") if "from odds import" in p.read_text("utf-8") or "import odds" in p.read_text("utf-8")], ["oracle.py"])
        code = (root / "odds.py").read_text("utf-8")
        for word in ("sqlite3", "open(", "write"):
            self.assertNotIn(word, code)


class PastTests(KalshiTests):
    """Past prices through the public reader, with the checks every request gets."""
    def candle(self, at, bid="0.2000", ask="0.220000"):
        return {"end_period_ts": at, "yes_bid": {"close_dollars": bid}, "yes_ask": {"close_dollars": ask}}

    def ask(self, *candles, ticker="DEMO-A-T1", **more):
        self.reply({"markets": [{"market_ticker": ticker, "candlesticks": list(candles), **more}]})
        return self.reader.past(["DEMO-A-T1"], 0, 4 * 86400, 1440)

    def test_past_prices(self):
        found = self.ask(self.candle(86400), self.candle(2 * 86400, None, "1.0000"), self.candle(5 * 86400))
        self.assertEqual(found, {"DEMO-A-T1": [[86400, 0.2, 0.22], [2 * 86400, None, 1.0]]})  # The last is not over yet.
        self.assertIn("/markets/candlesticks?market_tickers=DEMO-A-T1&start_ts=0&end_ts=345600&period_interval=1440", self.open.call_args.args[0].full_url)

    def test_odd_replies_are_refused(self):
        for rows, more in (([self.candle(2), self.candle(1)], {}), ([self.candle(1, "1.2")], {}), ([self.candle(1, 0.2)], {}), ([self.candle("1")], {}), ([{}], {}), ([], {"ticker": "OTHER"})):
            with self.subTest(rows=rows, more=more), self.assertRaises(kalshi.Unavailable):
                self.ask(*rows, **more)

    def test_too_much_is_never_asked(self):
        for tickers, days in ((["A"] * 2, 1), ([], 1), ([f"A{k}" for k in range(101)], 1), ([f"A{k}" for k in range(100)], 101), (["a b"], 1), (["A"], 0)):
            with self.subTest(n=len(tickers), days=days), self.assertRaises(ValueError):
                self.reader.past(tickers, 0, days * 86400, 1440)
        self.open.assert_not_called()


del KalshiTests  # Only its set-up is wanted here.

if __name__ == "__main__":
    unittest.main()
