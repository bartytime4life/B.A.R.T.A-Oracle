"""Run Oracle on one loopback port with a fresh, process-local session."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import json
import math
import os
import re
import secrets
import socket
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from adapters import LocalPaper
from practice_orders import Practice
from arena import Arena
from asking import Asking
from automatic import Automatic
from discovery import dashboard
from fx_history import read as read_ecb
from core import Core
from storage import exclusive_ledger, ledger_home
from connections import Connections, Refused, helper_env
from kalshi import BalanceReader, KalshiReader, Unavailable as KalshiUnavailable
from kalshi_links import Forecasts
from kalshi_paper import PaperOrders
from looking_back import LookingBack
from moves import Moves
from odds import Odds
from news import NewsDesk, Unavailable as NewsUnavailable
from evening import Evening
from needs import NAMES, Needs
from reading import Reading
from reading_ai import read as read_article
from record_copies import Copies
from stock_feed import Alpaca, Eodhd, history
from stock_job import Job
from stock_paper import StockPaper
from strategies import Strategies
from stock_public import Public

WEB = Path(__file__).resolve().parent / "web"
LAB_PRICE = 131.35  # Quant.demo(42), synthetic close on 2025-06-13
HOST = "127.0.0.1"
BODY_LIMIT = 8 * 1024 * 1024
STATIC = {
    "/": "index.html",
    "/index.html": "index.html",
    "/contract_math.js": "contract_math.js",
    "/forward55.js": "forward55.js",
    "/event_desk.js": "event_desk.js",
    "/cpi.js": "cpi.js",
    "/research.js": "research.js",
    "/kalshi.js": "kalshi.js",
    "/kalshi_paper.js": "kalshi_paper.js",
    "/managed.js": "managed.js",
    "/decisions.js": "decisions.js",
    "/arena.js": "arena.js",
    "/letter.js": "letter.js",
    "/connections.js": "connections.js",
    "/settings.js": "settings.js",
    "/news.js": "news.js",
    "/reading.js": "reading.js",
    "/moves.js": "moves.js",
    "/strategies.js": "strategies.js",
    "/odds.js": "odds.js",
    "/picture.js": "picture.js",
    "/physical.js": "physical.js",
    "/quarterly.js": "quarterly.js",
    "/surveillance.js": "surveillance.js",
    "/timing.js": "timing.js",
    "/allocation.js": "allocation.js",
    "/payroll.js": "payroll.js",
    "/economic.js": "economic.js",
    "/statement16.js": "statement16.js",
    "/ghost.js": "ghost.js",
    "/chronology.js": "chronology.js",
    "/population.js": "population.js",
    "/trajectory.js": "trajectory.js",
    "/proof.js": "proof.js",
    "/reconstruction.js": "reconstruction.js",
    "/xray.js": "xray.js",
    "/coverage.js": "coverage.js",
    "/recovery.js": "recovery.js",
    "/rollover.js": "rollover.js",
    "/policy.js": "policy.js",
    "/macro.js": "macro.js",
    "/radar.js": "radar.js",
    "/app.js": "app.js",
    "/science.js": "science.js",
    "/ecb.js": "ecb.js",
    "/regimes.js": "regimes.js",
    "/quant.js": "quant.js",
    "/treasury.js": "treasury.js",
    "/styles.css": "styles.css",
    "/fonts/i400.woff": "fonts/i400.woff",
    "/fonts/i700.woff": "fonts/i700.woff",
}
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".woff": "font/woff"}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "font-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "form-action 'none'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'")


def _object(pairs: list) -> dict:
    values = dict(pairs)
    if len(pairs) != len(values):
        raise ValueError("Duplicate JSON keys.")
    return values


def _number(s: str) -> float:
    result = float(s)
    if not math.isfinite(result):
        raise ValueError("Expected a finite number.")
    return result


def _parse(data: bytes) -> tuple[str, dict]:
    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=_object,
                           parse_constant=_number, parse_float=_number)
    except (ValueError, RecursionError):
        raise ValueError("Invalid UTF-8 JSON document.") from None
    if (type(value) is not dict or set(value) != {"action", "payload"} or
            type(value["action"]) is not str or type(value["payload"]) is not dict):
        raise ValueError("Expected an action string and a payload object.")
    return value["action"], value["payload"]


class Handler(BaseHTTPRequestHandler):
    """Static files contain no private data. All state access requires a session."""
    server_version = "Oracle"
    sys_version = ""
    default_request_version = "HTTP/1.0"  # Python 3.12 would answer a broken version without headers
    unread = True  # The request body has not been read yet

    def log_message(self, *args: Any) -> None:
        # Do not print request paths, text, tokens, or financial records.
        pass

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(10)

    def parse_request(self) -> bool:
        """Refuse a line that is not a method, a path and a version. Some Python versions answer it without headers."""
        self.requestline = str(self.raw_requestline, "iso-8859-1").rstrip("\r\n")
        if len(self.requestline.split()) != 3:
            self.request_version = self.command = ""
            self.send_error(400)
            return False
        return super().parse_request()

    def _send(self, status: int, mime: str, content: bytes) -> None:
        self.close_connection = True
        self.send_response(status)
        for name, value in {
            "Content-Type": mime,
            "Content-Length": str(len(content)),
            "Cache-Control": "no-store",
            "Content-Security-Policy": CSP,
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Referrer-Policy": "no-referrer",
            "Connection": "close",
        }.items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    def _json(self, status: int, data: dict) -> None:
        self._send(status, "application/json; charset=utf-8",
                   json.dumps(data, separators=(",", ":"), allow_nan=False).encode("utf-8"))

    def _error(self, status: int, message: str) -> None:
        self._json(status, {"error": message})
        if self.command == "POST" and self.unread:
            self._drain()

    def send_error(self, code, message=None, explain=None) -> None:
        """Refusals the library writes itself, such as for an unknown method, get the same headers."""
        self.command = getattr(self, "command", None)
        self._json(code, {"error": "Request refused."})

    def _drain(self) -> None:
        """Take in a refused request's body, unused. Closing on unread data can make Windows drop the reply."""
        try:
            self.connection.shutdown(socket.SHUT_WR)
            until, left = time.monotonic() + 1, BODY_LIMIT
            while left > 0 and (wait := until - time.monotonic()) > 0:
                self.connection.settimeout(wait)
                part = self.connection.recv(65536)
                if not part:
                    return
                left -= len(part)
        except OSError:
            pass

    def _local(self) -> bool:
        if self.headers.get_all("Host") != [self.server.authority]:
            self._error(403, "Local host required.")
            return False
        return True

    def do_GET(self) -> None:
        if not self._local():
            return
        if self.path == "/equitai.js":
            return self._send(200, TYPES[".js"], self.server.scores)
        filename = STATIC.get(self.path)
        if not filename:
            self._error(404, "Resource unavailable.")
            return
        path = WEB / filename
        try:
            content = path.read_bytes()
        except OSError:
            self._error(404, "Asset missing. Check the installation.")
            return
        if filename == "index.html" and self.server.balance is not None:
            key = b"ready" if self.server.balance_ready else b"off"
            menu = b"short" if self.server.automatic is not None and not self.server.automatic.full() else b"full"
            content = content.replace(b"<body>", b'<body data-kalshi-balance="yes" data-menu="' + menu + b'" data-kalshi-key="' + key + b'">', 1)
        self._send(200, TYPES[path.suffix], content)

    do_HEAD = do_GET

    def do_OPTIONS(self) -> None:
        self._error(405, "Cross-origin requests are disabled.")

    def do_POST(self) -> None:
        if not self._local():
            return
        if self.path != "/api":
            self._error(404, "Resource unavailable.")
            return
        sessions = self.headers.get_all("X-Oracle-Session", [])
        if (self.headers.get_all("Origin") != [self.server.origin] or len(sessions) != 1
                or not sessions[0].isascii() or
                not secrets.compare_digest(sessions[0], self.server.token)):
            self._error(403, "Open the current local launch link to start a session.")
            return
        content_types = self.headers.get_all("Content-Type", [])
        if (len(content_types) != 1 or not re.fullmatch(
                r'application/json(?:\s*;\s*charset=(?:"utf-8"|utf-8))?', content_types[0], re.I)):
            self._error(415, "Use application/json in UTF-8.")
            return
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or "Content-Encoding" in self.headers
                or len(lengths) != 1 or not re.fullmatch("[0-9]{1,12}", lengths[0])):
            self._error(400, "A single unencoded request body with a byte length is required.")
            return
        length = int(lengths[0])
        if length > BODY_LIMIT:
            self._error(413, "Request exceeds the 8 MiB limit.")
            return
        try:
            self.unread = False
            data = self.rfile.read(length)
            if len(data) != length:
                raise ValueError("Incomplete request.")
            action, payload = _parse(data)
            if action == "kalshi":
                result = self.server.kalshi.read(payload)
            elif action in PaperOrders.ACTIONS:
                result = self.server.orders.dispatch(action, payload)
            elif action in StockPaper.ACTIONS:
                desk = self.server.managed
                if payload.pop("prices", "invented") == "real":  # Its own account and ledger
                    desk = self.server.market
                    if desk is None:
                        return self._error(403, "Real prices are only available in the Linux desktop app.")
                result = desk.dispatch(action, payload)
                if desk is self.server.market:
                    result = self.server.practice.after(action, payload, result)
            elif action in ("evening", "eveningSwitch"):
                if self.server.evening is None:
                    return self._error(403, "The evening switch is only available in the Linux desktop app.")
                result = self.server.evening.dispatch(action, payload)
            elif action in Practice.ACTIONS:
                if self.server.practice is None:
                    return self._error(403, "The connection to Alpaca is only available in the Linux desktop app.")
                result = self.server.practice.dispatch(action, payload)
            elif action in ("needs", "needsSeen"):
                if self.server.needs is None:
                    return self._error(403, "This list is only available in the Linux desktop app.")
                result = self.server.needs.dispatch(action, payload)
            elif action == "askOracle":
                result = self.server.asking.dispatch(action, payload)
            elif action in LookingBack.ACTIONS:
                result = self.server.back.dispatch(action, payload)
            elif action in Arena.ACTIONS:
                if self.server.arena is None:
                    return self._error(403, "The practice arena is only available in the Linux desktop app.")
                result = self.server.arena.dispatch(action, payload)
            elif action in ("recordCopies", "recordCopyFolder", "recordCopyAgain", "recordRestore"):
                if self.server.copies is None:
                    return self._error(403, "Copies on another drive are only available in the Linux desktop app.")
                result = self.server.copies.dispatch(action, payload)
            elif action in Automatic.ACTIONS:
                if self.server.automatic is None:
                    return self._error(403, "This page is only available in the Linux desktop app.")
                result = self.server.automatic.dispatch(action, payload)
            elif action in Strategies.ACTIONS:
                result = self.server.strategies.dispatch(action, payload)
            elif action in Odds.ACTIONS:
                result = self.server.odds.dispatch(action, payload)
            elif action in Moves.ACTIONS:
                result = self.server.moves.dispatch(action, payload)
            elif action in Reading.ACTIONS:
                result = self.server.reading.dispatch(action, payload)
            elif action in NewsDesk.ACTIONS:
                result = self.server.news.dispatch(action, payload)
            elif action in ("kalshiBalance", "kalshiVerify"):
                if self.server.balance is None:
                    return self._error(403, "Private balance access is off for this session.")
                if not self.server.balance_ready:
                    return self._error(403, "Private balance is off. Open Connections to check the key.")
                try:
                    result = self.server.balance.read(payload, verify_only=action == "kalshiVerify")
                except KalshiUnavailable as exc:
                    if self.server.needs is not None:
                        self.server.needs.heard("kalshi", str(exc))
                    raise
                if self.server.needs is not None:
                    self.server.needs.heard("kalshi")
            elif action in ("connections", "connectionAdd", "connectionRemove", "connectionMove",
                            "connectionChoose", "connectionCheck"):
                if self.server.connections is None:
                    return self._error(403, "Key setup is only available in the Linux desktop app.")
                result = self.server.connections.dispatch(action, payload)
                if result["services"]:
                    self.server.balance_ready = result["services"][0]["state"] == "saved"
            elif re.fullmatch("app[A-Z][a-z]+", action):
                if self.server.app is None:
                    if (action, payload) != ("appStatus", {}):
                        return self._error(403, "This copy was not installed from the Oracle package.")
                    result = {"installed": False}
                elif action not in self.server.app.ACTIONS:
                    raise ValueError("Unknown action.")
                else:
                    result = self.server.app.dispatch(action, payload)
            elif action == "shutdownOracle":
                if self.server.balance is None or payload != {"confirm": "shutdown"}:
                    return self._error(403, "Confirm shutdown in the private dashboard.")
                try:
                    self._json(200, {"stopping": True})
                finally:
                    # This handler runs on a worker, separate from serve_forever.
                    self.server.shutdown()
                return
            elif action == "fleetReport" and payload == {}:
                from fleet_watch import report
                result = report(self.server.fleet_home)
            elif action == "fleetUpdate" and payload == {"optIn": True}:
                from fleet_watch import Unavailable, update
                try:
                    result = update(self.server.fleet_home)
                except Unavailable as exc:
                    return self._error(503, str(exc))
            elif action == "field55":
                from field55 import api
                try:
                    result = api(self.server.fleet_home,payload)
                except Exception:
                    return self._error(400, "Research operation unavailable. Check the timer, clock, storage and receipt integrity.")
            elif action == "forwardReview":
                from council import forward_review
                result = forward_review(payload)
            elif action == "eventReview":
                from council import event_review
                result = event_review(payload)
            elif action == "interpret":
                from council import interpret
                result = interpret(payload)
            elif action in LocalPaper.ACTIONS:
                result = self.server.paper.dispatch(action, payload)
            else:
                result = self.server.core.dispatch(action, payload)
            self._json(200, result)
        except (ConnectionError, TimeoutError):
            return
        except (Refused, NewsUnavailable) as exc:
            self._error(503, str(exc))
        except KalshiUnavailable as exc:
            if action in ("kalshiVerify", "kalshiBalance") and self.server.balance is not None:
                delay = self.server.balance.cooldown()
                if type(delay) is int and 0 < delay <= 60:
                    return self._json(503, {"error": str(exc), "retryAfter": delay})
            self._error(503, str(exc))
        except ValueError as exc:
            self._error(400, str(exc))
        except Exception as exc:
            print(f"Oracle local request failed ({type(exc).__name__}).", file=sys.stderr)
            self._error(500, "Local processing failed. Check installation and storage.")


class OracleServer(ThreadingHTTPServer):
    def __init__(self, home: Path, port: int = 0, *, kalshi_balance: bool = False):
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError("Port must be between 0 and 65535.")
        self.scores, unavailable = dashboard()
        for study, reason in sorted(unavailable.items()):
            print(f"Study unavailable: {study} ({reason}). Its page is off. "
                  "Restore the original files to use it.", file=sys.stderr)
        read_ecb()
        super().__init__((HOST, port), Handler)
        try:
            self.authority = f"{HOST}:{self.server_port}"
            self.origin = f"http://{self.authority}"
            self.token = secrets.token_hex(32)
            self.launch_url = f"{self.origin}/#{self.token}"
            self.fleet_home = Path(home).expanduser()
            self.kalshi = KalshiReader()
            self.orders = PaperOrders(
                self.fleet_home, self.kalshi,
                Forecasts(self.fleet_home, lambda: self.core.dispatch("forwardReport", {})["rows"]))
            self.news = NewsDesk(self.fleet_home)
            public = Public(self.news.announced)
            self.managed = StockPaper(self.fleet_home, public=public)
            self.market = StockPaper(self.fleet_home, Alpaca(helper_env), public=public,
                                     study=Eodhd(helper_env)) if kalshi_balance is True else None
            self.practice = Practice(self.fleet_home, lambda: self.market.dispatch("managedStatus", {}), env=helper_env) if kalshi_balance is True else None
            self.arena = Arena(self.fleet_home, busy=lambda: self.market.live is not None) if kalshi_balance is True else None
            self.copies = Copies(self) if kalshi_balance is True else None
            self.evening = Evening(self) if kalshi_balance is True else None
            self.needs = None
            self.automatic = Automatic(self) if kalshi_balance is True else None
            # For reading only. Nothing below hands it to the accounts, the arena or their AI.
            self.reading = Reading(self.fleet_home, self.news, self._occupied, ai=read_article)
            self.strategies = Strategies((lambda symbols: history(symbols, helper_env, longer=True)) if kalshi_balance is True else None)
            self.moves = Moves(self.news, self.reading, (lambda symbols: history(symbols, helper_env)) if kalshi_balance is True else None)
            self.odds = Odds(KalshiReader(), self.moves, (lambda symbols: history(symbols, helper_env)) if kalshi_balance is True else None)
            self.asking, self.back = Asking(self), LookingBack(self)
            self.job = None  # Set by serve_forever, so a server that never runs starts no work.
            self.balance = BalanceReader() if kalshi_balance is True else None
            self.connections = Connections() if kalshi_balance is True else None
            if kalshi_balance is True:
                import stock_feed
                from linux_desktop import notify_need
                self.needs = Needs(self, notify_need)
                stock_feed.heard = self.needs.heard
                self.connections.changed = lambda service: service in NAMES and self.needs.heard(service)
            self.balance_ready = True
            self.app = None  # Updates and settings of the installed app. The desktop start sets it.
            self.leaving = 0  # The code this program ends with. The starter of the installed app reads it.
            self._resources = ExitStack()
            self._resources.enter_context(exclusive_ledger(self.fleet_home))
            self.core = Core(self.fleet_home / "oracle.sqlite3", LAB_PRICE)
            self.paper = LocalPaper(self.core, LAB_PRICE)
        except Exception:
            self.server_close()
            raise

    def _occupied(self) -> bool:
        """Whether the weekly work or the arena uses the computer. Articles wait for both."""
        return self.market is not None and (self.market.live is not None or self.arena._working.locked())

    def serve_forever(self, poll_interval=0.5) -> None:
        if self.market is not None:
            from linux_desktop import notify, notify_help
            self.job = Job(self.market, notify, notify_help)
            self.job.start()
            self.copies.start()
            self.needs.start()
            self.evening.start()
            self.arena.start()
        self.reading.start()
        if self.app is not None:
            self.app.start()
        super().serve_forever(poll_interval)

    def server_close(self) -> None:
        if getattr(self, "app", None) is not None:
            self.app.close()
        if getattr(self, "job", None) is not None:
            self.job.close()
        if getattr(self, "copies", None) is not None:
            self.copies.close()
        if getattr(self, "evening", None) is not None:
            self.evening.close()
        if getattr(self, "needs", None) is not None:
            self.needs.close()
        if getattr(self, "arena", None) is not None:
            self.arena.close()
        if getattr(self, "reading", None) is not None:
            self.reading.close()
        super().server_close()
        if getattr(self, "connections", None) is not None:
            self.connections.close()
        if hasattr(self, "orders"):
            self.orders.close()
        if hasattr(self, "managed"):
            self.managed.close()
        if getattr(self, "market", None) is not None:
            self.market.close()
        try:
            if hasattr(self, "core"):
                self.core.close()
                del self.core
        finally:
            if hasattr(self, "_resources"):
                self._resources.close()

    def handle_error(self, request, client_address) -> None:
        print("Oracle local connection ended unexpectedly.", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description="Start the Oracle local research workspace.")
    parser.add_argument("--port", type=int, default=0, help="Loopback port, 0 selects a free port")
    parser.add_argument("--home", type=Path,
                        help="Override the paper ledger directory")
    parser.add_argument("--no-browser", action="store_true", help="Skip opening a browser. Only the standard launcher prints a link.")
    parser.add_argument("--kalshi-balance", action="store_true",
                        help="Enable manual production balance reads for this Linux session")
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument("--status", action="store_true", help="Check the matching Linux desktop server")
    controls.add_argument("--stop", action="store_true", help="Stop the matching Linux desktop server")
    args = parser.parse_args()
    if (args.stop or args.status) and not args.kalshi_balance:
        parser.error("Use Start-Kalshi.sh for desktop controls.")
    try:
        args.home = ledger_home(args.home)
    except (ValueError, OSError) as error:
        message = str(error) if isinstance(error, ValueError) else "Check local storage access."
        if args.kalshi_balance:
            from linux_desktop import alert
            return alert(message)
        parser.error(message)
    try:
        if args.kalshi_balance:
            if args.stop or args.status:
                from linux_desktop import control
                return control(args.home, "stop" if args.stop else "status")
            from linux_desktop import run
            return run(args, OracleServer)
        with OracleServer(args.home, args.port) as server:
            opened = False
            if not args.no_browser:
                try:
                    opened = webbrowser.open(server.launch_url)
                except (OSError, webbrowser.Error):
                    pass
            if not opened:
                print(server.launch_url, flush=True)
            else:
                print("Oracle is running locally. Press Ctrl+C to stop.", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
