"""Remembered GUI settings: defaults, round trip, and tolerance of bad files."""

import os
import tempfile
import unittest
from pathlib import Path

from bmpcc_pipeline import settings


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name) / "sub" / "settings.json"

    def test_missing_file_gives_defaults(self):
        self.assertEqual(settings.load(self.path), {"lang": "en", "view": "detailed"})

    def test_round_trip_creates_folder(self):
        self.assertTrue(settings.save({"lang": "zh", "view": "simple"}, self.path))
        self.assertEqual(settings.load(self.path), {"lang": "zh", "view": "simple"})

    def test_bad_values_fall_back_one_by_one(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text('{"lang": "fr", "view": "simple", "x": 1}', encoding="utf-8")
        self.assertEqual(settings.load(self.path), {"lang": "en", "view": "simple"})

    def test_garbage_file_gives_defaults(self):
        self.path.parent.mkdir(parents=True)
        for text in ("not json", "[1, 2]", ""):
            self.path.write_text(text, encoding="utf-8")
            self.assertEqual(settings.load(self.path), settings.DEFAULTS)

    def test_save_ignores_unknown_keys_and_values(self):
        settings.save({"lang": "zh", "view": "weird", "extra": 1}, self.path)
        self.assertEqual(settings.load(self.path), {"lang": "zh", "view": "detailed"})

    def test_save_failure_is_reported_not_raised(self):
        blocker = Path(self.dir.name) / "file"
        blocker.write_text("x", encoding="utf-8")
        self.assertFalse(settings.save({"lang": "zh"}, blocker / "settings.json"))

    def test_environment_override(self):
        old = os.environ.get("BMPCC_SETTINGS")
        os.environ["BMPCC_SETTINGS"] = str(self.path)
        try:
            self.assertEqual(settings.settings_path(), self.path)
        finally:
            if old is None:
                del os.environ["BMPCC_SETTINGS"]
            else:
                os.environ["BMPCC_SETTINGS"] = old


if __name__ == "__main__":
    unittest.main()
