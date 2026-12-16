"""The Simple view's text (``Patch.simple``): present, short, and consistent."""

import unittest

from bmpcc_pipeline import patches

MAX_LINE_WORDS = 15      # English one-liner
MAX_LINE_CHARS_ZH = 40   # Chinese one-liner; file names and sizes such as exiftool count as characters
MAX_GOOD_WORDS = 20
MAX_GOOD_CHARS_ZH = 40


class SimpleTextTests(unittest.TestCase):
    def test_every_patch_has_both_languages(self):
        for p in patches.PATCHES.values():
            with self.subTest(patch=p.key):
                self.assertIsNotNone(p.simple, "no Simple text")
                for lang in ("en", "zh"):
                    s = p.simple[lang]
                    self.assertTrue(s["name"].strip())
                    self.assertTrue(s["line"].strip())
                self.assertEqual(len(p.simple["en"]["good"]), len(p.simple["zh"]["good"]))

    def test_lengths_stay_short(self):
        for p in patches.PATCHES.values():
            with self.subTest(patch=p.key):
                en, zh = p.simple["en"], p.simple["zh"]
                self.assertLessEqual(len(en["line"].split()), MAX_LINE_WORDS)
                self.assertLessEqual(len(zh["line"]), MAX_LINE_CHARS_ZH)
                for text in en["good"]:
                    self.assertLessEqual(len(text.split()), MAX_GOOD_WORDS)
                for text in zh["good"]:
                    self.assertLessEqual(len(text), MAX_GOOD_CHARS_ZH)

    def test_year_placeholder_only_where_a_year_is_known(self):
        for p in patches.PATCHES.values():
            with self.subTest(patch=p.key):
                has_year = any(q.id == "year_base" for q in p.params)
                for lang in ("en", "zh"):
                    s = p.simple[lang]
                    self.assertEqual("{year}" in s["line"], has_year)
                    self.assertTrue(all("{" not in g for g in s["good"]))

    def test_good_to_know_is_kept_small(self):
        for p in patches.PATCHES.values():
            with self.subTest(patch=p.key):
                self.assertLessEqual(len(p.simple["en"]["good"]), 2)

    def test_simple_text_fills_in_the_year(self):
        p = patches.get_patch("rtc-year-base")
        for lang, needle in (("en", "2022"), ("zh", "2022")):
            name, line, good = p.simple_text(lang, year=2022)
            self.assertIn(needle, line)
            self.assertNotIn("{year}", line)
        self.assertIn("{year}", p.simple_text("en")[1])

    def test_simple_text_falls_back_without_declaration(self):
        class Bare(patches.Patch):
            key = "bare"
            name = "Bare patch"
            summary = "Does nothing."

        self.assertEqual(Bare().simple_text("en"), ("Bare patch", "Does nothing.", ()))

    def test_to_dict_adds_simple_and_keeps_old_fields(self):
        old_fields = {"key", "code", "category", "status", "experimental", "name", "summary",
                      "description", "limits", "side_effects", "verified", "notes", "writes",
                      "credits", "params"}
        for p in patches.PATCHES.values():
            with self.subTest(patch=p.key):
                d = p.to_dict()
                self.assertTrue(old_fields <= set(d))
                self.assertEqual(set(d) - old_fields, {"simple"})
                self.assertEqual(set(d["simple"]), {"name", "line", "good", "after"})
                self.assertEqual(d["simple"]["name"]["en"], p.simple["en"]["name"])
                self.assertEqual(d["simple"]["name"]["zh"], p.simple["zh"]["name"])

    def test_after_flashing_has_one_sentence_per_side_effect(self):
        for p in patches.PATCHES.values():
            with self.subTest(patch=p.key):
                for lang in ("en", "zh"):
                    self.assertEqual(len(p.simple_after(lang)), len(p.side_effects))
                    self.assertTrue(all(x.strip() for x in p.simple_after(lang)))
        # without its own wording the side effect is used as it is
        self.assertEqual(patches.get_patch("fix-time-adjust").simple_after("en"), ())

    def test_resync_label_follows_side_effects(self):
        # the Simple view shows "Needs clock re-sync" from the side effect, not from its own text
        resync = [k for k, p in patches.PATCHES.items()
                  if any(s.code == "resync-clock" for s in p.side_effects)]
        self.assertEqual(resync, ["rtc-year-base"])


if __name__ == "__main__":
    unittest.main()
