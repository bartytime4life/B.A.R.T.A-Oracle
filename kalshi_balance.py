"""Linux-only Kalshi balance helper. Default checks local files without network I/O."""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
import ssl
import stat
import sys
import time

HOST = "external-api-read.kalshi.com"
PATH = "/trade-api/v2/portfolio/balance"
MAX_BODY = 65536
VERIFIED = "CONNECTED — Kalshi accepted the balance read. Amounts hidden."

# Isolated mode leaves this folder off the path. Add it last so it cannot shadow a system module.
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent))

from key_store import ERRORS, FOLDER, Failure, folder_credentials as _credentials  # noqa: E402,F401
import key_store  # noqa: E402


def _active():
    """Load the one key Oracle has been told to use."""
    if sys.platform == "linux" and os.geteuid() != 0 and key_store.locate() == "store":
        return key_store.store_credentials()
    return _credentials()


def _headers(key_id, key):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ed25519, padding
    stamp = str(time.time_ns() // 1_000_000)
    message = (stamp + "GET" + PATH).encode("ascii")
    if isinstance(key, ed25519.Ed25519PrivateKey):
        signature = key.sign(message)
    else:
        digest = hashes.SHA256()
        scheme = padding.PSS(mgf=padding.MGF1(digest), salt_length=digest.digest_size)
        signature = key.sign(message, scheme, digest)
    return {"Accept": "application/json", "Cache-Control": "no-store",
            "KALSHI-ACCESS-KEY": key_id, "KALSHI-ACCESS-TIMESTAMP": stamp,
            "KALSHI-ACCESS-SIGNATURE": base64.b64encode(signature).decode("ascii")}


def _object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Failure("response")
    return obj


def _amount(data, field):
    # Preserve the provider's fixed-point precision. Legacy integer fields are cents.
    if field + "_dollars" in data:
        value = data[field + "_dollars"]
        if type(value) is not str or not re.fullmatch(r"-?[0-9]{1,18}\.[0-9]{2,4}", value):
            raise Failure("response")
        return value
    cents = data.get(field)
    if type(cents) is not int or not -(2**63) <= cents < 2**63:
        raise Failure("response")
    return ("-" if cents < 0 else "") + f"{abs(cents) // 100}.{abs(cents) % 100:02d}"


def _snapshot(raw):
    try:
        if len(raw) > MAX_BODY:
            raise Failure("response")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_object)
        if type(data) is not dict or type(data.get("updated_ts")) is not int:
            raise Failure("response")
        now = datetime.now(timezone.utc)
        updated = data["updated_ts"]
        if not 0 <= updated <= now.timestamp() + 30:
            raise Failure("response")
        return {"available": _amount(data, "balance"), "portfolio": _amount(data, "portfolio_value"),
                "updated": datetime.fromtimestamp(updated, timezone.utc).isoformat() if updated else None,
                "received": now.isoformat()}
    except (ValueError, RecursionError, OverflowError):
        raise Failure("response") from None


def _read_balance(key_id, key):
    # Direct TLS to one read endpoint. No proxy, URL input, redirects or retries.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    conn = HTTPSConnection(HOST, timeout=8, context=context)
    try:
        conn.request("GET", PATH, headers=_headers(key_id, key))
        with conn.getresponse() as response:
            if response.status in (401, 403):
                raise Failure("auth")
            if response.status == 429:
                raise Failure("limit")
            if (response.status != 200 or response.headers.get_content_type() != "application/json"
                    or response.headers.get("Content-Encoding", "identity") != "identity"):
                raise Failure("response")
            return _snapshot(response.read(MAX_BODY + 1))
    except (HTTPException, OSError):
        raise Failure("network") from None
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--verify", action="store_true", help="Read once and print success or error only")
    group.add_argument("--snapshot", action="store_true", help="Output private balance JSON to Oracle's pipe")
    parser.add_argument("--read-only-confirmed", action="store_true",
                        help="I checked the key permits balance reads and has no write permissions")
    args = parser.parse_args()
    try:
        if (args.verify or args.snapshot) and not args.read_only_confirmed:
            print("Confirm read-only key permissions in Kalshi before requesting a balance.",
                  file=sys.stderr)
            return 1
        if args.snapshot and not stat.S_ISFIFO(os.fstat(sys.stdout.fileno()).st_mode):
            raise Failure("failed")
        if sys.platform == "linux":
            import resource
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        credentials = _active()
        if args.verify or args.snapshot:
            result = _read_balance(*credentials)
            print(json.dumps(result) if args.snapshot else VERIFIED)
        else:
            print("LOCAL OK — key format and permissions checked. No network request made.")
        return 0
    except Exception as exc:
        code = str(exc) if isinstance(exc, Failure) and str(exc) in ERRORS else "failed"
        print(code if args.snapshot else ERRORS[code], file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
