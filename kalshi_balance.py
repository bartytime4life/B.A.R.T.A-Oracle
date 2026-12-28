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
FOLDER = ".barta-oracle-kalshi"
MAX_BODY = 65536
VERIFIED = "CONNECTED — Kalshi accepted the balance read. Amounts hidden."

# These are the only diagnostics allowed across the helper boundary.
ERRORS = {
    "platform": "Run as your normal Linux desktop user.",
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


class Failure(Exception):
    """Carries a fixed error code, never a file path, response or key."""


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


def _credentials():
    if sys.platform != "linux" or os.geteuid() == 0:
        raise Failure("platform")
    try:
        directory = os.open(Path.home() / FOLDER, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        raise Failure("folder") from None
    try:
        info = os.fstat(directory)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise Failure("folder")
        try:
            try:
                key_id = _file(directory, "kalshi.key-id.txt", 128)
            except FileNotFoundError:
                key_id = _file(directory, "key-id.txt", 128)  # Earlier setup instructions
        except FileNotFoundError:
            raise Failure("id") from None
        if not re.fullmatch(rb"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", key_id):
            raise Failure("id")
        try:
            pem = _file(directory, "kalshi.key", 16384)
        except FileNotFoundError:
            raise Failure("key") from None
    except OSError:
        raise Failure("files") from None
    finally:
        os.close(directory)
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
    return key_id.decode("ascii"), key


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
        credentials = _credentials()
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
