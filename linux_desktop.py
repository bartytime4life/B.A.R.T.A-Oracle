"""Linux single-instance launcher. No account data or session URL on disk or stdout."""
from __future__ import annotations

import errno
import hashlib
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import webbrowser

from connections import helper_env
from key_store import ERRORS

ROOT = Path(__file__).resolve().parent


def preflight() -> str:
    """Only the isolated helper has to open the saved key. An empty result means it is usable."""
    try:
        check = subprocess.run(
            [sys.executable, "-I", "-B", str(ROOT / "kalshi_balance.py")],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=30, env=helper_env())
    except (OSError, subprocess.SubprocessError):
        return ERRORS["failed"]
    if check.returncode:
        error = check.stderr.decode("utf-8", "replace").strip()
        return error if error in ERRORS.values() else ERRORS["failed"]
    return ""


def open_dashboard(url: str) -> bool:
    # Ask the desktop to open the URL in memory. No shell, logs or URL file.
    try:
        from gi.repository import Gio, GLib
    except ImportError:
        return webbrowser.open(url)
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        bus.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
                      "org.freedesktop.portal.OpenURI", "OpenURI",
                      GLib.Variant("(ssa{sv})", ("", url, {})), None,
                      Gio.DBusCallFlags.NONE, 5000, None)
        return True
    except GLib.Error:
        return webbrowser.open(url)


NEEDS_HELP = {  # Fixed words. The reason stays inside Oracle.
    "failed": ("Oracle’s work today needs a look", "Open Oracle to see what failed."),
    "missed": ("Oracle missed this week’s work", "Open Oracle to see why. A missed week is never filled in.")}


def notify(count: int):
    """A desktop note that decisions wait. No amounts, because others may see the screen."""
    _note(f"Oracle has {count} decision{'s' * (count != 1)} for you", "Open Oracle to approve or reject.")


def notify_help(kind: str):
    """A desktop note that the weekly work could not do its job."""
    _note(*NEEDS_HELP[kind])


def notify_need(title: str):
    """A desktop note about one line of the list on the first page. Its words are fixed and hold no amounts."""
    _note(title, "Open Oracle. The first page shows what to do.")


def _note(title: str, body: str):
    try:
        from gi.repository import Gio, GLib
        Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
            "org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications", "Notify",
            GLib.Variant("(susssasa{sv}i)", ("B.A.R.T.A Oracle", 0, "", title, body, [], {}, -1)),
            None, Gio.DBusCallFlags.NONE, 5000, None)
    except Exception:  # The page still shows it.
        print("The desktop note could not be shown.", file=sys.stderr)


def alert(message: str) -> int:
    print(message, file=sys.stderr)
    if not sys.stderr.isatty() and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        try:
            subprocess.Popen(["/usr/bin/zenity", "--error", "--title=B.A.R.T.A Oracle",
                              "--no-markup", "--text", message],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError:
            pass
    return 1


class _DesktopStop(Exception):
    """Leave the serve loop on its own thread and unwind server resources."""


def _address():
    return f"\0barta-oracle-kalshi-{os.geteuid()}"


def _ledger_id(home):
    return hashlib.sha256(os.fsencode(Path(home or ".").resolve())).digest()


def _command(identity, action):
    # Domain separation preserves the fixed-size legacy reopen message.
    return hashlib.sha256(b"oracle-control-v1:" + action.encode("ascii") + identity).digest()


def _same_owner(connection):
    raw = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
    return struct.unpack("iII", raw)[1] == os.geteuid()


def control(home, action):
    """Check or stop only this user's matching desktop server. Never start a server."""
    if sys.platform != "linux" or os.geteuid() == 0 or action not in ("status", "stop"):
        return 1
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
            peer.settimeout(15)
            try:
                peer.connect(_address())
            except ConnectionRefusedError:
                print("Oracle desktop is not running.")
                return 0
            if not _same_owner(peer):
                raise OSError
            peer.sendall(_command(_ledger_id(home), action))
            if peer.recv(1) != (b"R" if action == "status" else b"S"):
                raise OSError
        print("Oracle desktop is running." if action == "status" else "Oracle desktop stopped.")
        return 0
    except OSError:
        print("Could not confirm desktop state. Check the ledger choice and launcher version. "
              "Use Shut down Oracle in the dashboard if needed.", file=sys.stderr)
        return 1


class Activation:
    """Linux abstract socket, released by the kernel even after a crash.

    A second click asks the owner process to open its own dashboard. The only
    reply is a fixed acknowledgment. Never disclose the URL to another process.
    """
    def __init__(self, address):
        self.address = address
        self.listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.stop_reply = None

    def claim(self, home=None) -> bool:
        # Compare directories without passing a local path or session link.
        self.identity = _ledger_id(home)
        try:
            self.listener.bind(self.address)
        except OSError as error:
            if error.errno != errno.EADDRINUSE:
                raise
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
                peer.settimeout(15)
                peer.connect(self.address)
                if not _same_owner(peer):
                    raise OSError("Reopen failed.")
                peer.sendall(self.identity)
                if peer.recv(1) != b"Y":
                    raise OSError("Reopen failed.")
            return False
        self.listener.listen(4)
        self.listener.setblocking(False)
        return True

    def poll(self, url):
        try:
            connection, _ = self.listener.accept()
        except BlockingIOError:
            return
        with connection:
            try:
                connection.settimeout(0.5)
                request = connection.recv(32, socket.MSG_WAITALL) if _same_owner(connection) else None
                if request == _command(self.identity, "status"):
                    connection.sendall(b"R")
                elif request == _command(self.identity, "stop"):
                    self.stop_reply = connection.dup()
                    raise _DesktopStop
                else:
                    ok = request == self.identity and open_dashboard(url)
                    connection.sendall(b"Y" if ok else b"N")
            except OSError:
                pass


def run(args, server_type) -> int:
    if sys.platform != "linux" or os.geteuid() == 0:
        return alert(ERRORS["platform"])
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    from desktop_app import installed
    here = installed()
    activation = Activation(_address())
    try:
        with activation.listener:
            if not activation.claim(args.home):
                return 0
            if here:
                here.reopen()
            error = preflight()
            with server_type(args.home, args.port, kalshi_balance=True) as server:
                # A missing or unusable key turns off the private balance, not Oracle.
                server.balance_ready = not error
                # Finish outstanding requests before releasing the ledger.
                server.daemon_threads = False
                server.service_actions = lambda: activation.poll(server.launch_url)
                if here:
                    from updates import Updates
                    here.prove()
                    server.app = Updates(server, here)
                if not args.no_browser and not open_dashboard(server.launch_url):
                    return alert("Could not open the local browser. Check the default browser and try again.")
                print("Oracle is ready locally. Use Shut down Oracle to stop.", flush=True)
                server.serve_forever(poll_interval=0.25)
                return server.leaving
    except _DesktopStop:
        # Only acknowledge after the HTTP listener, ledger lock and activation socket close.
        try:
            activation.stop_reply.sendall(b"S")
        except OSError:
            pass
        return 0
    except (OSError, ValueError, subprocess.SubprocessError):
        if here and not here.state()["proven"]:
            return 1  # A new version did not open. The starter goes back to the old one, which tells the owner.
        return alert("Oracle could not start or reopen. Check the running session and local ledger.")
    finally:
        if activation.stop_reply is not None:
            activation.stop_reply.close()
