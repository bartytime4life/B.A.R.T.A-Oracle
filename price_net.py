"""One checked HTTPS read for the price helpers, and the key they keep in the desktop password store."""
from __future__ import annotations

from decimal import Decimal
from http.client import HTTPException, HTTPSConnection
import json
import re
import ssl
import sys
from urllib.parse import urlencode

from key_store import ERRORS, STORE_HELP, Failure, PasswordStore, no_core_dump, require_desktop_user

MAX_BODY = 2 ** 20
STORE = {
    "platform": "Run Oracle as your normal desktop user.",
    "locked": "Your desktop password store is locked. Unlock it, then try again.",
    "store": STORE_HELP.get(sys.platform, "Could not reach the desktop password store. Check that it is running and "
             "the python3-gi and gir1.2-secret-1 packages are installed."),
    "denied": ERRORS["denied"],
}


class Key:
    """A key in the password store. `parts` maps each field to the pattern it must match and its error code."""

    def __init__(self, service, **parts):
        self.service, self.parts = service, parts

    def check(self, values) -> dict:
        if type(values) is not dict or set(values) != set(self.parts):
            raise Failure("key")
        for name, (pattern, code) in self.parts.items():
            if type(values[name]) is not str or not re.fullmatch(pattern, values[name]):
                raise Failure(code)
        return values

    def read(self) -> dict:
        raw = PasswordStore(self.service).read()
        try:
            return self.check(json.loads(raw))
        except (ValueError, RecursionError):
            raise Failure("key") from None

    def save(self, **values):
        require_desktop_user()
        values = self.check({name: value.strip() for name, value in values.items()})
        data = json.dumps(values).encode("ascii")
        PasswordStore(self.service).write(data)
        if PasswordStore(self.service).read() != data:
            raise Failure("store")

    def status(self) -> dict:
        """Describe the key without revealing any part of it."""
        state = PasswordStore(self.service).state()
        if state != "saved":
            raise Failure("none" if state == "absent" else "locked")
        self.read()
        return {"code": "saved"}

    def remove(self):
        PasswordStore(self.service).delete()


def _object(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError
    return found


def read_json(host, path, query, headers, kind):
    """Direct TLS to one address. No proxy, redirects or retries."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    conn = HTTPSConnection(host, timeout=8, context=context)
    try:
        conn.request("GET", f"{path}?{urlencode(query)}", headers={"Accept": "application/json", **headers})
        with conn.getresponse() as response:
            if response.status in (401, 403):
                raise Failure("auth")
            if response.status in (402, 429):
                raise Failure("limit")
            if response.status != 200 or response.headers.get("Content-Encoding", "identity") != "identity":
                raise Failure("response")
            raw = response.read(MAX_BODY + 1)
    except (HTTPException, OSError):
        raise Failure("network") from None
    finally:
        conn.close()
    try:
        if len(raw) > MAX_BODY:
            raise ValueError
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_object, parse_float=Decimal)
        if type(value) is not kind:
            raise ValueError
        return value
    except (ValueError, RecursionError):
        raise Failure("response") from None


def number(value) -> Decimal:
    if type(value) not in (int, Decimal) or not 0 <= value < 10 ** 9:
        raise Failure("response")
    return Decimal(value)


def run(commands, errors) -> int:
    """Run one command from the arguments. Print its JSON result, or a fixed code and nothing else."""
    try:
        no_core_dump()
        require_desktop_user()
        name, *rest = sys.argv[1:] or [""]
        if name not in commands:
            raise Failure("failed")
        print(json.dumps(commands[name](*rest) or {}))
        return 0
    except Exception as exc:
        code = str(exc) if isinstance(exc, Failure) and str(exc) in errors else "failed"
        print(code, file=sys.stderr)
        return 1
