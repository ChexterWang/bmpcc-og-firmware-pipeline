import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bmpcc_pipeline import cli, patches  # noqa: E402
from bmpcc_pipeline.gui_model import PatchSelection  # noqa: E402

TODAY = datetime.date(2026, 12, 14)


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.s = PatchSelection()

    def test_nothing_selected_cannot_build(self):
        ev = self.s.evaluate(TODAY)
        self.assertFalse(ev.can_build)
        self.assertEqual(ev.order, [])
        self.assertEqual([i.code for i in ev.issues], ["no-patch"])

    def test_order_is_registry_order_not_click_order(self):
        for k in ("dng-native-res", "fix-time-adjust", "rtc-year-base"):
            self.s.set_selected(k, True)
        self.assertEqual(self.s.evaluate(TODAY).order,
                         ["fix-time-adjust", "rtc-year-base", "dng-native-res"])

    def test_defaults_are_left_out_of_the_cli(self):
        self.s.set_selected("rtc-year-base", True)
        self.assertNotIn("--year-base", self.s.evaluate(TODAY).cli)

    def test_customized_value_goes_to_the_cli_and_is_checked(self):
        self.s.set_selected("rtc-year-base", True)
        self.s.set_custom("rtc-year-base", "year_base", True)
        self.s.set_value("year_base", "2026")
        ev = self.s.evaluate(TODAY)
        self.assertIn("--year-base 2026", ev.cli)
        self.assertTrue(ev.can_build)
        self.s.set_value("year_base", "2028")
        ev = self.s.evaluate(TODAY)
        self.assertFalse(ev.can_build)
        self.assertIn(("rtc-year-base", "year_base"), ev.bad_params)

    def test_untick_customize_or_patch_restores_the_default(self):
        self.s.set_selected("rtc-year-base", True)
        self.s.set_custom("rtc-year-base", "year_base", True)
        self.s.set_value("year_base", "2020")
        self.s.set_custom("rtc-year-base", "year_base", False)
        self.assertEqual(self.s.value_of("rtc-year-base", "year_base"), "2024")
        self.s.set_custom("rtc-year-base", "year_base", True)
        self.assertEqual(self.s.value_of("rtc-year-base", "year_base"), "2024")
        self.s.set_value("year_base", "2020")
        self.s.set_selected("rtc-year-base", False)
        self.assertEqual(self.s.customized_params(), {})
        self.s.set_selected("rtc-year-base", True)
        self.assertEqual(self.s.value_of("rtc-year-base", "year_base"), "2024")

    def test_experimental_flag_and_resync_list(self):
        self.s.set_selected("enable-60p", True)
        self.s.set_selected("rtc-year-base", True)
        ev = self.s.evaluate(TODAY)
        self.assertEqual(ev.experimental, ["enable-60p"])
        self.assertEqual(ev.resync, ["rtc-year-base"])
        self.assertIn("--allow-experimental", ev.cli)
        self.assertNotIn("experimental", [i.code for i in ev.issues])

    def test_version_with_year_base_warns_but_can_build(self):
        self.s.set_selected("version-bump", True)
        self.s.set_selected("rtc-year-base", True)
        self.s.set_custom("version-bump", "version", True)
        ev = self.s.evaluate(TODAY)
        self.assertIn("combo-version-resync", [i.code for i in ev.issues])
        self.assertTrue(ev.can_build)

    def test_bad_version_is_marked(self):
        self.s.set_selected("version-bump", True)
        self.s.set_custom("version-bump", "version", True)
        self.s.set_value("version", "22")
        ev = self.s.evaluate(TODAY)
        self.assertFalse(ev.can_build)
        self.assertIn(("version-bump", "version"), ev.bad_params)

    def test_cli_line_parses_with_the_real_cli(self):
        """The line the GUI shows must be accepted by the CLI's own parser."""
        import shlex
        for keys, custom in (
            (["fix-time-adjust", "rtc-year-base", "dng-native-res"], {}),
            (["rtc-year-base"], {"year_base": "2026"}),
            (["version-bump"], {"version": "2.5"}),
            (["enable-60p"], {}),
        ):
            s = PatchSelection()
            for k in keys:
                s.set_selected(k, True)
            for pid, v in custom.items():
                key = next(k for k in keys for p in patches.get_patch(k).params if p.id == pid)
                s.set_custom(key, pid, True)
                s.set_value(pid, v)
            line = s.evaluate(TODAY).cli.replace("<stock.bin>", "a.bin").replace("<out.bin>", "b.bin")
            argv = shlex.split(line)[3:]  # drop "python -m bmpcc_pipeline.cli"
            ns = cli.build_parser().parse_args(argv)
            self.assertEqual(ns.cmd, "build")




class GuiTextTests(unittest.TestCase):
    def test_every_text_has_both_languages_and_matching_placeholders(self):
        import re
        from bmpcc_pipeline import gui_text
        for key, entry in gui_text.TEXT.items():
            self.assertTrue(entry.get("en") and entry.get("zh"), key)
            self.assertEqual(set(re.findall(r"\{(\w+)\}", entry["en"])),
                             set(re.findall(r"\{(\w+)\}", entry["zh"])), key)

    def test_unknown_language_is_refused(self):
        from bmpcc_pipeline import gui_text
        with self.assertRaises(ValueError):
            gui_text.set_lang("fr")


if __name__ == "__main__":
    unittest.main()
