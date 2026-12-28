"""Check the local installation without opening a credential or starting Oracle."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import install_desktop
import key_store
import storage


def folder_state(folder):
    try:
        root = folder.lstat()
    except FileNotFoundError:
        return "absent"
    if (not stat.S_ISDIR(root.st_mode) or root.st_uid != os.geteuid()
            or stat.S_IMODE(root.st_mode) != 0o700):
        return "check location or permissions"
    names = set()
    for name in (key_store.KEY_FILE, key_store.ID_FILE, key_store.OLD_ID_FILE):
        try:
            info = (folder/name).lstat()
        except FileNotFoundError:
            continue
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) not in (0o400, 0o600)):
            return "check file permissions"
        names.add(name)
    if not names:
        return "absent"
    if len(names)==2 and key_store.KEY_FILE in names:
        return "pair present, contents unchecked"
    return "incomplete or ambiguous"


def store_state():
    # Search by application schema only. No unlock and no secret load.
    status = key_store.PasswordStore().state()
    return status if status in ("locked","saved","absent") else "unknown"


def mount_state():
    # A similarly named directory is not proof of an attached volume.
    result = subprocess.run(["/usr/bin/findmnt","--json","--list","--output","LABEL,TARGET,OPTIONS"],
                            capture_output=True,check=True,timeout=5)
    matches = [r for r in json.loads(result.stdout)["filesystems"] if r.get("label")=="DATA14TB"]
    if len(matches)!=1:
        return "mount unverified"
    item = matches[0]
    if "rw" not in item["options"].split(",") or not os.access(item["target"],os.W_OK):
        return "mounted, check write access"
    return "mounted, writable root"


def shortcut():
    folder = Path(os.environ.get("XDG_DATA_HOME", Path.home()/".local/share"))
    entry = folder/"applications/com.barta.Oracle.desktop"
    if not entry.is_file():
        entry = ROOT.parent/install_desktop.FILENAME
    command = next(x for x in install_desktop.entry(storage.ledger_home()).splitlines() if x.startswith("Exec="))
    lines = entry.read_text(encoding="utf-8").splitlines()
    commands = [line for line in lines if line.startswith("Exec=")]
    return "matches" if commands == [command] and "Type=Application" in lines else "check launcher and home"


def main():
    if sys.platform!="linux" or os.geteuid()==0:
        raise SystemExit("Use your regular Linux desktop session.")
    for label, check in (("Launcher",shortcut),("DATA14TB",mount_state),
                         ("Credential files",lambda:folder_state(Path.home()/key_store.FOLDER)),
                         ("Desktop store",store_state)):
        try:
            status = check()
        except Exception:
            status = "unavailable"
        print(label,"·",status)


if __name__=="__main__":
    main()
