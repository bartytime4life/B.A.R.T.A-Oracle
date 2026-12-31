"""The installed Oracle: first opening, menu and login entries, and the steps between two versions.

The small starter in /usr/lib/barta-oracle runs these commands. Each prints one line of JSON.
Nothing here runs in a copy of the code that was downloaded with Git.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shlex
import shutil
import socket
import subprocess
import sys

from versions import ROOT, Problem, Versions, holding, inspect, label, need, read_folder, timer_uses, write_safely

COMMAND, PACKAGE = "/usr/bin/barta-oracle", "barta-oracle"
MARKER = "X-BARTA-Oracle-Launcher=true"
LOGIN = "BARTA-Oracle.desktop"
OURS = ("Start-Kalshi.sh", "Start-Oracle.command", "oracle.py", COMMAND)
TITLE = "--title=B.A.R.T.A Oracle"


def installed() -> Versions | None:
    """The version folders, if this code runs from one of them."""
    versions = Versions()
    return versions if ROOT.parent == versions.slots.resolve() and versions.state() else None


# Windows

def window(*options) -> str | None:
    """What the owner chose, or None if the window was closed."""
    done = subprocess.run(["/usr/bin/zenity", TITLE, *options], stdin=subprocess.DEVNULL, capture_output=True, check=False)
    return done.stdout.decode().strip() if done.returncode == 0 else None


# Entries in the app menu, on the desktop and at login

def config_folder() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def login_entry() -> Path:
    return config_folder() / "autostart" / LOGIN


def _command(text) -> list:
    """The command of a desktop entry, or nothing if it can't be read."""
    line = next((row[5:] for row in text.splitlines() if row.startswith("Exec=")), "")
    try:
        return shlex.split(line.replace("\\\\", "\\").replace("\\$", "$").replace("\\`", "`").replace("%%", "%"))
    except ValueError:
        return []


def old_entries() -> dict:
    """{entry: its command} for every Oracle entry this user has, whichever way it was made."""
    from install_desktop import desktop
    found = {}
    for folder in (config_folder() / "autostart", Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications",
                   desktop()):
        for path in sorted(folder.glob("*.desktop")) if folder.is_dir() else ():
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            command = _command(text)
            if (MARKER in text.splitlines() or "oracle" in path.name.lower()) and any(Path(part).name == Path(o).name for part in command for o in OURS):
                found[path] = command
    return found


def starts_at_login() -> bool:
    try:
        return MARKER in login_entry().read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return False


def start_at_login(on):
    target = login_entry()
    if not on:
        if starts_at_login():
            target.unlink()
        return
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # TryExec makes the desktop skip this entry once the program is gone.
    lines = ["[Desktop Entry]", "Type=Application", "Version=1.0", MARKER, "Name=B.A.R.T.A Oracle",
             "Comment=Start Oracle quietly, so the weekly work runs with no window open",
             f"Exec={COMMAND} --no-browser", f"TryExec={COMMAND}", "Terminal=false"]
    new = target.with_name("." + target.name)
    new.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(new, target)


# First opening

def running() -> bool:
    from linux_desktop import _address
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
        try:
            peer.connect(_address())
            return True
        except OSError:
            return False


def candidates(versions, entries) -> list:
    """Folders on this computer that hold Oracle records."""
    places = [Path.home() / ".barta-oracle"]
    try:
        places.insert(0, Path(json.loads((versions.folder / "kept.json").read_text(encoding="utf-8"))["home"]))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if os.environ.get("ORACLE_HOME"):
        places.append(Path(os.environ["ORACLE_HOME"]))
    for command in entries.values():
        if "--home" in command[:-1]:
            places.append(Path(command[command.index("--home") + 1]))
        places += [Path(part).parent.parent / ".oracle-local" for part in command if Path(part).name in OURS]
    found = []
    for place in places:
        place = place.expanduser()
        if place.is_absolute() and (place / "oracle.sqlite3").is_file() and place.resolve() not in found:
            found.append(place.resolve())
    return found


def choose(found) -> Path | None:
    """Ask before using records that are already here. Never start a second set without saying so."""
    if not found:
        return Path.home() / ".barta-oracle"
    if len(found) == 1:
        yes = window("--question", "--no-markup", "--width=520", "--ok-label=Use my records", "--cancel-label=Not now",
                     f"--text=Oracle found your records in\n{found[0]}\n\nThey stay in that folder. Oracle only opens them there.")
        return found[0] if yes is not None else None
    picked = window("--list", "--width=640", "--height=320", "--text=Oracle found more than one set of records. Choose the one to use. "
                    "The others stay as they are.", "--column=Folder", *map(str, found))
    return next((place for place in found if str(place) == picked), None)


def first() -> dict:
    """Set up the version that came with the package, once. The records are opened where they are."""
    need(sys.platform == "linux" and os.geteuid() != 0, "Run Oracle as your normal Linux desktop user.")
    versions = Versions()
    with versions.alone():
        if versions.state():
            return {"start": versions.state()["current"]}
        need(not running(), "Oracle is already open from its old folder. Close it with Shut down Oracle, then open it again from the app menu.")
        entries = old_entries()
        home = choose(candidates(versions, entries))
        if home is None:
            return {"start": None}
        if (home / "oracle.sqlite3").exists():
            inspect(home)
        came = json.loads((ROOT.parent / "version.json").read_text(encoding="utf-8"))
        versions.add(came["version"], read_folder(ROOT), came["commit"])
        write_safely(versions.folder / "kept.json", {"home": str(home)})  # If this stops halfway, the next try still finds them.
        at_login = any(path.parent.name == "autostart" for path in entries)
        aside = versions.folder / "old-entries"
        for path in entries:  # One Oracle in the menu, not two. The old entries are kept aside.
            aside.mkdir(mode=0o700, exist_ok=True)
            shutil.move(path, aside / f"{path.parent.name}-{path.name}")
        if at_login:
            start_at_login(True)
        versions.save(current=came["version"], home=str(home))
        (versions.folder / "kept.json").unlink(missing_ok=True)
        return {"start": came["version"]}


def repair() -> dict:
    """The files of the running version are gone. Put back the ones that came with the package, if they are not older."""
    versions = Versions()
    came = json.loads((ROOT.parent / "version.json").read_text(encoding="utf-8"))
    number, current = came["version"], versions.state()["current"]
    need(number >= current, f"Version {label(current)} is missing on this computer, and the installed package is older. "
                            "Install the newest package again. Your records are safe.")
    with versions.alone():
        versions.add(number, read_folder(ROOT), came["commit"])
        if number != current:
            versions.save(wish=number)
    if number != current:
        need(versions.switch() == number, "The new version could not be prepared. Your records are safe.")
        versions.save(previous=None)
    return {"start": number}


# Steps between versions

def probe(home) -> dict:
    """Open a copy of the records in this version, close it, and say what it read."""
    import analyst
    from oracle import STATIC, WEB, OracleServer
    from stock_feed import Eodhd
    from stock_forecasts import rules
    need(all((WEB / name).is_file() for name in STATIC.values()), "A page is missing.")
    with OracleServer(Path(home)) as server:
        need(server.core.dispatch("status", {})["verified"], "The records did not open.")
        server.managed._read()
    return {"heads": inspect(Path(home)), "ai": {"model": analyst.MODEL, "rules": rules(), "prices": Eodhd.id}}


# Uninstall. Oracle's server is closed while this runs.

def contents(home) -> list:
    """What is in the records folder, so the owner sees what deleting would take."""
    try:
        return sorted(p.name for p in home.iterdir())
    except OSError:
        return []


def removable(versions, home, records):
    """Stop if the weather study needs something that would go."""
    for place in [versions.slot(number) for number in versions.known()] + sorted((versions.folder / "weather").glob("*")):
        need(not timer_uses(place), "The weather study runs from this installed version, so removing Oracle would end it. "
             "Stop the study in Forecast center first. Nothing was removed.")
    if records:
        import field55
        need(not timer_uses(home, "--home") and not field55.watching(home / "forward55"), "The weather study saves its readings in your records folder, so deleting it would end the study. "
             "Keep the records, or stop the study first. Nothing was removed.")
        need(home.is_dir() and not home.is_symlink() and home not in (Path.home(), *Path.home().parents) and not (home / ".git").exists(),
             "Oracle's records share a folder with other files, so Oracle will not delete it. Nothing was removed.")


def drop_package():
    """Ubuntu asks for the password. Oracle never sees it."""
    known = subprocess.run(["/usr/bin/dpkg-query", "-W", "-f=${Status}", PACKAGE], capture_output=True, check=False)
    if b"install ok installed" not in known.stdout:
        return
    done = subprocess.run(["/usr/bin/pkexec", "/usr/bin/apt-get", "remove", "--yes", PACKAGE],
                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=False)
    need(done.returncode not in (126, 127), "Ubuntu did not get your password, so nothing was removed.")
    need(done.returncode == 0, "Ubuntu could not remove the package. Another installation may be running. Nothing was removed.")


def drop_keys() -> list:
    """Remove every saved key and the SEC contact. Returns the names of those that are still there."""
    from connections import Connections, Refused
    desk = Connections()

    def saved():
        return [s for s in desk.dispatch("connections", {})["services"] if s["state"] != "none" and s["where"] != "environment"]
    try:
        for _ in range(3):  # Kalshi's key can be in two places. Removing one leaves the other to choose.
            for service in saved():
                name = {"service": service["service"]}
                try:
                    if service["copies"]:
                        desk.dispatch("connectionChoose", {**name, "use": service["copies"][0]})
                    desk.dispatch("connectionRemove", {**name, "confirm": "remove"})
                except Refused:
                    pass  # It is still listed below.
        return [s["name"] for s in saved()]
    except Refused:
        return ["the saved keys"]
    finally:
        desk.close()


def uninstall() -> dict:
    """Do what the owner chose on the page. The records stay where they are unless a second answer said otherwise."""
    versions = Versions()
    with versions.alone():
        state = versions.state()
        leave, home = state["leave"], Path(state["home"])
        need(leave, "Choose Uninstall on the Settings page first.")
        versions.save(leave=None)  # If this stops halfway, only a new press goes on.
        gone = leave["records"] == "delete"
        removable(versions, home, gone)
        with holding(home):  # No weather check is in the middle of writing.
            pass
        drop_package()
        said = ["Oracle was removed."]
        left = drop_keys() if leave["keys"] else []
        if left:
            said.append(f"These could not be removed: {', '.join(left)}. You can delete them in Passwords and Keys.")
        start_at_login(False)
        write_safely(versions.folder / "kept.json", {"home": str(home)})
        for name in ("versions", "weather", "state.json", "updates.json"):
            path = versions.folder / name
            shutil.rmtree(path, ignore_errors=True) if path.is_dir() else path.unlink(missing_ok=True)
        if gone:
            for folder, what in ((home, "Your records"), (versions.folder, "Oracle's own copies of them")):
                done = subprocess.run(["/usr/bin/gio", "trash", "--", str(folder)], check=False, stdout=subprocess.DEVNULL)
                said.append(f"{what} are in the Trash. Empty the Trash to delete them for good." if done.returncode == 0
                            else f"{what} could not be moved to the Trash. They are still in\n{folder}")
        else:
            said.append(f"Your records are still in\n{home}\nIf you install Oracle again, it will find them.")
            if versions.copies.is_dir():
                said.append(f"Older copies of them are in\n{versions.copies}")
        if not leave["keys"]:
            said.append("Saved keys were not removed.")
        said.append("Ollama and its models were not touched.")
    window("--info", "--no-markup", "--width=520", "--text=" + "\n\n".join(said))
    return {"said": said}


def main() -> int:
    os.umask(0o077)
    try:
        match sys.argv[1:]:
            case ["probe", home]:
                print(json.dumps(probe(home)))
            case ["first"]:
                print(json.dumps(first()))
            case ["repair"]:
                print(json.dumps(repair()))
            case ["switch"]:
                print(json.dumps({"start": Versions().switch()}))
            case ["uninstall"]:
                print(json.dumps(uninstall()))
            case ["recover"]:
                print(json.dumps({"start": Versions().recover()}))
            case _:
                raise Problem("Unknown command.")
        return 0
    except Problem as found:
        print(json.dumps({"problem": str(found)}))
    except Exception as found:
        print(json.dumps({"problem": f"Oracle could not finish ({type(found).__name__}). Nothing was removed."}))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
