import os
import sys
import builtins
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from palladium_appstore.patches import version_compare  # noqa: E402


def make_packages_module(update_lines=None, install_plan=None, check_result=None):
    module = types.ModuleType("palladium_ytdlp.packages")
    module.normalized_version_text = lambda value: str(value or "").strip()
    module.build_package_update_lines = lambda *args, **kwargs: list(update_lines or [])
    module.build_package_install_plan = lambda *args, **kwargs: install_plan or ([], [])
    module.check_package_updates = lambda *args, **kwargs: check_result
    return module


class VersionsMatchTests(unittest.TestCase):
    def test_equal_pep440_versions_match(self):
        self.assertTrue(version_compare.versions_match("1.0.0dev", "1.0.0.dev0"))
        self.assertTrue(version_compare.versions_match("2026.01.05", "2026.1.5"))

    def test_different_versions_do_not_match(self):
        self.assertFalse(version_compare.versions_match("1.0.0", "1.0.1"))

    def test_unparseable_versions_compare_as_text(self):
        self.assertFalse(version_compare.versions_match("not installed", "1.0.0"))
        self.assertTrue(version_compare.versions_match("unknown", "unknown"))


class ApplyTests(unittest.TestCase):
    def test_skips_fixed_palladium_versions(self):
        module = make_packages_module()
        module.versions_match = version_compare.versions_match
        original = module.build_package_update_lines

        self.assertFalse(version_compare.apply(module))
        self.assertIs(module.build_package_update_lines, original)

    def test_skips_unknown_module_layout(self):
        module = make_packages_module()
        del module.check_package_updates

        self.assertFalse(version_compare.apply(module))

    def test_compares_without_importing_after_apply(self):
        self.assertTrue(version_compare.apply(make_packages_module()))
        real_import = builtins.__import__

        def refuse_packaging(name, *args, **kwargs):
            if name.startswith(("packaging", "pip._vendor.packaging")):
                raise AssertionError(f"imported {name} after apply")
            return real_import(name, *args, **kwargs)

        with mock.patch.object(builtins, "__import__", refuse_packaging):
            self.assertTrue(version_compare.versions_match("1.0.0dev", "1.0.0.dev0"))

    def test_update_lines_drop_equal_versions(self):
        module = make_packages_module(update_lines=[
            "gallery-dl: 1.0.0dev -> 1.0.0.dev0",
            "yt-dlp: 2026.1.1 -> 2026.1.2",
            "curl-cffi: not installed -> 0.14.0",
        ])

        self.assertTrue(version_compare.apply(module))
        self.assertEqual(
            module.build_package_update_lines({}, {}),
            ["yt-dlp: 2026.1.1 -> 2026.1.2", "curl-cffi: not installed -> 0.14.0"],
        )

    def test_install_plan_drops_equal_versions(self):
        module = make_packages_module(install_plan=(
            ["gallery-dl==1.0.0.dev0", "yt-dlp==2026.1.2"],
            ["gallery-dl", "yt-dlp"],
        ))
        version_compare.apply(module)

        installed = {"gallery-dl": "1.0.0dev", "yt-dlp": "2026.1.1"}
        self.assertEqual(
            module.build_package_install_plan(installed, {}),
            (["yt-dlp==2026.1.2"], ["yt-dlp"]),
        )

    def test_install_plan_keeps_custom_specs(self):
        plan = (["gallery-dl==1.0.0.dev0"], ["gallery-dl"])
        module = make_packages_module(install_plan=plan)
        version_compare.apply(module)

        installed = {"gallery-dl": "1.0.0dev"}
        result = module.build_package_install_plan(installed, {}, package_source={"mode": "custom"})
        self.assertEqual(result, plan)

    def test_check_updates_reports_up_to_date_when_all_lines_equal(self):
        module = make_packages_module(check_result=(True, "gallery-dl: 1.0.0dev -> 1.0.0.dev0"))
        version_compare.apply(module)

        self.assertEqual(module.check_package_updates(), (False, version_compare.UP_TO_DATE_MESSAGE))

    def test_check_updates_keeps_real_updates(self):
        summary = "gallery-dl: 1.0.0dev -> 1.0.0.dev0\nyt-dlp: 2026.1.1 -> 2026.1.2"
        module = make_packages_module(check_result=(True, summary))
        version_compare.apply(module)

        self.assertEqual(module.check_package_updates(), (True, "yt-dlp: 2026.1.1 -> 2026.1.2"))

    def test_check_updates_leaves_other_messages(self):
        result = (True, "Custom packages will be installed on update.")
        module = make_packages_module(check_result=result)
        version_compare.apply(module)

        self.assertEqual(module.check_package_updates(), result)


if __name__ == "__main__":
    unittest.main()
