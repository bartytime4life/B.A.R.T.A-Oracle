"""Synthetic public data only. No test makes an external request."""
from datetime import datetime, timezone
from email.message import Message
import io
import json
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import kalshi


def market(ticker="DEMO-A-T1", **changes):
    row = dict(ticker=ticker, event_ticker=ticker.rsplit("-", 1)[0], title="Example?",
               yes_sub_title="Above one", market_type="binary", status="active",
               close_time="2030-01-02T12:00:00Z", notional_value_dollars="1.0000",
               yes_bid_dollars="0.2110", yes_ask_dollars="0.2350",
               no_bid_dollars="0.7650", no_ask_dollars="0.7890",
               yes_bid_size_fp="4.01", yes_ask_size_fp="1.00",
               volume_24h_fp="101.10", open_interest_fp="1250.00")
    return {**row, **changes}


def listing(*rows, cursor=""):
    return {"markets": list(rows), "cursor": cursor}


def book(yes=None, no=None):
    return {"orderbook_fp": {"yes_dollars": yes or [], "no_dollars": no or []}}


class KalshiTests(unittest.TestCase):
    def setUp(self):
        self.reader = kalshi.KalshiReader()
        def start(mock):
            self.addCleanup(mock.stop)
            return mock.start()

        self.opener = start(patch("kalshi.request.build_opener"))
        self.open = self.opener.return_value.open
        start(patch("kalshi._now", return_value=datetime(2030, 1, 1, tzinfo=timezone.utc)))
        self.clock = start(patch("kalshi.monotonic", return_value=10))
        self.series = {"series": "DEMO", "optIn": True}
        self.ticker = {"ticker": "DEMO-A-T1.5", "optIn": True}

    def reply(self, *pages, mime="application/json", url=None):
        def respond(req, timeout):
            self.assertEqual(timeout, 8)
            self.assertEqual(req.get_method(), "GET")
            self.assertIsNone(req.data)
            self.assertEqual(set(key.lower() for key in req.headers), {"accept", "user-agent"})
            response = MagicMock()
            response.status = 200
            response.geturl.return_value = url or req.full_url
            response.headers = Message()
            response.headers["Content-Type"] = mime
            content = next(iterator)
            response.read.side_effect = io.BytesIO(
                content if isinstance(content, bytes) else json.dumps(content).encode()).read
            response.__enter__.return_value = response
            return response
        iterator = iter(pages)
        self.open.side_effect = respond

    def test_opt_in_and_exact_payload_before_io(self):
        for payload in ({}, {"series": "DEMO"}, {**self.series, "optIn": 1},
                        {**self.series, "url": "https://example.invalid"},
                        {**self.series, "ticker": "DEMO-A-T1"}, {**self.series, "series": "x&limit=2"},
                        {**self.ticker, "ticker": "../orders"}, {**self.ticker, "ticker": None},
                        {**self.ticker, "ticker": "X?depth=100"}, {**self.ticker, "ticker": "x" * 161}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                self.reader.read(payload)
        self.opener.assert_not_called()

    def test_resolution_is_distinct_from_trading_close(self):
        self.reply(listing(market(expected_expiration_time="2030-01-03T19:00:00Z")))
        row = self.reader.read(self.series)["markets"][0]
        self.assertEqual(row["expected"], "2030-01-03T19:00:00+00:00")
        self.assertNotEqual(row["close"], row["expected"])
        self.assertIsNone(kalshi._market(market(), "DEMO")["expected"])

    def test_bounded_pages_sort_dedup_and_scheduled_close(self):
        self.reply(listing(market(), cursor="next+/=&"),
                   listing(market(), market("DEMO-Z-T3", close_time="2030-01-01T00:00:00Z"),
                           market("DEMO-B-T2", close_time="2030-01-01T02:00:00+01:00")))
        data = self.reader.read(self.series)
        self.assertEqual([row["ticker"] for row in data["markets"]], ["DEMO-B-T2", "DEMO-A-T1"])
        self.assertEqual(data["excluded"], 1)
        self.assertFalse(data["partial"])
        first = data["markets"][0]
        self.assertEqual((first["bid"], first["ask"], first["volume24h"]), (2110, 2350, "101.10"))
        self.assertEqual(self.open.call_count, 2)
        url = self.open.call_args.args[0].full_url
        self.assertEqual(url.split("?")[0], "https://external-api-read.kalshi.com/trade-api/v2/markets")
        self.assertEqual(parse_qs(urlsplit(url).query), {
            "series_ticker": ["DEMO"], "status": ["open"], "limit": ["500"], "cursor": ["next+/=&"]})
        self.assertIsNone(self.opener.call_args.args[0].redirect_request())

    def test_incomplete_or_inconsistent_pagination(self):
        with patch.object(kalshi, "MAX_PAGES", 1):
            self.reply(listing(market(), cursor="more"))
            self.assertTrue(self.reader.read(self.series)["partial"])
        for second in (listing(market(), cursor="same"), listing(market(title="Changed")),
                       listing(cursor="more")):
            self.reply(listing(market(), cursor="same"), second)
            with self.assertRaises(kalshi.Unavailable):
                self.reader.read(self.series)

    def test_empty_and_absent_quotes(self):
        self.reply(listing(), listing(market(yes_bid_dollars="0.0000", no_ask_dollars="1.0000",
                                             yes_bid_size_fp="0.00", yes_ask_size_fp="0.00")))
        self.assertEqual(self.reader.read(self.series)["markets"], [])
        m = self.reader.read(self.series)["markets"][0]
        self.assertIsNone(m["bid"])
        self.assertIsNone(m["ask"])

    def test_malformed_or_mismatched_contract_rejected(self):
        for changes in (dict(status="settled"), dict(market_type="scalar"), dict(ticker="OTHER-A-T1"),
                        dict(event_ticker="DEMO-X"), dict(close_time="2030-01-01"),
                        dict(yes_bid_dollars=0.211), dict(yes_bid_dollars="0.21101"),
                        dict(yes_bid_dollars="NaN"), dict(no_ask_dollars="0.5555"),
                        dict(yes_bid_dollars="0.2400", no_ask_dollars="0.7600"),
                        dict(notional_value_dollars="0.5000"), dict(open_interest_fp="-1"),
                        dict(volume_24h_fp="4.001"), dict(title=["Oops"])):
            self.reply(listing(market(**changes)))
            with self.subTest(changes=changes), self.assertRaises(kalshi.Unavailable):
                self.reader.read(self.series)

    def test_depth_highest_first_and_empty_side(self):
        self.reply(book([["0.1900", "3.01"], ["0.2110", "2.50"]]), book())
        data = self.reader.read(self.ticker)
        self.assertEqual(data["yes"], [[2110, "2.50"], [1900, "3.01"]])
        self.assertEqual(data["no"], [])
        self.assertEqual(self.open.call_args.args[0].full_url,
                         kalshi.MARKETS + "/DEMO-A-T1.5/orderbook?depth=5")
        self.assertEqual(self.reader.read(self.ticker)["yes"], [])

    def test_reject_bad_depth(self):
        level = ["0.5200", "1.01"]
        for data in (book([level], [level]), book([level, level]),
                     book([level, ["0.2000", "1.00"]]), book([["0.5600", "0.00"]]),
                     book([["1.1000", "2.01"]]), book([[0.1234, 1]]), book([level] * 6), {}):
            self.reply(data)
            with self.subTest(data=data), self.assertRaises(kalshi.Unavailable):
                self.reader.read(self.ticker)

    def test_invalid_transport_or_json(self):
        for data, options in ((listing(), {"mime": "text/html"}),
                              (listing(), {"url": "https://example.invalid/"}),
                              (b'{"markets":[],"markets":[],"cursor":""}', {}),
                              (b'{bad', {}), (b'\xff', {}), (b'[]', {}), ({}, {}),
                              (b' ' * kalshi.MAX_BYTES + json.dumps(listing()).encode(), {})):
            self.reply(data, **options)
            with self.assertRaises(kalshi.Unavailable):
                self.reader.read(self.series)

    def test_throttle_no_automatic_retry_or_upstream_error_leak(self):
        self.open.side_effect = HTTPError("https://example.invalid", 429, "private", {}, io.BytesIO())
        with self.assertRaisesRegex(kalshi.Unavailable, "rate limit"):
            self.reader.read(self.series)
        self.clock.return_value += 1
        with self.assertRaisesRegex(kalshi.Unavailable, "wait"):
            self.reader.read(self.ticker)
        self.assertEqual(self.open.call_count, 1)
        self.clock.return_value += 1
        self.open.side_effect = TimeoutError("private")
        with self.assertRaises(kalshi.Unavailable) as failure:
            self.reader.read(self.ticker)
        self.assertNotIn("private", str(failure.exception))
        self.clock.return_value += 3
        with self.assertRaisesRegex(kalshi.Unavailable, "wait"):
            self.reader.read(self.ticker)
        self.clock.return_value += 1
        self.reply(listing())
        self.assertEqual(self.reader.read(self.series)["markets"], [])
        self.assertEqual(self.open.call_count, 3)

    def test_concurrent_click_is_rejected(self):
        with self.reader._lock, self.assertRaisesRegex(kalshi.Unavailable, "in progress"):
            self.reader.read(self.series)
        self.open.assert_not_called()
