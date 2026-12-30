"""Every private-looking value here is invented and split so the check can read this file."""
import contextlib
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import check_public as check

OWNER = ("bartytime4life", "203533328+bartytime4life" + "@users.noreply.github.com")
OUTSIDER = ("Sample Person", "sample.person" + "@mail-host.com")

BLOCKED = {
    "Social Security": ["219-" + "09-9999", "SSN: " + "219099999"],
    "account, routing": ["Account number " + "Z00012345", '{"account_number":"' + '000123456789"}',
                         "routing: " + "000000000", "acct # " + "0001-2345", "my account is " + "00012345"],
    "account export": ["Account " + "Number,Symbol,Quantity\n", "<ACCT" + "ID>x"],
    "API key ID": ["key_id = '" + "00000000-0000-4000-8000-000000000000'",
                   "\n" + "00000000-0000-4000-8000-000000000000\n"],
    "access token": ["ghp" + "_" + "a" * 36, "AKIA" + "A" * 16],
    "personal finances": ["my " + "checking balance is $1,234", "My " + "net worth: 250k",
                          "my " + "salary = 50000"],
    "payment card": ["4111 1111 1111 " + "1111", "3782-822463-" + "10005"],
    "email": ["sample.person" + "@mail-host.com"],
}
ALLOWED = [
    "Starting cash | $10,000 of simulated capital", "accession 0000950123-10-012345",
    "2013-01-31", "1111 2222 3333 4444", "account for 2015 results", "phase 219-09-99991",
    "https://files.test/05180dde-6d4d-4d87-b111-000000000000/x.pdf", "me@example.org",
    "my portfolio review",
    "the balance was $1,234 million", '"cash":[2329000000,1248300000]',
    "member of the 2014 class", "customer count: 12",
]


class RuleTests(unittest.TestCase):
    def test_blocks_invented_personal_details(self):
        for rule, samples in BLOCKED.items():
            for sample in samples:
                with self.subTest(rule=rule, sample=sample), self.assertRaisesRegex(ValueError, rule):
                    check.scan("notes.md", b"First line\n" + sample.encode())

    def test_allows_research_text(self):
        for sample in ALLOWED:
            with self.subTest(sample=sample):
                check.scan("notes.md", sample.encode())

    def test_browser_downloads_and_renamed_copies(self):
        data = b'{"view":"journal","researchOnly":true,"generatedAt":"demo","oracle":"0.1","events":[]}'
        for name, content in (("downloads/Oracle-journal.json", b"{}"),
                              ("copy.txt", data), ("unknown", b"\xef\xbb\xbf" + data)):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "private Oracle export"):
                check.scan(name, content)
        check.scan("evidence/sample.json", b'{"view":"research","researchOnly":true}')
        check.scan("snippet.txt", b'{invalid')

    def test_export_names(self):
        for name in ("a/bank-statement.csv", "1099-DIV 2025.pdf", "w2.pdf", "x.qfx",
                     "Portfolio_Positions_Jan.csv", "tax return.xlsx"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "financial record"):
                check.scan(name, b"")
        for name in ("statement16.py", "evidence/statement16.json", "docs/STATEMENTS.md", "tests/test_returns.py"):
            check.scan(name, b"")

    def test_reviewed_file_must_not_change(self):
        with patch.dict(check.REVIEWED, {"x.bin": check.hashlib.sha256(b"\0a").hexdigest()}):
            check.scan("x.bin", b"\0a")
            with self.assertRaises(ValueError):
                check.scan("x.bin", b"\0b")


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        real = subprocess.check_output
        mock = patch.object(check.subprocess, "check_output",
                            lambda args, **kw: real(args, cwd=self.folder, stderr=subprocess.DEVNULL, **kw))
        mock.start()
        self.addCleanup(mock.stop)
        check.git("init", "-q")
        self.base = self.commit({"a.txt": "clean"})

    def commit(self, files, message="Change", who=OWNER):
        for name, text in files.items():
            path = self.folder / name
            path.unlink() if text is None else path.write_text(text)
        check.git("add", "-A")
        names = {"GIT_%s_%s" % (role, part): value for role in ("AUTHOR", "COMMITTER")
                 for part, value in zip(("NAME", "EMAIL"), who)}
        with patch.dict(os.environ, names):
            check.git("-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
                      "commit", "-q", "--allow-empty", "-m", message)
        return check.git("rev-parse", "HEAD").decode().strip()

    def pull(self, head, title="Title", body=None):
        return check.ci({"pull_request": {"title": title, "body": body,
                                          "head": {"sha": head}, "base": {"sha": self.base}}})

    def first_push(self, head):
        check.git("update-ref", "refs/remotes/origin/main", self.base)
        return check.ci({"before": "0" * 40, "after": head, "repository": {"default_branch": "main"}})

    def test_clean_change_passes(self):
        head = self.commit({"b.txt": "research"})
        self.assertEqual(self.pull(head), [])
        self.assertEqual(check.ci({"before": self.base, "after": head}), [])
        self.assertEqual(self.first_push(head), [])
        self.assertEqual(check.ci({}), [])

    def test_finds_content_removed_later_without_repeating_it(self):
        secret = BLOCKED["Social Security"][0]
        self.commit({"b.txt": secret})
        head = self.commit({"b.txt": None})
        for found in (self.pull(head), self.first_push(head)):
            self.assertEqual(len(found), 1)
            self.assertIn("b.txt: line 1: possible Social Security number", found[0])
            self.assertNotIn(secret, found[0])

    def test_hides_private_file_names(self):
        number = "000" + "12345678"
        for name in ("bank-statement-%s.csv" % number, "account number %s.txt" % number, "%s.txt" % number):
            with self.subTest(name=name):
                found = self.pull(self.commit({name: BLOCKED["email"][0]}))
                self.assertEqual(len(found), 2)
                self.assertNotIn(number, "".join(found))
                self.base = self.commit({name: None})

    def test_finds_message_author_and_pull_request_text(self):
        self.assertIn("message", self.pull(self.commit({}, BLOCKED["personal finances"][0]))[0])
        self.base = check.git("rev-parse", "HEAD").decode().strip()
        found = self.pull(self.commit({}, who=OUTSIDER), body=BLOCKED["email"][0])
        self.assertEqual([x.split(":")[0] for x in found], ["pull request body", "new commits"])
        self.assertIn("unapproved author", found[1])
        self.assertNotIn(OUTSIDER[1], "".join(found))
        self.assertEqual(check.ci({"before": self.base, "after": check.git("rev-parse", "HEAD").decode().strip()}), [])

    def test_staged_check_blocks_before_a_commit(self):
        names = {"GIT_%s_%s" % (role, part): value for role in ("AUTHOR", "COMMITTER")
                 for part, value in zip(("NAME", "EMAIL"), OWNER)}
        with patch.dict(os.environ, names), contextlib.redirect_stdout(io.StringIO()):
            check.staged()
            (self.folder / "b.txt").write_text(BLOCKED["payment card"][0])
            check.git("add", "b.txt")
            with self.assertRaisesRegex(SystemExit, "b.txt: line 1: possible payment card"):
                check.staged()


if __name__ == "__main__":
    unittest.main()
