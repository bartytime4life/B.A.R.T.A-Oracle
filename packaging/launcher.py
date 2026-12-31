"""Starts the installed Oracle. This is the only program file the package owns, so it stays small.

Every version of Oracle lives in the user's own folder. This file reads which one to start, starts it, and
steps in only between two versions, or when a new one does not come up.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

PYTHON = ["/usr/bin/python3", "-E", "-s", "-B"]
BUNDLED = Path(os.environ.get("ORACLE_BUNDLE") or "/usr/share/barta-oracle") / "app"
FOLDER = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "barta-oracle"
SWITCH, UNINSTALL = 75, 76  # As in versions.py
PATIENCE = 180              # Seconds a new version has to open the records


def state():
    try:
        found = json.loads((FOLDER / "state.json").read_text(encoding="utf-8"))
        return found if type(found["current"]) is int and type(found["home"]) is str else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def say(words):
    print(words, file=sys.stderr)
    if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        subprocess.run(["/usr/bin/zenity", "--error", "--title=B.A.R.T.A Oracle", "--no-markup", "--width=460", f"--text={words}"],
                       stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def step(app, name):
    """Run one step of a version. Its answer is one line of JSON."""
    done = subprocess.run([*PYTHON, str(app / "desktop_app.py"), name], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, check=False)
    try:
        return json.loads(done.stdout.decode().strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"problem": "Oracle could not start. Install it again. Your records are not touched by that."}


def slot(number):
    return FOLDER / "versions" / str(number)


def run(now, options):
    """Start one version and wait for it. A new version that does not open the records in time is closed."""
    child = subprocess.Popen([*PYTHON, str(slot(now["current"]) / "oracle.py"), "--kalshi-balance", "--home", now["home"], *options],
                             stdin=subprocess.DEVNULL)
    until = time.monotonic() + PATIENCE
    while True:
        try:
            return child.wait(1)
        except subprocess.TimeoutExpired:
            if time.monotonic() > until and not state().get("proven", True):
                child.terminate()


def main():
    if sys.platform != "linux" or os.geteuid() == 0:
        return "Run Oracle as your normal Linux desktop user."
    options = ["--no-browser"] if sys.argv[1:] == ["--no-browser"] else []
    if not state():
        found = step(BUNDLED, "first")
        if "problem" in found:
            return found["problem"]
        if found["start"] is None:
            return None
    while True:
        now = state()
        if not (slot(now["current"]) / "oracle.py").is_file():
            found = step(BUNDLED, "repair")
            if "problem" in found:
                return found["problem"]
            now = state()
        code = run(now, options)
        if code and not state().get("proven", True):  # The new version closed before it opened the records.
            if state()["previous"] is None:
                return "Oracle could not open. Your records are safe. Install the newest package again."
            found = step(slot(state()["previous"]), "recover")
            if "problem" in found:
                return found["problem"]
        elif code == SWITCH:
            found = step(slot(now["current"]), "switch")
            if "problem" in found:
                say(found["problem"])
        elif code == UNINSTALL:
            found = step(slot(now["current"]), "uninstall")
            if "problem" not in found:
                return None
            say(found["problem"])
            if not (slot(now["current"]) / "oracle.py").is_file():
                return None
        else:
            return None
        options = []  # Show the owner how it went.


if __name__ == "__main__":
    problem = main()
    if problem:
        say(problem)
        raise SystemExit(1)
