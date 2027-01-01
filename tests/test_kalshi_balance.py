"""Offline checks. Exercise only temporary credentials and synthetic responses."""
import base64
from contextlib import redirect_stdout, redirect_stderr
from email.message import Message
from io import StringIO
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

import kalshi
import kalshi_balance as kb

try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519, padding, rsa
except ImportError:
    ed25519 = None


def sample(**changes):
    return dict({"balance_dollars": "12.3456", "portfolio_value_dollars": "11.0010",
                 "portfolio_value": 1100, "balance_breakdown": [{"balance": "sensitive"}],
                 "updated_ts": 1700000000}, **changes)


class BalanceTests(unittest.TestCase):
    def test_minimal_projection_and_legacy_cents(self):
        result = kb._snapshot(json.dumps(sample()).encode())
        self.assertEqual(set(result), {"available", "portfolio", "updated", "received"})
        self.assertEqual((result["available"], result["portfolio"]), ("12.3456", "11.0010"))
        self.assertEqual(result["updated"], "2023-11-14T22:13:20+00:00")
        legacy = kb._snapshot(b'{"balance":0,"portfolio_value":123,"updated_ts":0}')
        self.assertEqual((legacy["available"], legacy["portfolio"], legacy["updated"]),
                         ("0.00", "1.23", None))

    def test_malformed_response_is_never_zero(self):
        for data in [b'[]', b'{}', b'{"balance":3,"balance":4,"portfolio_value":1,"updated_ts":0}',
                     b' ' * kb.MAX_BODY + b'{}', b'invalid', b'\xff',
                     *[json.dumps(sample(**fields)).encode() for fields in (
                         dict(updated_ts=True), dict(updated_ts=9999999999999),
                         dict(balance_dollars="NaN"), dict(portfolio_value_dollars=None),
                         dict(balance_dollars=1.23), dict(balance_dollars="1.23456"))]]:
            with self.assertRaisesRegex(kb.Failure, "response"):
                kb._snapshot(data)

    @patch("kalshi_balance._headers", return_value={"Accept": "application/json"})
    @patch("kalshi_balance.HTTPSConnection")
    def test_only_production_balance_get(self, client, headers):
        conn = client.return_value
        res = conn.getresponse.return_value.__enter__.return_value
        res.status = 200
        res.headers = Message()
        res.headers["Content-Type"] = "application/json"
        res.read.return_value = json.dumps(sample()).encode()
        self.assertEqual(kb._read_balance(None, None)["available"], "12.3456")
        self.assertEqual(client.call_args.args, ("external-api-read.kalshi.com",))
        context = client.call_args.kwargs["context"]
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        conn.request.assert_called_once_with("GET", "/trade-api/v2/portfolio/balance",
                                             headers=headers.return_value)
        res.read.assert_called_once_with(kb.MAX_BODY + 1)
        conn.close.assert_called_once()
        for status, code in [(301, "response"), (307, "response"), (401, "auth"), (403, "auth"),
                             (429, "limit"), (500, "response")]:
            conn.reset_mock()
            res.status = status
            with self.assertRaisesRegex(kb.Failure, code):
                kb._read_balance(None, None)
            conn.request.assert_called_once()
            res.read.assert_not_called()
            conn.close.assert_called_once()

    @patch("kalshi_balance._credentials", return_value=(None, None))
    @patch("kalshi_balance._read_balance", return_value=sample())
    def test_cli_never_prints_amounts_or_errors(self, read, credentials):
        verify = ["--verify", "--read-only-confirmed"]
        for args, success in [([], True), (verify, True), (verify, False)]:
            if not success:
                read.side_effect = RuntimeError("sensitive")
            output = StringIO()
            with patch.object(sys, "argv", ["reader"] + args), redirect_stdout(output), \
                    redirect_stderr(output), patch("sys.platform", "test"), \
                    patch.object(kb.key_store, "SYSTEM_STORE", None), \
                    patch.object(kb.key_store, "no_core_dump"):  # Windows has no such limit to set.
                self.assertEqual(kb.main(), 0 if success else 1)
            if not args:
                read.assert_not_called()
            self.assertNotIn("12.3456", output.getvalue())
            self.assertNotIn("sensitive", output.getvalue())

    @patch("kalshi_balance._credentials")
    @patch("kalshi_balance._read_balance")
    def test_unconfirmed_command_stays_offline(self, read, credentials):
        for option in ("--verify", "--snapshot"):
            with patch.object(sys, "argv", ["reader", option]), redirect_stderr(StringIO()):
                self.assertEqual(kb.main(), 1)
        credentials.assert_not_called()
        read.assert_not_called()

    @patch("subprocess.run")
    def test_verification_is_status_only_and_shares_rate_limit(self, run):
        payload = {"optIn": True, "readOnlyConfirmed": True}
        run.return_value = subprocess.CompletedProcess([], 0, kb.VERIFIED.encode(), b"")
        reader = kalshi.BalanceReader()
        self.assertEqual(reader.read(payload, verify_only=True), {"verified": True})
        self.assertEqual(run.call_args.args[0][-1], "--verify")
        with self.assertRaisesRegex(kalshi.Unavailable, "wait"):
            reader.read(payload)
        run.assert_called_once()
        for status, out, error in [(0, b"unexpected", b""), (1, b"", b"unexpected"),
                                   (1, b"", kb.ERRORS["auth"].encode())]:
            run.return_value = subprocess.CompletedProcess([], status, out, error)
            with self.assertRaises(kalshi.Unavailable) as err:
                kalshi.BalanceReader().read(payload, verify_only=True)
            self.assertNotIn("unexpected", str(err.exception))

    @patch("subprocess.run")
    def test_parent_restricts_inputs_outputs_and_backoff(self, run):
        reader = kalshi.BalanceReader()
        for payload in [{}, {"optIn": True}, {"optIn": True, "readOnlyConfirmed": 1},
                        {"optIn": 1, "readOnlyConfirmed": True}, {"optIn": False}, {"optIn": True, "path": "other"},
                        {"optIn": True, "side": "buy"}]:
            with self.assertRaises(ValueError):
                reader.read(payload)
        run.assert_not_called()
        clean = kb._snapshot(json.dumps(sample()).encode())
        run.return_value = subprocess.CompletedProcess([], 0, json.dumps(clean).encode(), b'')
        self.assertEqual(reader.read({"optIn": True, "readOnlyConfirmed": True}), clean)
        command = run.call_args.args[0]
        self.assertEqual(command[1:3], ["-I", "-B"])
        self.assertEqual(command[-2:], ["--read-only-confirmed", "--snapshot"])
        # A desktop session also needs its own bus address to reach the password store.
        self.assertLessEqual({"HOME", "PATH", "LANG"}, set(run.call_args.kwargs["env"]))
        # Windows needs its own folders to start Python and open Credential Manager.
        windows = {"SYSTEMROOT", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP"} if os.name == "nt" else set()
        self.assertLessEqual(set(run.call_args.kwargs["env"]),
                             {"HOME", "PATH", "LANG", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"} | windows)
        for bad in [{**clean, "private": "sensitive"}, {**clean, "available": "sensitive"},
                    {**clean, "received": "sensitive"}]:
            run.return_value.stdout = json.dumps(bad).encode()
            with self.assertRaises(kalshi.Unavailable) as err:
                kalshi.BalanceReader().read({"optIn": True, "readOnlyConfirmed": True})
            self.assertNotIn("sensitive", str(err.exception))
        for msg in (b"limit", b"unexpected sensitive output"):
            reader = kalshi.BalanceReader()
            run.return_value = subprocess.CompletedProcess([], 1, b'', msg)
            with self.assertRaises(kalshi.Unavailable) as err:
                reader.read({"optIn": True, "readOnlyConfirmed": True})
            self.assertNotIn("sensitive", str(err.exception))
            with self.assertRaisesRegex(kalshi.Unavailable, "wait"):
                reader.read({"optIn": True, "readOnlyConfirmed": True})


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "Linux desktop only")
class FileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = patch.object(kb.Path, "home", return_value=Path(tmp.name))
        home.start()
        self.addCleanup(home.stop)
        self.folder = Path(tmp.name) / kb.FOLDER
        self.folder.mkdir(0o700)
        self.ident = self.folder / "kalshi.key-id.txt"
        self.key = self.folder / "kalshi.key"
        self.ident.write_text(str(uuid.uuid4()) + "\n")
        self.ident.chmod(0o600)
        self.key.touch(mode=0o600)

    def test_missing_blank_invalid_and_insecure_files(self):
        with self.assertRaisesRegex(kb.Failure, "key"):
            kb._credentials()
        self.key.chmod(0o644)
        with self.assertRaisesRegex(kb.Failure, "files"):
            kb._credentials()
        self.key.unlink()
        self.key.symlink_to(self.ident)
        with self.assertRaisesRegex(kb.Failure, "files"):
            kb._credentials()
        self.key.unlink()
        os.link(self.ident, self.key)
        with self.assertRaisesRegex(kb.Failure, "files"):
            kb._credentials()
        self.key.unlink()
        self.ident.write_text("invalid")
        with self.assertRaisesRegex(kb.Failure, "id"):
            kb._credentials()
        self.folder.chmod(0o755)
        with self.assertRaisesRegex(kb.Failure, "folder"):
            kb._credentials()

    @unittest.skipIf(ed25519 is None, "optional cryptography package")
    def test_complete_ed25519_body_is_read_without_rewriting(self):
        from cryptography.hazmat.primitives.asymmetric import x25519
        def body(key):
            return base64.b64encode(key.private_bytes(serialization.Encoding.DER,
                serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        key = ed25519.Ed25519PrivateKey.generate()
        data = body(key)
        saved = data + b"\r\n"
        self.key.write_bytes(saved)
        _, loaded = kb._credentials()
        key.public_key().verify(loaded.sign(b"test"), b"test")
        self.assertTrue(self.key.read_bytes() == saved)
        for invalid in (data[:-1], data + b"A", b"0" * 64, body(x25519.X25519PrivateKey.generate()),
                        data[:12] + b" " + data[13:], base64.b64encode(os.urandom(32))):
            self.key.write_bytes(invalid)
            with self.assertRaisesRegex(kb.Failure, "key"):
                kb._credentials()

    @unittest.skipIf(ed25519 is None, "optional cryptography package")
    def test_local_signatures_with_disposable_pairs(self):
        for key in [ed25519.Ed25519PrivateKey.generate(),
                    rsa.generate_private_key(public_exponent=65537, key_size=2048)]:
            self.key.write_bytes(key.private_bytes(serialization.Encoding.PEM,
                                 serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
            ident, loaded = kb._credentials()
            with patch("kalshi_balance.time.time_ns", return_value=1700000000000000000):
                headers = kb._headers(ident, loaded)
            self.assertEqual(headers["KALSHI-ACCESS-KEY"], ident)
            self.assertEqual(headers["KALSHI-ACCESS-TIMESTAMP"], "1700000000000")
            signature = base64.b64decode(headers["KALSHI-ACCESS-SIGNATURE"], validate=True)
            message = b"1700000000000GET/trade-api/v2/portfolio/balance"
            if isinstance(key, ed25519.Ed25519PrivateKey):
                key.public_key().verify(signature, message)
                self.ident.rename(self.folder / "key-id.txt")
            else:
                pss = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32)
                key.public_key().verify(signature, message, pss, hashes.SHA256())
