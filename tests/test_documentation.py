"""Exercise the same offline documentation checks in the standard test suite."""
from contextlib import redirect_stdout
from io import StringIO
import unittest

from scripts import check_docs


class DocumentationTests(unittest.TestCase):
    def test_guide_integrity(self):
        output = StringIO()
        with redirect_stdout(output):
            status = check_docs.main()
        self.assertEqual(status, 0, output.getvalue())

    def test_duplicate_headings(self):
        self.assertEqual(list(check_docs.headings('# A B\n## A B\n## A · C')),
                         ['a-b', 'a-b-1', 'a--c'])
