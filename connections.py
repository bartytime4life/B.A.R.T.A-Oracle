"""Server side of the Connections page. Holds no key and never receives one.

Separate helper processes do all key handling and take the SEC contact. This module starts them with fixed
arguments, accepts only fixed codes back, and passes plain status text to the page.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import threading

from key_store import ERRORS, Failure, PLACES, SERVICES, SYSTEM_STORE
import sec_contact
import stock_feed

ROOT = Path(__file__).resolve().parent
SESSION = ("DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR")
DISPLAY = ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_CURRENT_DESKTOP", "XDG_DATA_DIRS")
# What Windows itself needs to start a program. None of it is about keys.
WINDOWS_BASE = ("SYSTEMROOT", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP")
WINDOW_FAILED = ("The setup window could not open. Install Python from python.org, which includes Tk, then try again."
                 if SYSTEM_STORE else
                 "The setup window could not open. Install python3-gi, gir1.2-gtk-4.0 and "
                 "python3-cryptography, then try again.")
FAILED = "The key could not be checked. Try again."
CONTACT_FAILED = "The SEC contact could not be removed. Try again."
WINDOWS = {"kalshi": "key_window.py", "sec": "contact_window.py", "alpaca": "stock_key_window.py",
           "eodhd": "stock_key_window.py"}
if SYSTEM_STORE:  # GTK is for Linux. Windows and Mac get the Tk window, and have no private file for the SEC contact.
    WINDOWS = dict.fromkeys(("kalshi", "alpaca", "eodhd"), "tk_key_window.py")
SAVED = {"kalshi": "Key saved.", "sec": "SEC contact saved.", "alpaca": "Paper key saved.", "eodhd": "EODHD key saved."}
STOCKS = {"alpaca": "Alpaca paper account", "eodhd": "EODHD, prices for the AI"}


class Refused(Exception):
    """Only fixed messages cross the loopback API."""


def helper_env(*, window: bool = False) -> dict:
    """Pass a helper only what it needs to find the home folder and desktop session."""
    names = WINDOWS_BASE if sys.platform == "win32" else SESSION + (DISPLAY if window else ())
    return {"HOME": str(Path.home()), "PATH": os.defpath, "LANG": "C.UTF-8",
            **{name: os.environ[name] for name in names if name in os.environ}}


class Connections:
    def __init__(self):
        self._lock = threading.Lock()
        self._window = None
        self._notice = ""
        self._saved, self._service = "Key saved.", ""
        self.changed = lambda service: None  # The desktop app hears which key was replaced or removed.

    def _run(self, command: str) -> dict:
        try:
            done = subprocess.run(
                [sys.executable, "-I", "-B", str(ROOT / "key_store.py"), command],
                stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=False, env=helper_env())
            if done.returncode:
                raise Refused(ERRORS.get(done.stderr.decode("ascii", "replace").strip(), FAILED))
            result = json.loads(done.stdout)
        except (subprocess.SubprocessError, OSError, ValueError):
            raise Refused(FAILED) from None
        if type(result) is not dict:
            raise Refused(FAILED)
        return result

    def _status(self) -> dict:
        try:
            raw = self._run("status")
            code, where, copies, movable = (raw.get(k) for k in ("code", "where", "copies", "movable"))
            if (code != "saved" and code not in ERRORS or where not in (None, *PLACES)
                    or type(copies) is not list or any(c not in PLACES for c in copies)
                    or type(movable) is not bool):
                raise Refused(FAILED)
        except Refused as refused:
            return {"state": "attention", "message": str(refused), "where": None,
                    "copies": [], "movable": False}
        state = code if code in ("saved", "none") else "attention"
        return {"state": state, "message": "" if state != "attention" else ERRORS[code],
                "where": where, "copies": copies, "movable": movable}

    @staticmethod
    def _contact() -> dict:
        found = sec_contact.state()
        return {"state": found["code"] if found["code"] in ("saved", "none") else "attention",
                "message": found["message"], "where": found["where"], "copies": [], "movable": False}

    @staticmethod
    def _stock(service, command) -> dict:
        try:
            return stock_feed.ask(service, command, env=helper_env())
        except ValueError as problem:
            raise Refused(str(problem)) from None

    def _stock_key(self, service) -> dict:
        errors = stock_feed.HELPERS[service]
        try:
            state, message = "saved" if self._stock(service, "status") == {"code": "saved"} else "attention", errors["failed"]
        except Refused as refused:
            state, message = "none" if str(refused) == errors["none"] else "attention", str(refused)
        return {"state": state, "message": message if state == "attention" else "",
                "where": "store" if state == "saved" else None, "copies": [], "movable": False}

    def _window_open(self) -> bool:
        if self._window is None:
            return False
        if self._window.poll() is None:
            return True
        with self._window.stdout as pipe:
            said = pipe.read(16)
        if said == b"saved\n":
            self.changed(self._service)
        self._notice = {b"saved\n": self._saved, b"cancelled\n": "No change made."}.get(said, WINDOW_FAILED)
        self._window = None
        return False

    def dispatch(self, action: str, payload: dict) -> dict:
        """Accept only the exact fields each action needs, so no key can be sent."""
        extra = {"connections": {}, "connectionAdd": {}, "connectionMove": {"confirm": ("move",)},
                 "connectionRemove": {"confirm": ("remove",)}, "connectionChoose": {"use": PLACES},
                 "connectionCheck": {}}[action]
        services = {"connectionCheck": tuple(STOCKS), "connectionMove": ("kalshi",),
                    "connectionChoose": ("kalshi",)}.get(action, tuple(WINDOWS))
        fields = {} if action == "connections" else {"service": services, **extra}
        if set(payload) != set(fields) or any(
                type(payload[k]) is not str or payload[k] not in allowed for k, allowed in fields.items()):
            raise ValueError("Unexpected connection request.")
        if not self._lock.acquire(timeout=35):
            raise Refused("Another key request is still running.")
        try:
            busy = self._window_open()
            if action != "connections":
                if busy:
                    raise Refused("Finish or close the setup window first.")
                self._notice = ""
            if action == "connectionAdd":
                try:
                    self._window = subprocess.Popen(
                        [sys.executable, "-I", "-B", str(ROOT / WINDOWS[payload["service"]]),
                         *([payload["service"]] if SYSTEM_STORE or payload["service"] in STOCKS else [])],
                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                        env=helper_env(window=True))
                except OSError:
                    raise Refused(WINDOW_FAILED) from None
                busy = True
                self._saved, self._service = SAVED[payload["service"]], payload["service"]
            elif action == "connectionRemove" and payload["service"] == "sec":
                try:
                    sec_contact.remove()
                except Failure as failure:
                    raise Refused(sec_contact.MESSAGES.get(str(failure), CONTACT_FAILED)) from None
            elif action == "connectionCheck":
                self._stock(payload["service"], "verify")
                self._notice = f"{SERVICES[payload['service']].split()[0]} accepted the key."
            elif action == "connectionRemove" and payload["service"] in STOCKS:
                self._stock(payload["service"], "remove")
            elif action == "connectionRemove":
                self._run("remove")
                self.changed("kalshi")
            elif action == "connectionMove":
                self._run("move")
            elif action == "connectionChoose":
                self._run("choose-" + payload["use"])
            if busy:
                return {"window": True, "notice": "", "services": []}
            return {"window": False, "notice": self._notice, "services": [
                {"service": "kalshi", "name": SERVICES["kalshi"], **self._status()},
                *({"service": key, "name": name, **self._stock_key(key)} for key, name in STOCKS.items()),
                *([] if SYSTEM_STORE else [{"service": "sec", "name": "SEC contact", **self._contact()}])]}
        finally:
            self._lock.release()

    def close(self):
        """Do not leave a key window behind when Oracle stops."""
        window, self._window = self._window, None
        if window is not None:
            window.terminate()
            try:
                window.wait(5)
            except subprocess.TimeoutExpired:
                window.kill()
                window.wait()
            window.stdout.close()
