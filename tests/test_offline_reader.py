"""The offline reader may defer parsing, never evidence validation."""
import shutil
import subprocess
import unittest

from build_preview import offline_studies
from discovery import bundle


class ReaderTests(unittest.TestCase):
    def test_safe_inline_and_reject_unexpected_wrapper(self):
        with self.assertRaises(ValueError):
            offline_studies(b"unexpected")
        self.assertNotIn("<", offline_studies(b'globalThis.EquitAI={"demo":"</script>"};'))

    @unittest.skipUnless(shutil.which("node"), "Node needed for browser data comparison")
    def test_all_studies_are_identical_and_cached(self):
        original = bundle()
        check = r"""
const assert = require('node:assert/strict');
const data = globalThis.EquitAI;
const keys = Object.keys(data);
for (const key of keys) {
  assert.equal(typeof Object.getOwnPropertyDescriptor(data, key).get, 'function');
  const value = data[key];
  assert.equal(Object.getOwnPropertyDescriptor(data, key).get, undefined);
  assert.strictEqual(data[key], value);
}
assert.deepStrictEqual(Object.keys(data), keys);
assert.deepStrictEqual(data, expected);
"""
        source = original.decode("ascii") + "const expected=globalThis.EquitAI;" + offline_studies(original) + check
        subprocess.run(["node", "-"], input=source, text=True, check=True, timeout=60)
