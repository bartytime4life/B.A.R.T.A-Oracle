"""Find, check, save and remove an API key on this computer.

Only short-lived helper processes use this module. It never prints a key, a key
ID or a file path. Its commands return fixed codes from ERRORS.
"""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys

# Isolated mode leaves this folder off the path. Add it last so it cannot shadow a system module.
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent))

from system_stores import Failure, MacStore, SERVICES, WindowsStore, no_core_dump  # noqa: E402

FOLDER = ".barta-oracle-kalshi"
ID_FILE, OLD_ID_FILE, KEY_FILE = "kalshi.key-id.txt", "key-id.txt", "kalshi.key"
CHOICE_FILE = "use.txt"  # Which copy to use: "store", "folder" or "ask". Not a secret.
PLACES = ("store", "folder")
KEY_LIMIT = 16384
# Only Linux can also keep a key in a private folder. Windows and Mac use the system's own store or nothing.
SYSTEM_STORE = {"win32": WindowsStore, "darwin": MacStore}.get(sys.platform)
STORE_HELP = {
    "win32": "Could not reach Windows Credential Manager. Sign out of Windows, sign in and try again.",
    "darwin": "Could not reach the macOS Keychain. Open Keychain Access, check the login keychain, then try again.",
}

# These are the only diagnostics allowed across the helper boundary.
ERRORS = {
    "platform": "Run as your normal desktop user.",
    "none": "No Kalshi key is set up. Open Connections to add one.",
    "choose": "Oracle found a key it was not told to use. Open Connections and choose one.",
    "locked": "Your desktop password store is locked. Unlock it, then try again.",
    "store": STORE_HELP.get(sys.platform, "Could not reach the desktop password store. Check that it is running and "
             "the python3-gi and gir1.2-secret-1 packages are installed. The private folder still works."),
    "denied": "Your computer did not let Oracle read the saved key. Replace the key in Connections.",
    "folder": "Check ~/.barta-oracle-kalshi and make it private (chmod 700).",
    "files": "Use two private regular files in ~/.barta-oracle-kalshi with mode 600.",
    "id": "Check kalshi.key-id.txt. It must contain just the Kalshi API Key ID.",
    "key": "Check kalshi.key. Include the complete unencrypted Ed25519 or RSA-2048 PEM.",
    "dependency": "Install python3-cryptography on Ubuntu or use a Python environment with cryptography.",
    "auth": "Kalshi denied access. Check the production key pair, balance permission and system clock.",
    "limit": "Kalshi rate limit reached. Wait at least one minute before trying again.",
    "network": "Could not reach the Kalshi read service over HTTPS. Try later.",
    "response": "Kalshi returned an unexpected balance response. No values displayed.",
    "failed": "The private balance check could not finish. No values displayed.",
}


def require_desktop_user():
    if sys.platform not in ("linux", "darwin", "win32") or hasattr(os, "geteuid") and os.geteuid() == 0:
        raise Failure("platform")


def parse_id(key_id: bytes) -> str:
    if not re.fullmatch(rb"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", key_id):
        raise Failure("id")
    return key_id.decode("ascii")


def parse_key(pem: bytes):
    # Accept a complete Ed25519 PKCS#8 body copied without its PEM labels.
    # Do not guess a key from a seed, repair truncated data or rewrite the file.
    body_only = re.fullmatch(rb"[A-Za-z0-9+/]{64}", pem)
    if not body_only and not re.fullmatch(
            rb"-----BEGIN (RSA )?PRIVATE KEY-----\r?\n[A-Za-z0-9+/=\r\n]+"
            rb"-----END (RSA )?PRIVATE KEY-----", pem):
        raise Failure("key")
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ed25519, rsa
    except ImportError:
        raise Failure("dependency") from None
    try:
        if body_only:
            der = base64.b64decode(pem, validate=True)
            key = serialization.load_der_private_key(der, password=None)
            if not isinstance(key, ed25519.Ed25519PrivateKey) or key.private_bytes(
                    serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption()) != der:
                raise Failure("key")
        else:
            key = serialization.load_pem_private_key(pem, password=None)
        if (not isinstance(key, ed25519.Ed25519PrivateKey) and
                not (isinstance(key, rsa.RSAPrivateKey) and key.key_size == 2048)):
            raise Failure("key")
    except Exception:
        raise Failure("key") from None
    return key


# The private folder

def _open_folder(name=FOLDER):
    directory = os.open(Path.home() / name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    info = os.fstat(directory)
    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
        os.close(directory)
        raise Failure("folder")
    return directory


def _file(directory, name, limit):
    # Check the opened descriptor, including ownership and link count, before reading.
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or
                info.st_nlink != 1 or stat.S_IMODE(info.st_mode) not in (0o400, 0o600)):
            raise Failure("files")
        if info.st_size > limit:
            raise Failure("files")
        data = os.read(fd, limit + 1)
        if len(data) != info.st_size:
            raise Failure("files")
        return data.strip()
    finally:
        os.close(fd)


def _folder_pair():
    require_desktop_user()
    try:
        directory = _open_folder()
    except OSError:
        raise Failure("folder") from None
    try:
        try:
            try:
                key_id = _file(directory, ID_FILE, 128)
            except FileNotFoundError:
                key_id = _file(directory, OLD_ID_FILE, 128)  # Earlier setup instructions
        except FileNotFoundError:
            raise Failure("id") from None
        parse_id(key_id)
        try:
            pem = _file(directory, KEY_FILE, KEY_LIMIT)
        except FileNotFoundError:
            raise Failure("key") from None
    except OSError:
        raise Failure("files") from None
    finally:
        os.close(directory)
    return key_id, pem


def folder_credentials():
    key_id, pem = _folder_pair()
    return parse_id(key_id), parse_key(pem)


def _folder_in_use() -> bool:
    """Key files exist, even if they fail a later check."""
    if SYSTEM_STORE:
        return False
    try:
        names = os.listdir(Path.home() / FOLDER)
    except FileNotFoundError:
        return False
    except OSError:
        return True  # Present but unreadable. The checked read explains the problem.
    return bool({ID_FILE, OLD_ID_FILE, KEY_FILE} & set(names))


def _choice():
    if SYSTEM_STORE:
        return None
    try:
        directory = _open_folder()
    except (OSError, Failure):
        return None
    try:
        value = _file(directory, CHOICE_FILE, 16).decode("ascii", "replace")
        return value if value in PLACES else "ask"
    except FileNotFoundError:
        return None
    except (OSError, Failure):
        return "ask"
    finally:
        os.close(directory)


def _draft(directory, data):
    """Write a complete private file under a temporary name."""
    temporary = ".new-" + secrets.token_hex(8)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "wb") as target:
            os.fchmod(target.fileno(), 0o600)
            target.write(data)
            target.flush()
            os.fsync(target.fileno())
    except BaseException:
        _drop(directory, temporary)
        raise
    return temporary


def _place(directory, temporary, name):
    os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)


def _drop(directory, name):
    try:
        os.unlink(name, dir_fd=directory)
    except FileNotFoundError:
        pass


def _writable_folder(name=FOLDER):
    try:
        (Path.home() / name).mkdir(mode=0o700)
    except FileExistsError:
        pass
    except OSError:
        raise Failure("folder") from None
    try:
        return _open_folder(name)
    except OSError:
        raise Failure("folder") from None


def _set_choice(value):
    directory = _writable_folder()
    try:
        if value is None:
            _drop(directory, CHOICE_FILE)
        else:
            _place(directory, _draft(directory, value.encode("ascii") + b"\n"), CHOICE_FILE)
        os.fsync(directory)
    except OSError:
        raise Failure("files") from None
    finally:
        os.close(directory)


def _write_folder(key_id, pem):
    directory = _writable_folder()
    drafts, backups = {}, {}
    try:
        # Finish both files first, so a full disk cannot touch the current key.
        for name, data in ((ID_FILE, key_id), (KEY_FILE, pem)):
            drafts[name] = _draft(directory, data + b"\n")
        for name in drafts:
            backup = ".old-" + secrets.token_hex(8)
            try:
                os.link(name, backup, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
                backups[name] = backup
            except FileNotFoundError:
                pass
        placed = []
        try:
            for name, draft in drafts.items():
                _place(directory, draft, name)
                placed.append(name)
            os.fsync(directory)
        except BaseException:
            # Put the earlier pair back, even if the failure came after both files changed.
            for name in placed:
                if name in backups:
                    _place(directory, backups[name], name)
                else:
                    _drop(directory, name)
            raise
        _drop(directory, OLD_ID_FILE)
    except OSError:
        raise Failure("files") from None
    finally:
        for name in (*drafts.values(), *backups.values()):
            _drop(directory, name)
        os.close(directory)


def _delete_folder():
    try:
        directory = _open_folder()
    except OSError:
        raise Failure("folder") from None
    try:
        for name in (KEY_FILE, ID_FILE, OLD_ID_FILE):
            _drop(directory, name)
        os.fsync(directory)
    except OSError:
        raise Failure("files") from None
    finally:
        os.close(directory)


# The desktop password store

class PasswordStore:
    """One item per service in the Secret Service, through libsecret.

    Item attributes and labels are not encrypted, so they never hold the key ID.
    See https://gnome.pages.gitlab.gnome.org/libsecret/libsecret-python-examples.html
    """

    def __init__(self, service="kalshi"):
        self.name = SERVICES[service]
        self.attributes = {"service": service}

    def _connect(self):
        try:
            import gi
            gi.require_version("Secret", "1")
            from gi.repository import GLib, Secret
        except (ImportError, ValueError):
            raise Failure("store") from None
        self.api, self.error = Secret, GLib.Error
        self.schema = Secret.Schema.new(
            "io.github.bartytime4life.oracle.ApiKey", Secret.SchemaFlags.NONE,
            {"service": Secret.SchemaAttributeType.STRING})
        try:
            return Secret.Service.get_sync(Secret.ServiceFlags.OPEN_SESSION, None)
        except GLib.Error:
            raise Failure("store") from None

    def _items(self):
        # Without the UNLOCK flag a search never opens a password prompt.
        service = self._connect()
        try:
            return service.search_sync(self.schema, self.attributes, self.api.SearchFlags.ALL, None)
        except self.error:
            raise Failure("store") from None

    def state(self) -> str:
        items = self._items()
        if not items:
            return "absent"
        return "locked" if any(item.get_locked() for item in items) else "saved"

    def _default(self):
        service = self._connect()
        try:
            found = self.api.Collection.for_alias_sync(
                service, self.api.COLLECTION_DEFAULT, self.api.CollectionFlags.NONE, None)
        except self.error:
            raise Failure("store") from None
        if found is None:
            raise Failure("store")
        return service, found

    def ready(self):
        """Raise a fixed code unless a new key can be saved without a prompt."""
        if self._default()[1].get_locked():
            raise Failure("locked")

    def unlock(self):
        service, collection = self._default()
        try:
            service.unlock_sync([collection], None)
        except self.error:
            raise Failure("locked") from None
        self.ready()

    def read(self) -> bytes:
        items = self._items()
        if not items:
            raise Failure("none")
        item = max(items, key=lambda found: found.get_modified())
        if item.get_locked():
            raise Failure("locked")
        try:
            item.load_secret_sync(None)
            return bytes(item.get_secret().get())
        except (self.error, AttributeError):
            raise Failure("store") from None

    def write(self, data: bytes):
        self.ready()
        try:
            self.api.password_store_sync(
                self.schema, self.attributes, self.api.COLLECTION_DEFAULT,
                f"B.A.R.T.A Oracle: {self.name} API key", data.decode("ascii"), None)
        except self.error:
            raise Failure("store") from None

    def delete(self):
        for item in self._items():
            if item.get_locked():
                raise Failure("locked")
            try:
                item.delete_sync(None)
            except self.error:
                raise Failure("store") from None


if SYSTEM_STORE:
    PasswordStore = SYSTEM_STORE


def _store_pair():
    try:
        value = json.loads(PasswordStore().read())
        if type(value) is not dict or set(value) != {"id", "key"}:
            raise Failure("key")
        return value["id"].encode("ascii"), value["key"].encode("ascii")
    except (ValueError, AttributeError, RecursionError):
        raise Failure("key") from None


def store_credentials():
    key_id, pem = _store_pair()
    return parse_id(key_id), parse_key(pem)


def _write_store(key_id, pem):
    data = json.dumps({"id": key_id.decode("ascii"), "key": pem.decode("ascii")}).encode("ascii")
    PasswordStore().write(data)
    if PasswordStore().read() != data:
        raise Failure("store")


# Which copy to use

def _survey():
    """Return the recorded choice, whether files exist, and the store state or None."""
    try:
        stored = PasswordStore().state()
    except Failure:
        stored = None
    return _choice(), _folder_in_use(), stored


def _pick(choice, files, stored) -> str:
    kept = stored in ("saved", "locked")
    if choice is None:
        if files and kept:
            raise Failure("choose")
        if files:
            return "folder"
        if kept:
            return "store"
        # An unreachable store might hold a key, so do not claim there is none.
        raise Failure("store" if stored is None else "none")
    if choice == "store" and kept or choice == "folder" and files:
        return choice
    if choice == "store" and stored is None:
        raise Failure("store")
    raise Failure("choose" if files or kept else "none")


def locate() -> str:
    require_desktop_user()
    return _pick(*_survey())


def status() -> dict:
    """Describe the key without revealing any part of it."""
    require_desktop_user()
    choice, files, stored = survey = _survey()
    kept = stored in ("saved", "locked")
    found = [place for place, here in (("store", kept), ("folder", files)) if here]
    where = None
    try:
        where = _pick(*survey)
        store_credentials() if where == "store" else folder_credentials()
        code = "saved"
    except Failure as failure:
        code = str(failure)
    return {"code": code, "where": where, "copies": found if code == "choose" else [],
            "movable": code == "saved" and where == "folder" and stored == "absent"}


def save(key_id: bytes, pem: bytes, place: str):
    """Check a new key completely, then save it in the place the person picked."""
    require_desktop_user()
    key_id, pem = key_id.strip(), pem.strip()
    parse_id(key_id)
    parse_key(pem)
    if place not in PLACES or SYSTEM_STORE and place != "store":
        raise Failure("failed")
    choice, files, stored = _survey()
    other = files if place == "store" else stored in ("saved", "locked")
    (_write_store if place == "store" else _write_folder)(key_id, pem)
    if choice != place:
        if other:
            _set_choice("ask")
        elif choice is not None:
            _set_choice(None)


def choose(place: str):
    require_desktop_user()
    _, files, stored = _survey()
    if not (files if place == "folder" else stored in ("saved", "locked")):
        raise Failure("choose")
    _set_choice(place)


def remove():
    """Delete only the copy in use. Any other copy then needs a fresh choice."""
    if locate() == "store":
        PasswordStore().delete()
    else:
        _delete_folder()


def move():
    """Copy the checked files into the password store, then delete the files."""
    if locate() != "folder" or PasswordStore().state() != "absent":
        raise Failure("choose")
    key_id, pem = _folder_pair()
    parse_id(key_id)
    parse_key(pem)
    _write_store(key_id, pem)
    _delete_folder()
    if _choice() is not None:
        _set_choice(None)


def main() -> int:
    commands = {"status": status, "remove": remove, "move": move,
                "choose-store": lambda: choose("store"), "choose-folder": lambda: choose("folder")}
    try:
        if len(sys.argv) != 2 or sys.argv[1] not in commands:
            raise Failure("failed")
        no_core_dump()
        print(json.dumps(commands[sys.argv[1]]() or {}))
        return 0
    except Exception as exc:
        code = str(exc) if isinstance(exc, Failure) and str(exc) in ERRORS else "failed"
        print(code, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
