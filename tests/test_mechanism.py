"""Tests for the multi-patch mechanism.

Run from the repository root::

    python -m unittest discover tests

Tests that need the stock image are skipped unless the environment variable
``BMPCC_STOCK`` points to ``data-bd73.bin`` from Camera Setup 2.8.1.  The image
is never committed (see ``.gitignore``).
"""

import contextlib
import datetime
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
        with open(STOCK, "rb") as f:
            cls.data = f.read()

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


class YearBaseGuards(unittest.TestCase):
    """The guards of rtc-year-base, with a fixed 'today' so they never rot."""

    TODAY = datetime.date(2026, 12, 14)

    def levels(self, n):
        return {i.level for i in check(["rtc-year-base"], {"year_base": n}, self.TODAY)
                if i.code == "param-year_base"}

    def test_accepted_values(self):
        for n in (2020, 2024, 2025, 2026, 2000):
            self.assertNotIn("error", self.levels(n), n)

    def test_not_a_multiple_of_four_is_fine(self):
        self.assertNotIn("error", self.levels(2025))

    def test_later_than_this_year_is_refused(self):
        self.assertIn("error", self.levels(2027))
        self.assertIn("error", self.levels(2028))

    def test_too_old_for_the_99_year_window_is_refused(self):
        self.assertIn("error", self.levels(1927 - 1))
        self.assertNotIn("error", self.levels(1927))

    def test_before_2000_only_warns(self):
        self.assertEqual(self.levels(1990) & {"error", "warn"}, {"warn"})

    def test_must_be_an_integer(self):
        issues = check(["rtc-year-base"], {"year_base": "abc"}, self.TODAY)
        self.assertTrue(any(i.level == "error" for i in issues))

    def test_default_is_2024(self):
        self.assertEqual(PATCHES["rtc-year-base"].params[0].default, 2024)


class Combinations(unittest.TestCase):
    def codes(self, keys, params=None):
        return {i.code for i in check(keys, params)}

    def test_version_bump_with_year_base_warns_unless_2_1(self):
        keys = ["version-bump", "rtc-year-base"]
        self.assertIn("combo-version-resync", self.codes(keys, {"version": "2.2"}))
        self.assertNotIn("combo-version-resync", self.codes(keys, {"version": "2.1"}))

    def test_sd_fix_no_longer_warns_since_it_was_tested_on_hardware(self):
        for keys in (["sd-highspeed-fix"],
                     ["fix-time-adjust", "sd-highspeed-fix"],
                     ["fix-time-adjust", "rtc-year-base", "dng-native-res",
                      "sd-highspeed-fix"]):
            codes = self.codes(keys)
            self.assertNotIn("combo-sd-untested", codes)
            self.assertNotIn("sd-untested", codes)

    def test_only_known_broken_patches_are_experimental(self):
        self.assertFalse(PATCHES["dng-native-res"].experimental)
        self.assertNotIn("experimental", self.codes(["dng-native-res"]))
        self.assertTrue(PATCHES["enable-60p"].experimental)

    def test_rtc_year_base_has_the_resync_notice(self):
        self.assertIn("resync-clock", self.codes(["rtc-year-base"]))


@needs_stock
class GoldenHashes(unittest.TestCase):
    """Output must be byte-identical to the images verified on the camera."""

    DAILY = ["fix-time-adjust", "rtc-year-base", "dng-native-res"]
    FULL = {
        "p1": (["fix-time-adjust"],
               "d175b24c667c948275d37cda0de39d4b44c0ba71c3c93694f326b77aff73bf48"),
        "p1p2": (["fix-time-adjust", "rtc-year-base"],
                 "26b1aa725b3b1acfa57d95bec898920e9ddc305e8e77c91f0f1f4fa9ee890dab"),
        "p1p3": (["fix-time-adjust", "dng-native-res"],
                 "a62c8c74b958501df2d6061ad5e6f749ccb3c17766ba4e30f783438c3a62ce64"),
        "p1p2p3": (DAILY,
                   "5b93d59b567a4fd35105ee4bfbe711cff9774e529a6963ff619dc59c3a33ee64"),
        # Kranski's bd73_281_HSFIX.bin (stock + 3 words)
        "sd": (["sd-highspeed-fix"],
               "41c3610ecd5d4cf60c5b28d2cd8a7ddcd7ae11734f8cbebb96eed434313e9206"),
        # flashed and tested on the camera 2026-12-15 (all four patches)
        "p1p2p3sd": (DAILY + ["sd-highspeed-fix"],
                     "9f5f8d62f368a6ea8ef6092dc9963f3b1d925900288eec246f17f499684351e8"),
    }
    YEAR_BASE_PREFIX = {2020: "5e4a72c8732579e6", 2026: "4554c095fef52662"}

    @classmethod
    def setUpClass(cls):
        with open(STOCK, "rb") as f:
            cls.data = f.read()

    def test_full_hashes(self):
        for name, (keys, want) in self.FULL.items():
            got = hashlib.sha256(build_selected(self.data, keys)).hexdigest()
            self.assertEqual(got, want, name)

    def test_year_base_images_checked_on_the_camera(self):
        for n, want in self.YEAR_BASE_PREFIX.items():
            out = build_selected(self.data, self.DAILY, {"year_base": n})
            self.assertTrue(hashlib.sha256(out).hexdigest().startswith(want), n)

    def test_order_given_does_not_matter(self):
        a = build_selected(self.data, self.DAILY)
        b = build_selected(self.data, list(reversed(self.DAILY)))
        self.assertEqual(a, b)

    def test_year_base_later_than_this_year_is_refused(self):
        with self.assertRaises(ValueError):
            build_selected(self.data, ["rtc-year-base"], {"year_base": 2100})

    def test_all_four_stack_without_a_write_conflict(self):
        keys = self.DAILY + ["sd-highspeed-fix"]
        self.assertIsNotNone(build_selected(self.data, keys))

    def test_patch_cannot_be_applied_twice(self):
        # a second application sees non-stock bytes and must refuse
        from bmpcc_pipeline.patcher import FirmwareImage
        img = FirmwareImage(self.data)
        patch = PATCHES["fix-time-adjust"]
        img.owner = patch.key
        patch.apply(img)
        with self.assertRaises(ValueError):
            patch.apply(img)

    def test_patch_output_is_not_accepted_as_stock(self):
        once = build_selected(self.data, ["fix-time-adjust"])
        with self.assertRaises(ValueError):
            build_selected(once, ["fix-time-adjust"])


if __name__ == "__main__":
    unittest.main()
