"""Every study must be connected everywhere, and one broken study must stay contained."""
import ast
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import discovery
import oracle

ROOT = Path(oracle.__file__).resolve().parent
PREFIX = "globalThis.EquitAI="
# Offline tools and the opt-in Linux desktop launcher. The default app never needs these packages.
OPTIONAL = {
    "chronology_check.py": {"numpy", "scipy"}, "ghost_check.py": {"numpy", "scipy"}, "missing_intervals_check.py": {"numpy", "scipy"},
    "kalshi_balance.py": {"cryptography"}, "linux_desktop.py": {"gi"},
    "key_store.py": {"cryptography", "gi"}, "key_window.py": {"gi"}, "contact_window.py": {"gi"}, "stock_key_window.py": {"gi"},
    "statement16_check.py": {"numpy", "scipy"}, "statement_review.py": {"lxml"},
    "trajectory_replication.py": {"numpy", "scipy"},
}


class WiringTests(unittest.TestCase):
    def test_local_imports_exist(self):
        for path in sorted(ROOT.glob("*.py")):
            allowed = sys.stdlib_module_names | OPTIONAL.get(path.name, set())
            for node in ast.walk(ast.parse(path.read_text("utf-8"))):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module]
                else:
                    continue
                for name in names:
                    top = name.split(".")[0]
                    self.assertTrue(top in allowed or (ROOT / f"{top}.py").is_file(),
                                    f"{path.name} imports missing module {top}")

    def test_page_scripts_match_the_server(self):
        page = (ROOT / "web/index.html").read_text("utf-8")
        scripts = re.findall(r'<script src="([^"]+)"></script>', page)
        self.assertEqual(len(scripts), len(set(scripts)))
        served = {name for name in oracle.STATIC.values() if name.endswith(".js")}
        self.assertEqual(set(scripts), served | {"equitai.js"})
        self.assertEqual({p.name for p in (ROOT / "web").glob("*.js")}, served)

    def test_study_pages_match_the_data(self):
        app = (ROOT / "web/app.js").read_text("utf-8")
        block = re.search(r"const studies = \{(.*?)\n\};", app, re.S)[1]
        needed = {page: set(re.findall(r'"(\w+)"', keys))
                  for page, keys in re.findall(r"(\w+): \[(.*?)\]", block, re.S)}
        self.assertEqual(set().union(*needed.values()), set(discovery.STUDIES))
        pages = re.search(r"const pages = \{(.*?)\n\};", app, re.S)[1]
        self.assertLessEqual(set(needed), set(re.findall(r"^\s*(\w+):", pages, re.M)))
        code = "".join(p.read_text("utf-8") for p in (ROOT / "web").glob("*.js"))
        for page in needed:
            self.assertRegex(code, rf"(?m)^function {page}\(")

    def test_local_document_links_exist(self):
        for path in [ROOT / "README.md", *(ROOT / "docs").glob("*.md")]:
            for link in re.findall(r"\]\(([^)#\s]+)", path.read_text("utf-8")):
                if not re.match(r"[a-z]+:", link):
                    self.assertTrue((path.parent / link).exists(), f"{path.name} links to {link}")

    def test_one_broken_study_stays_contained(self):
        broken = {**discovery.STUDIES, "xray": ("module_that_is_missing", "release")}
        self.addCleanup(discovery.dashboard.cache_clear)
        discovery.dashboard.cache_clear()
        notice = StringIO()
        with (patch.object(discovery, "STUDIES", broken), tempfile.TemporaryDirectory() as home,
              redirect_stderr(notice)):
            with oracle.OracleServer(Path(home)) as server:
                data = json.loads(server.scores[len(PREFIX):-1])
                self.assertTrue(server.core.dispatch("status")["verified"])
            with self.assertRaisesRegex(ValueError, "Studies unavailable: xray"):
                discovery.bundle()
        self.assertEqual(data["unavailable"], {"xray": "ModuleNotFoundError"})
        self.assertNotIn("xray", data)
        self.assertIn("coverage", data)
        self.assertIn("Study unavailable: xray", notice.getvalue())


if __name__ == "__main__":
    unittest.main()
