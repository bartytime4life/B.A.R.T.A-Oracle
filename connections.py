"""Server side of the Connections page. Holds no key and never receives one.

Separate helper processes do all key handling. This module starts them with fixed
arguments, accepts only fixed codes back, and passes plain status text to the page.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import threading

from key_store import ERRORS, PLACES, SERVICES

ROOT = Path(__file__).resolve().parent
SESSION = ("DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR")
DISPLAY = ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_CURRENT_DESKTOP", "XDG_DATA_DIRS")
WINDOW_FAILED = ("The key window could not open. Install python3-gi, gir1.2-gtk-4.0 and "
                 "python3-cryptography, then try again.")
FAILED = "The key could not be checked. Try again."


class Refused(Exception):
    """Only fixed messages cross the loopback API."""


def helper_env(*, window: bool = False) -> dict:
    """Pass a helper only what it needs to find the home folder and desktop session."""
    names = SESSION + (DISPLAY if window else ())
    return {"HOME": str(Path.home()), "PATH": os.defpath, "LANG": "C.UTF-8",
            **{name: os.environ[name] for name in names if name in os.environ}}


class Connections:
    def __init__(self):
        self._lock = threading.Lock()
        self._window = None
        self._notice = ""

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

    def _window_open(self) -> bool:
        if self._window is None:
            return False
        if self._window.poll() is None:
            return True
        with self._window.stdout as pipe:
            said = pipe.read(16)
        self._notice = {b"saved\n": "Key saved.", b"cancelled\n": "No change made."}.get(said, WINDOW_FAILED)
        self._window = None
        return False

    def dispatch(self, action: str, payload: dict) -> dict:
        """Accept only the exact fields each action needs, so no key can be sent."""
        extra = {"connections": {}, "connectionAdd": {}, "connectionMove": {"confirm": ("move",)},
                 "connectionRemove": {"confirm": ("remove",)}, "connectionChoose": {"use": PLACES}}[action]
        fields = {} if action == "connections" else {"service": tuple(SERVICES), **extra}
        if set(payload) != set(fields) or any(
                type(payload[k]) is not str or payload[k] not in allowed for k, allowed in fields.items()):
            raise ValueError("Unexpected connection request.")
        if not self._lock.acquire(timeout=35):
            raise Refused("Another key request is still running.")
        try:
            busy = self._window_open()
            if action != "connections":
                if busy:
                    raise Refused("Finish or close the key window first.")
                self._notice = ""
            if action == "connectionAdd":
                try:
                    self._window = subprocess.Popen(
                        [sys.executable, "-I", "-B", str(ROOT / "key_window.py")],
                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                        env=helper_env(window=True))
                except OSError:
                    raise Refused(WINDOW_FAILED) from None
                busy = True
            elif action == "connectionRemove":
                self._run("remove")
            elif action == "connectionMove":
                self._run("move")
            elif action == "connectionChoose":
                self._run("choose-" + payload["use"])
            if busy:
                return {"window": True, "notice": "", "services": []}
            return {"window": False, "notice": self._notice, "services": [
                {"service": "kalshi", "name": SERVICES["kalshi"], **self._status()}]}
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
