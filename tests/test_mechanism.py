"""Tests for the multi-patch mechanism.

Run from the repository root::

    python -m unittest discover tests

Tests that need the stock image are skipped unless the environment variable
``BMPCC_STOCK`` points to ``data-bd73.bin`` from Camera Setup 2.8.1.  The image
is never committed (see ``.gitignore``).
"""

import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bmpcc_pipeline import (  # noqa: E402
    PATCHES, PatchConflictError, build_patched, build_selected, check, ordered)
from bmpcc_pipeline import cli  # noqa: E402
from bmpcc_pipeline.patches import Patch  # noqa: E402

STOCK = os.environ.get("BMPCC_STOCK")
needs_stock = unittest.skipUnless(STOCK and os.path.exists(STOCK),
                                  "set BMPCC_STOCK to the stock data-bd73.bin")


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(list(argv))
        except SystemExit as e:  # argparse errors
            code = e.code
    return code, out.getvalue(), err.getvalue()


class _WriteAt(Patch):
    """A throw-away patch that writes one byte at a blob offset."""

    def __init__(self, key, offset, value=0):
        self.key, self.offset, self.value = key, offset, value

    def apply(self, image, **kwargs):
        image.write_at(self.offset, bytes([self.value]))


class RegistryAndChecks(unittest.TestCase):
    def test_order_is_registry_order_not_argument_order(self):
        keys = list(PATCHES)
        self.assertEqual([p.key for p in ordered(reversed(keys))], keys)

    def test_unknown_patch_is_an_error(self):
        self.assertEqual(check(["nope"])[0].level, "error")

    def test_empty_selection_is_an_error(self):
        self.assertEqual(check([])[0].code, "no-patch")

    def test_version_must_be_three_characters(self):
        issues = check(["version-bump"], {"version": "22"})
        self.assertTrue(any(i.level == "error" for i in issues))

    def test_experimental_is_flagged(self):
        issues = check(["enable-60p"])
        self.assertTrue(any(i.code == "experimental" for i in issues))

    def test_every_patch_serializes_with_both_languages(self):
        for p in PATCHES.values():
            d = p.to_dict()
            self.assertTrue(d["name"]["en"] and d["name"]["zh"], p.key)
            self.assertEqual(len(d["limits"]), len(p.limits), p.key)


class Cli(unittest.TestCase):
    def test_build_without_patch_lists_patches_and_fails(self):
        code, _, err = run_cli("build", "in.bin", "out.bin")
        self.assertEqual(code, 2)
        for key in PATCHES:
            self.assertIn(key, err)

    def test_list_json_is_valid(self):
        code, out, _ = run_cli("list", "--json")
        self.assertEqual(code, 0)
        self.assertEqual([p["key"] for p in json.loads(out)], list(PATCHES))

    def test_info_in_chinese(self):
        code, out, _ = run_cli("info", "version-bump", "--lang", "zh")
        self.assertEqual(code, 0)
        self.assertIn("版本", out)

    def test_flag_of_unselected_patch_is_refused(self):
        code, _, err = run_cli("build", "in.bin", "out.bin",
                               "--patch", "enable-60p", "--version", "2.3")
        self.assertEqual(code, 2)
        self.assertIn("not selected", err)

    def test_experimental_needs_consent(self):
        code, _, err = run_cli("build", "in.bin", "out.bin", "--patch", "enable-60p")
        self.assertEqual(code, 2)
        self.assertIn("--allow-experimental", err)


@needs_stock
class WithStock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = open(STOCK, "rb").read()

    def test_overlapping_writes_by_different_patches_are_refused(self):
        with self.assertRaises(PatchConflictError):
            build_patched(self.data, [_WriteAt("a", 0x1000), _WriteAt("b", 0x1000)],
                          dry_run=True)

    def test_same_patch_may_overlap_itself(self):
        build_patched(self.data, [_WriteAt("a", 0x1000)], dry_run=True)

    def test_non_overlapping_writes_are_accepted_in_either_order(self):
        a, b = _WriteAt("a", 0x1000, 1), _WriteAt("b", 0x2000, 2)
        x = build_patched(self.data, [a, b])
        y = build_patched(self.data, [b, a])
        self.assertEqual(hashlib.sha256(x).digest(), hashlib.sha256(y).digest())

    def test_not_stock_is_refused(self):
        with self.assertRaises(ValueError):
            build_selected(self.data[:-1], ["version-bump"])

    def test_dry_run_builds_nothing(self):
        self.assertIsNone(build_selected(self.data, ["version-bump"], dry_run=True))

    def test_cli_dry_run_writes_no_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out.bin")
            code, text, _ = run_cli("build", STOCK, out, "--patch", "version-bump",
                                    "--dry-run")
            self.assertEqual(code, 0, text)
            self.assertFalse(os.path.exists(out))

    def test_cli_build_writes_a_verified_image(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "out.bin")
            code, text, _ = run_cli("build", STOCK, out, "--patch", "version-bump",
                                    "--version", "2.5")
            self.assertEqual(code, 0, text)
            self.assertIn("digest_ok=True", text)
            self.assertTrue(os.path.getsize(out) > 0)


if __name__ == "__main__":
    unittest.main()
