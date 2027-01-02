"""Loopback HTTP integration against disposable storage. No browser or model needed."""
from __future__ import annotations

import contextlib
import http.client
import io
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import oracle


class ServerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        self.service = oracle.OracleServer(home)
        self.addCleanup(self.service.server_close)
        self.thread = threading.Thread(target=self.service.serve_forever, args=(0.01,), daemon=True)
        self.thread.start()
        self.addCleanup(self.thread.join, 5)
        self.addCleanup(self.service.shutdown)
        self.headers = {"Host": self.service.authority, "Origin": self.service.origin,
                        "X-Oracle-Session": self.service.token, "Content-Type": "application/json"}

    def request(self, method, path, body=None, headers=None):
        client = http.client.HTTPConnection("127.0.0.1", self.service.server_port, timeout=5)
        try:
            client.request(method, path, body, headers or {})
            response = client.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            client.close()

    def api(self, action, expected=200, **payload):
        body = json.dumps({"action": action, "payload": payload}).encode()
        code, headers, data = self.request("POST", "/api", body, self.headers)
        self.assertEqual(code, expected, data)
        self.assertIn("application/json", headers["Content-Type"])
        self.assertEqual(headers["Cache-Control"], "no-store")
        result = json.loads(data)
        if expected != 200:
            self.assertIsInstance(result["error"], str)
        return result

    def test_the_reading_room_works_in_every_session(self):
        self.assertIsNone(self.service.market)
        with patch.object(self.service.reading, "start") as start, patch("http.server.ThreadingHTTPServer.serve_forever"):
            self.service.serve_forever()
        start.assert_called_once()

    def test_static_files_and_headers(self):
        self.assertEqual(self.service.server_address[0], "127.0.0.1")
        self.assertRegex(self.service.launch_url, r"^http://127\.0\.0\.1:\d+/#(?:[0-9a-f]{64})$")
        for name, file in oracle.STATIC.items():
            code, h, body = self.request("GET", name)
            self.assertEqual(code, 200, name)
            self.assertEqual((oracle.WEB / file).read_bytes(), body)
            self.assertNotIn(self.service.token.encode(), body)
            self.assertIn("script-src 'self';", h["Content-Security-Policy"])
            self.assertIn("connect-src 'self';", h["Content-Security-Policy"])
            self.assertEqual(h["Referrer-Policy"], "no-referrer")
            self.assertEqual(h["X-Content-Type-Options"], "nosniff")
            self.assertNotIn("Access-Control-Allow-Origin", h)
        self.assertEqual(self.request("HEAD", "/")[2], b"")
        for name in ("/api", "/core.py", "/oracle.sqlite3", "/tests", "/unknown"):
            self.assertEqual(self.request("GET", name)[0], 404)
        self.assertEqual(self.request("GET", "/", headers={"Host": "localhost"})[0], 403)
        self.assertEqual(self.request("OPTIONS", "/api")[0], 405)

    def test_methods_oracle_does_not_offer_get_the_same_headers(self):
        """Found by the security scan: these replies came from the library, as a page without protection."""
        for method in ("PUT", "DELETE", "PATCH", "TRACE", "CONNECT"):
            status, headers, body = self.request(method, "/")
            self.assertEqual((status, json.loads(body)), (501, {"error": "Request refused."}))
            self.assertEqual(headers["Content-Security-Policy"], oracle.CSP)
            self.assertEqual((headers["X-Content-Type-Options"], headers["Cache-Control"]), ("nosniff", "no-store"))
        # The long line is as much as the server reads, so it never closes on unread data.
        # Python 3.12 answers a line without a version without headers, and newer ones may not answer at all.
        for first in (b"nonsense\r\n", b"GET /\r\n", b"GET / extra HTTP/1.1\r\n", b"GET / HTTP/x\r\n",
                      b"GET /" + b"x" * 65_532):
            with socket.create_connection(("127.0.0.1", self.service.server_port), timeout=5) as client:
                client.sendall(first)
                reply = b"".join(iter(lambda: client.recv(65536), b""))
            self.assertTrue(reply.endswith(b'\r\n\r\n{"error":"Request refused."}'), (first[:20], reply[-80:]))
            self.assertIn(b"\r\nContent-Security-Policy: " + oracle.CSP.encode() + b"\r\n", reply)

    def test_origin_host_and_session_required(self):
        body = b'{"action":"backup","payload":{}}'
        cases = (("Host", "localhost"), ("Origin", None), ("Origin", "null"),
                 ("Origin", "https://example.invalid"), ("X-Oracle-Session", None),
                 ("X-Oracle-Session", "expired"))
        for key, val in cases:
            h = dict(self.headers)
            if val is None:
                del h[key]
            else:
                h[key] = val
            status, _, data = self.request("POST", "/api", body, h)
            self.assertEqual(status, 403)
            self.assertNotIn(self.service.token.encode(), data)
        self.assertFalse((self.service.core.path.parent / "backups").exists())

    def test_a_refused_request_is_answered_even_when_its_body_comes_late(self):
        with socket.create_connection(("127.0.0.1", self.service.server_port), timeout=5) as client:
            client.sendall(f"POST /api HTTP/1.1\r\nHost: {self.service.authority}\r\nContent-Length: 200000\r\n\r\n".encode())
            for _ in range(2):
                time.sleep(.1)  # The server has refused by now. A closed connection makes the second part fail.
                client.sendall(b"x" * 100_000)
            reply = b""
            while part := client.recv(65536):  # A reset here would raise.
                reply += part
        self.assertIn(b" 403 ", reply.split(b"\r\n")[0])

    def test_every_early_refusal_reads_the_late_body(self):
        good = {**self.headers, "Content-Length": "3000000"}
        cases = ((403, "/api", {"Host": "localhost"}), (404, "/other", {}), (403, "/api", {"X-Oracle-Session": "expired"}),
                 (415, "/api", {"Content-Type": "text/plain"}), (400, "/api", {"Content-Encoding": "gzip"}),
                 (413, "/api", {"Content-Length": str(oracle.BODY_LIMIT + 1)}))
        for status, path, changes in cases:
            with self.subTest(status=status, changes=changes), socket.create_connection(("127.0.0.1", self.service.server_port), timeout=5) as client:
                head = "".join(f"{k}: {v}\r\n" for k, v in {**good, **changes}.items())
                client.sendall(f"POST {path} HTTP/1.1\r\n{head}\r\n".encode())
                time.sleep(.05)  # The refusal comes first, and 3 MB are more than one read takes.
                for _ in range(30):
                    client.sendall(b"x" * 100_000)
                client.shutdown(socket.SHUT_WR)
                reply = b""
                while part := client.recv(65536):
                    reply += part
                self.assertIn(f" {status} ".encode(), reply.split(b"\r\n")[0])

    def test_reject_unknown_or_ambiguous_input(self):
        for body in (b"bad", b"[]", b"{}", b'{"action":"status","payload":null}',
                     b'{"action":"status","payload":{},"action":"backup"}',
                     b'{"action":"record","payload":{"kind":"note","data":{"x":NaN}}}',
                     b'{"action":"record","payload":{"kind":"note","data":{"x":1e999}}}'):
            code, _, data = self.request("POST", "/api", body, self.headers)
            self.assertEqual(code, 400)
            self.assertIn("error", json.loads(data))
        for key, value, expected in (("Content-Type", "text/plain", 415),
                                     ("Content-Encoding", "gzip", 400),
                                     ("Content-Length", str(oracle.BODY_LIMIT + 1), 413)):
            self.assertEqual(self.request("POST", "/api", b"", {**self.headers, key: value})[0],
                             expected)
        self.api("tradeLive", 400)
        self.assertEqual(self.api("status")["events"], 1)

    def test_paper_lifecycle_and_backup(self):
        state = self.api("status")
        self.assertEqual((state["price"], state["shares"], state["cash"]), (131.35, 0, 10000))
        preview = self.api("preview", side="buy", qty=1, thesis="Verify arithmetic", exit="Test")
        self.assertEqual(preview["cost"], 0.14)
        filled = self.api("confirm", token=preview["token"], approved=True)
        self.assertEqual((filled["shares"], filled["cash"]), (1, 9868.51))
        self.api("confirm", 400, token=preview["token"], approved=True)
        self.api("stop", stopped=True)
        self.api("preview", 400, side="buy", qty=1, thesis="Verify", exit="Test")
        self.assertEqual(self.api("status")["shares"], 1)
        self.assertEqual(self.api("events")["events"][0]["kind"], "deny")
        b = self.api("backup")
        self.assertEqual(b["head"], self.api("verify")["head"])
        self.assertTrue((self.service.core.path.parent / "backups" / b["name"]).is_file())

    @patch("kalshi._get")
    def test_kalshi_is_session_gated_and_separate_from_paper(self, get):
        before = self.api("status")
        payload = {"optIn": True, "series": "DEMO"}
        body = json.dumps({"action": "kalshi", "payload": payload}).encode()
        for key in ("Origin", "X-Oracle-Session"):
            headers = dict(self.headers)
            del headers[key]
            self.assertEqual(self.request("POST", "/api", body, headers)[0], 403)
        self.api("kalshi", 400, **payload, side="buy")
        self.api("kalshi", 400, series="DEMO")
        get.assert_not_called()
        get.return_value = {"markets": [], "cursor": ""}
        self.assertEqual(self.api("kalshi", **payload)["markets"], [])
        get.return_value = {"orderbook_fp": {"yes_dollars": [], "no_dollars": []}}
        self.assertEqual(self.api("kalshi", optIn=True, ticker="DEMO-1")["no"], [])
        get.side_effect = TimeoutError("internal failure")
        self.assertNotIn("internal failure", self.api("kalshi", 503, **payload)["error"])
        self.assertEqual(get.call_count, 3)
        self.assertEqual(self.api("status"), before)

    @patch("kalshi._get")
    def test_paper_orders_are_session_gated_and_use_their_own_ledger(self, get):
        main = self.api("status")["head"]
        home = self.service.core.path.parent
        self.assertFalse((home / "kalshi-paper.sqlite3").exists())
        for key in ("Origin", "X-Oracle-Session"):
            headers = dict(self.headers)
            del headers[key]
            body = b'{"action":"paperStatus","payload":{}}'
            self.assertEqual(self.request("POST", "/api", body, headers)[0], 403)
        self.assertEqual(self.api("paperStatus")["cash"], 10_000_000_000)
        self.assertTrue(self.api("paperStop", stopped=True)["stopped"])
        self.api("paperApprove", 400, id=2, approved=True, optIn=True)
        self.api("paperStatus", 400, home="/tmp")
        get.assert_not_called()
        self.assertEqual(self.api("status")["head"], main)

    @patch("kalshi.BalanceReader._request")
    def test_private_balance_requires_launch_flag_session_and_one_click(self, read):
        before = self.api("status")
        self.api("kalshiBalance", 403, optIn=True)
        self.assertNotIn(b"data-kalshi-balance", self.request("GET", "/")[2])
        self.service.balance = oracle.BalanceReader()
        self.assertIn(b"data-kalshi-balance", self.request("GET", "/")[2])
        body = b'{"action":"kalshiBalance","payload":{"optIn":true}}'
        for key in ("X-Oracle-Session", "Origin"):
            headers = self.headers.copy()
            del headers[key]
            self.assertEqual(self.request("POST", "/api", body, headers)[0], 403)
        self.api("kalshiVerify", 400, optIn=True)
        self.api("kalshiBalance", 400, optIn=True)
        self.api("kalshiBalance", 400, optIn=True, readOnlyConfirmed=False)
        self.api("kalshiBalance", 400, optIn=1, readOnlyConfirmed=True)
        self.api("kalshiBalance", 400, optIn=True, url="https://example.invalid")
        self.api("kalshiBalance", 400, optIn=True, readOnlyConfirmed=True, side="buy")
        read.assert_not_called()
        read.return_value = {"available": "111.0001", "portfolio": "22.2222",
                             "updated": None, "received": "2025-01-01T00:00:00+00:00"}
        self.assertEqual(self.api("kalshiBalance", optIn=True, readOnlyConfirmed=True), read.return_value)
        read.assert_called_once_with(False)
        self.assertEqual(before, self.api("status"))
        self.assertNotIn("111.0001", json.dumps(self.api("events")))
        for path in ("/kalshi.key", "/kalshi.key-id.txt", "/kalshi_balance.py"):
            self.assertEqual(self.request("GET", path)[0], 404)

    def test_shutdown_requires_private_mode_session_and_explicit_confirmation(self):
        self.api("shutdownOracle", 403, confirm="shutdown")
        self.service.balance = oracle.BalanceReader()
        body = b'{"action":"shutdownOracle","payload":{"confirm":"shutdown"}}'
        for key in ("X-Oracle-Session", "Origin"):
            headers = self.headers.copy()
            del headers[key]
            self.assertEqual(self.request("POST", "/api", body, headers)[0], 403)
        self.api("shutdownOracle", 403)
        self.api("shutdownOracle", 403, confirm="shutdown", extra=True)
        self.assertEqual(self.api("shutdownOracle", confirm="shutdown"), {"stopping": True})
        self.thread.join(3)
        self.assertFalse(self.thread.is_alive())

    def test_only_interpret_calls_optional_model(self):
        fake = types.ModuleType("council")
        fake.interpret = Mock(return_value={"state": "ABSTAIN"})
        with patch.dict(sys.modules, {"council": fake}):
            self.api("record", kind="note", data={"action": "interpret"})
            fake.interpret.assert_not_called()
            self.assertEqual(self.api("interpret", optIn=False), {"state": "ABSTAIN"})
            fake.interpret.assert_called_once_with({"optIn": False})
            self.assertEqual(self.api("status")["shares"], 0)

    def test_import_and_load(self):
        csv = ("date,open,high,low,close,volume\n2020-01-01,10,10,10,10,0\n"
               "2020-01-02,10,11,9,10.01,2\n")
        meta = self.api("import", raw=csv, name="Test", source="Made here",
                        license="In-house", asOf="2020-01-02")
        self.assertEqual(self.api("dataset", id=meta["id"])["raw"], csv)
        self.assertEqual(self.api("status")["price"], oracle.LAB_PRICE)


class LaunchTests(unittest.TestCase):
    def test_browser_fallback_and_storage_selection(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"ORACLE_HOME": d}), \
                patch.object(oracle.OracleServer, "serve_forever"):
            tokens = set()
            for no_browser, opened in ((True, True), (False, True), (False, False)):
                stdout = io.StringIO()
                argv = ["oracle.py", "--no-browser"] if no_browser else ["oracle.py"]
                if no_browser:
                    argv.extend(["--home", str(Path(d) / "explicit")])
                with patch.object(sys, "argv", argv), patch.object(
                        oracle.webbrowser, "open", return_value=opened) as browser, \
                        contextlib.redirect_stdout(stdout):
                    self.assertEqual(oracle.main(), 0)
                log = stdout.getvalue().strip()
                if no_browser:
                    browser.assert_not_called()
                    self.assertTrue((Path(d) / "explicit" / "oracle.sqlite3").exists())
                else:
                    browser.assert_called_once()
                    self.assertTrue((Path(d) / "oracle.sqlite3").exists())
                if no_browser or not opened:
                    self.assertRegex(log, r"^http://127\.0\.0\.1:\d+/#(?:[0-9a-f]{64})$")
                    tokens.add(log.split("#")[-1])
                else:
                    self.assertIsNone(re.search(r"[0-9a-f]{64}", log))
                    tokens.add(browser.call_args.args[0].split("#")[-1])
            self.assertEqual(len(tokens), 3)


if __name__ == "__main__":
    unittest.main()
