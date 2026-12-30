"""Generate a per-user Linux shortcut for this checkout. No secrets or session link."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
NAME = "B.A.R.T.A Oracle"
FILENAME = "BARTA-Oracle.desktop"
MARKER = "X-BARTA-Oracle-Launcher=true"


def quote(path):
    # Desktop Entry unescapes string values before parsing the Exec arguments.
    value = str(path)
    if any(ord(c) < 32 for c in value):
        raise ValueError("Unsupported character in local path.")
    value = "".join("\\" + c if c in '\\"$`' else c for c in value)
    return '"' + value.replace("\\", "\\\\").replace("%", "%%") + '"'


def entry(home, *, portal=False, login=False):
    command = f'/bin/sh {quote(ROOT / "Start-Kalshi.sh")} --home {quote(home)}' + " --no-browser" * login
    lines = ["[Desktop Entry]", "Type=Application", "Version=1.0", MARKER]
    if not portal:
        lines.extend([f"Name={NAME}", f"Icon={ROOT / 'web' / 'oracle.svg'}"])
    lines.extend(["Comment=Open the local research dashboard and manual Kalshi viewer",
                  f"Exec={command}", "TryExec=/bin/sh", "Terminal=false",
                  "Categories=Office;Finance;", "StartupNotify=false"])
    return "\n".join(lines) + "\n"


def desktop():
    try:
        folder = subprocess.check_output(["xdg-user-dir", "DESKTOP"], text=True).strip()
        if folder and Path(folder).is_absolute() and Path(folder) != Path.home():
            return Path(folder)
    except (OSError, subprocess.SubprocessError):
        pass
    return Path.home() / "Desktop"


def at_login(home, on=True):
    """Start Oracle quietly when this user logs in, so the weekly work also runs with no window open.

    A standard autostart file, with no administrator rights and no system service. It is removed the same way.
    """
    folder = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart"
    target = folder / FILENAME
    if on:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        return install(folder, home, login=True)
    if target.is_symlink() or target.exists() and MARKER not in target.read_text("utf-8").splitlines():
        raise ValueError("Another program made this login entry. It was left alone.")
    target.unlink(missing_ok=True)


def install(folder, home, login=False):
    target = folder / FILENAME
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Select an existing local folder.")
    content = entry(home, login=login)
    try:
        with target.open("x", encoding="utf-8") as out:
            out.write(content)
    except FileExistsError:
        if target.is_symlink() or not target.is_file() or target.read_text("utf-8") != content:
            raise ValueError("Another shortcut already exists. Check it before replacing it.") from None
    target.chmod(0o700)
    try:
        return subprocess.run(["gio", "set", str(target), "metadata::trusted", "true"],
                              capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def main():
    if sys.platform != "linux" or os.geteuid() == 0:
        raise SystemExit("Run as a normal Linux desktop user.")
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=desktop())
    parser.add_argument("--home", type=Path)
    login = parser.add_mutually_exclusive_group()
    login.add_argument("--at-login", action="store_true", help="Start Oracle quietly at login instead of making a shortcut")
    login.add_argument("--not-at-login", action="store_true", help="Undo --at-login")
    args = parser.parse_args()
    try:
        # The recommended -I invocation excludes the checkout from the import path.
        sys.path.insert(0, str(ROOT))
        from storage import ledger_home
        if args.at_login or args.not_at_login:
            at_login(ledger_home(args.home), args.at_login)
            print("Oracle will start quietly when you log in." if args.at_login else "Oracle no longer starts when you log in.")
            return
        trusted = install(args.folder.expanduser().absolute(), ledger_home(args.home))
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc) if isinstance(exc, ValueError) else
                         "Could not write the desktop shortcut. Choose a writable folder.") from None
    print("B.A.R.T.A Oracle shortcut ready." if trusted else
          "Shortcut saved. Right-click it and choose Allow Launching if prompted.")


if __name__ == "__main__":
    main()
