"""Log line colours and the section numbering in the GUI text."""
import unittest

from bmpcc_pipeline import gui_text
from bmpcc_pipeline.gui import LOG_TAGS, log_tag


class LogTagTests(unittest.TestCase):
    def test_classification(self):
        cases = {
            "ERROR: boom": "err",
            "  note: After flashing, re-sync the time": "warn",
            "  Note: the updater may say 'failed' even when it worked": "warn",
            "  wrote C:/x/data-bd73-patched.bin (3463262 bytes)": "ok",
            "  staged data-bd73.bin": "ok",
            "  launched CameraSetup.exe": "ok",
            "  restored": "ok",
            "  backed up stock -> data-bd73.stock.bin": "ok",
            "  version=2.1  digest_ok=True  sections_ok=True": "ok",
            "  digest_ok: True": "ok",
            "Building: fix-time-adjust -> rtc-year-base": "head",
            "Staging patched image…": "head",
            "  (this can take a few seconds)": "",
            "  sha256=9f5f8d62": "",
            "": "",
        }
        for line, tag in cases.items():
            with self.subTest(line=line):
                self.assertEqual(log_tag(line), tag)

    def test_every_tag_is_configured(self):
        for tag in ("ok", "warn", "err", "head"):
            self.assertIn(tag, LOG_TAGS)


class SectionNumberingTests(unittest.TestCase):
    def test_four_sections_and_references_agree(self):
        text = gui_text.TEXT
        self.assertTrue(text["sec_stock"]["en"].startswith("1."))
        self.assertTrue(text["sec_patches"]["en"].startswith("2."))
        self.assertTrue(text["sec_output"]["en"].startswith("3."))
        self.assertTrue(text["sec_flash"]["en"].startswith("4."))
        self.assertNotIn("sec_build", text)
        for key in ("none_selected", "dlg_built_body"):
            for lang in ("en", "zh"):
                s = text[key][lang]
                self.assertNotIn("5", s.replace("{path}", ""), (key, lang))

    def test_two_column_texts_exist_in_both_languages(self):
        for key in ("desc_title", "cli_copy", "cli_copied"):
            entry = gui_text.TEXT[key]
            self.assertTrue(entry["en"] and entry["zh"], key)

    def test_short_checkbox_label_exists_in_both_languages(self):
        entry = gui_text.TEXT["allow_same_version_short"]
        self.assertTrue(entry["en"] and entry["zh"])
        self.assertLess(len(entry["en"]), 40)


if __name__ == "__main__":
    unittest.main()
