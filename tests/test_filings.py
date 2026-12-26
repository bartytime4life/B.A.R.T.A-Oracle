"""Synthetic metadata for isolated tests. No SEC access required."""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import filings as f

KEY, CUTOFF = "321", "2026-02-12T16:00:00Z"
TEST_ID = "Test Client research@example.invalid"


def fixture():
    return {
        "cik": "0000000321", "name": "Do not import current identities",
        "filings": {"files": [{"name": "do-not-follow.json"}], "recent": {
            "form": ["10-K/A", "8-K", "4", "10-Q", "10-K"],
            "filingDate": ["2026-02-12", "2026-02-12", "", "2025-11-01", "2026-01-25"],
            "acceptanceDateTime": ["2026-02-12T16:00:00.001Z", "2026-02-12T11:00:00-05:00",
                                   "", "2025-11-01T12:00:00Z", "2026-01-25T14:07:04Z"],
            "accessionNumber": [f"0000000654-26-{k:06d}" for k in range(1, 6)],
            "primaryDocument": ["later.htm", "event.htm", "", "quarter.htm", "annual-2025.htm"],
            "reportDate": ["2025-12-31", "", "", "2025-09-30", "2025-12-31"],
        }}}


class FilingTests(unittest.TestCase):
    def test_cutoff_and_urls(self):
        candidates, observed = f.index(f.encode(fixture()), KEY, CUTOFF)
        self.assertEqual([r["form"] for r in candidates["rows"]], ["10-Q", "10-K", "8-K"])
        self.assertEqual(observed["rows"], [])
        row = candidates["rows"][-1]
        self.assertEqual(row["acceptedUTC"], CUTOFF)
        self.assertIsNone(row["periodEnd"])
        self.assertIsNone(row["publicAt"])
        self.assertEqual(row["primaryUrl"],
                         "https://www.sec.gov/Archives/edgar/data/321/000000065426000002/event.htm")
        self.assertTrue(row["indexUrl"].endswith("/0000000654-26-000002-index.html"))
        self.assertNotIn("later.htm", str(candidates))
        self.assertNotIn("current identities", str(candidates))
        self.assertFalse(observed["tradeEligible"])

    def test_amendment_does_not_replace_original(self):
        later = "2026-02-12T16:00:01Z"
        for typ in ("10-K/A", "10-Q/A", "8-K/A"):
            source = fixture()
            source["filings"]["recent"]["form"][0] = typ
            candidates, replay = f.index(f.encode(source), 321, later, captured=later)
            self.assertEqual(len(candidates["rows"]), 4)
            self.assertTrue(replay["rows"][-1]["amendment"])
            self.assertIn(typ[:-2], [r["form"] for r in replay["rows"]])
            self.assertEqual(replay["observedAt"], later)

    def test_after_cutoff_receipt_hides_candidates(self):
        _, replay = f.index(f.encode(fixture()), KEY, CUTOFF, captured="2026-02-12T16:00:00.001Z")
        self.assertEqual(replay["rows"], [])
        self.assertIsNone(replay["observedAt"])

    def test_future_filing_day_excluded_even_if_timestamp_earlier(self):
        source = fixture()
        source["filings"]["recent"]["filingDate"][1] = "2026-02-13"
        result, _ = f.index(f.encode(source), KEY, CUTOFF)
        self.assertEqual(len(result["rows"]), 2)

    def test_invalid_issuer_or_time(self):
        for value in (0, "0000000000", 12345678901, True, "32/1", "-1", "１２３", "123?foo"):
            with self.assertRaises(ValueError):
                f.endpoint(value)
        for value in ("2026-01-18", "2026-01-18T04:00:00", "2026-01-18T04:00:00-00:00", "today"):
            with self.assertRaises(ValueError):
                f.instant(value)
        with self.assertRaises(ValueError):
            f.index(f.encode(fixture()), "322", CUTOFF)

    def test_untrusted_contents(self):
        for field, value in [
            ("primaryDocument", "../../file.htm"), ("primaryDocument", "javascript:alert(1)"),
            ("primaryDocument", "abc.htm?redirect"), ("primaryDocument", "//other.host/test"),
            ("accessionNumber", "0000000654-26-000002"), ("accessionNumber", "n/a"),
            ("acceptanceDateTime", "2026-04-11T22:00:00"), ("filingDate", "2026-04-31"),
            ("reportDate", "2027-12-31"),
        ]:
            source = fixture()
            source["filings"]["recent"][field][0] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                f.index(f.encode(source), KEY, CUTOFF)
        source = fixture()
        source["filings"]["recent"]["form"].pop()
        with self.assertRaises(ValueError):
            f.index(f.encode(source), KEY, CUTOFF)
        for blob in (b"", b'{"a":1,"a":2}', b'{"a":NaN}', b"{}" * (f.MAX_BYTES // 2 + 1)):
            with self.assertRaises(ValueError):
                f.decode(blob)

    def test_offline_archive_is_raw_and_never_fetches(self):
        with tempfile.TemporaryDirectory() as tmp, patch("filings.fetch") as blocked:
            folder = Path(tmp)
            raw = json.dumps(fixture(), indent=2).encode() + b"\n"
            local = folder / "src.json"
            local.write_bytes(raw)
            result = f.ingest(KEY, CUTOFF, folder, local=local)
            target = folder / result["folder"]
            receipt = f.decode((target / "receipt.json").read_bytes())
            self.assertEqual(receipt["origin"], "unverified_local")
            self.assertIsNone(receipt["requestUrl"])
            self.assertEqual(result["rawSha256"], f.digest(raw))
            self.assertEqual(result["observedCount"], 0)
            self.assertEqual((target / "submissions.json").read_bytes(), raw)
            for name, expected in receipt["sha256"].items():
                self.assertEqual(f.digest((target / name).read_bytes()), expected)
            with self.assertRaises(ValueError):
                f.ingest(KEY, CUTOFF, folder)
            with self.assertRaises(ValueError):
                f.ingest(KEY, CUTOFF, folder, local=local, online=True)
            blocked.assert_not_called()

    def test_one_fixed_request_and_private_header(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {f.AGENT: TEST_ID}), \
                patch("filings.request.build_opener") as builder, patch("filings.datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 2, 12, 16, tzinfo=timezone.utc)
            http = builder.return_value
            reply = http.open.return_value.__enter__.return_value
            reply.status = 200
            reply.geturl.return_value = "https://data.sec.gov/submissions/CIK0000000321.json"
            reply.read.return_value = f.encode(fixture())
            output = f.ingest(KEY, "capture", Path(tmp), online=True)
            http.open.assert_called_once()
            query = http.open.call_args.args[0]
            self.assertEqual(query.full_url, reply.geturl.return_value)
            self.assertEqual(query.get_method(), "GET")
            self.assertEqual(query.get_header("User-agent"), TEST_ID)
            self.assertEqual(output["observedCount"], 3)
            self.assertNotIn(TEST_ID, str(output))
            for path in (Path(tmp) / output["folder"]).iterdir():
                self.assertNotIn(TEST_ID.encode(), path.read_bytes())

    def test_identity_and_redirect_guard(self):
        with patch("filings.request.build_opener") as builder:
            for agent in ("", "just a name", "A Name x@y.z\r\nX-header: injected", "a" * 256):
                with patch.dict("os.environ", {f.AGENT: agent}), self.assertRaises(ValueError):
                    f.fetch(KEY)
            builder.assert_not_called()
            with patch.dict("os.environ", {f.AGENT: TEST_ID}):
                builder.return_value.open.side_effect = OSError(TEST_ID)
                with self.assertRaises(ValueError) as exc:
                    f.fetch(KEY)
                self.assertNotIn(TEST_ID, str(exc.exception))
            with self.assertRaises(ValueError):
                f.RefuseRedirect().redirect_request(None, None, 302, "", {}, "https://example.invalid")
