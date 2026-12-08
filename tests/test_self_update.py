import os
import re
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from palladium_appstore.patches import self_update  # noqa: E402

OWN = self_update.PACKAGE_NAME


def make_packages_module(target_versions=None, plan=None, update_lines=None):
    target_versions = target_versions or {}
    module = types.ModuleType("palladium_ytdlp.packages")
    module.canonical_package_name = lambda name: re.sub(r"[-_.]+", "-", str(name or "").strip().lower())
    module.manual_payload_packages_path = lambda: "payload"
    module.version_from_install_target = lambda name, target: target_versions.get(target)
    module.bundled_runtime_package_source = lambda name: "payload"
    module.installed_version = lambda name, install_target=None: "original"
    module.build_package_install_plan = lambda *args, **kwargs: plan or ([], [])
    module.build_package_update_lines = lambda *args, **kwargs: list(update_lines or [])
    return module


class ApplySharedTests(unittest.TestCase):
    def test_adds_package_to_tracked_lists_once(self):
        module = types.ModuleType("palladium_ytdlp.shared")
        module.TRACKED_PACKAGES = ("yt-dlp", "pip")
        module.DISPLAY_PACKAGES = module.TRACKED_PACKAGES

        self.assertTrue(self_update.apply_shared(module))
        self.assertTrue(self_update.apply_shared(module))
        self.assertEqual(module.TRACKED_PACKAGES, ("yt-dlp", "pip", OWN))
        self.assertEqual(module.DISPLAY_PACKAGES, ("yt-dlp", "pip", OWN))

    def test_skips_unknown_layout(self):
        module = types.ModuleType("palladium_ytdlp.shared")
        module.TRACKED_PACKAGES = ["yt-dlp"]

        self.assertFalse(self_update.apply_shared(module))


class ApplyPackagesTests(unittest.TestCase):
    def test_own_package_is_not_pinned(self):
        module = make_packages_module()
        self.assertTrue(self_update.apply_packages(module))

        self.assertIsNone(module.bundled_runtime_package_source(OWN))
        self.assertIsNone(module.bundled_runtime_package_source("palladium_appstore"))
        self.assertEqual(module.bundled_runtime_package_source("curl-cffi"), "payload")

    def test_reports_newest_installed_copy(self):
        module = make_packages_module({"payload": "0.1.0", "python-packages": "0.10.0"})
        self_update.apply_packages(module)

        self.assertEqual(module.installed_version(OWN, "python-packages"), "0.10.0")
        self.assertEqual(module.installed_version("yt-dlp", "python-packages"), "original")

    def test_reports_payload_copy_when_only_copy(self):
        module = make_packages_module({"payload": "0.1.0"})
        self_update.apply_packages(module)

        self.assertEqual(module.installed_version(OWN, "python-packages"), "0.1.0")

    def test_reports_missing_when_not_installed(self):
        module = make_packages_module()
        self_update.apply_packages(module)

        self.assertIsNone(module.installed_version(OWN, "python-packages"))

    def test_cleans_old_copy_before_update(self):
        module = make_packages_module(plan=([f"{OWN}==0.2.0", "yt-dlp==2026.1.2"], ["yt-dlp"]))
        self_update.apply_packages(module)

        self.assertEqual(
            module.build_package_install_plan({}, {}),
            ([f"{OWN}==0.2.0", "yt-dlp==2026.1.2"], ["yt-dlp", OWN]),
        )

    def test_leaves_plan_without_own_package(self):
        plan = (["yt-dlp==2026.1.2"], ["yt-dlp"])
        module = make_packages_module(plan=plan)
        self_update.apply_packages(module)

        self.assertEqual(module.build_package_install_plan({}, {}), plan)

    def test_update_lines_never_offer_older_own_version(self):
        module = make_packages_module(update_lines=[
            f"{OWN}: 0.3.1 -> 0.3.0",
            "yt-dlp: 2026.1.2 -> 2026.1.1",
        ])
        self_update.apply_packages(module)
        self.assertEqual(module.build_package_update_lines({}, {}), ["yt-dlp: 2026.1.2 -> 2026.1.1"])

        module = make_packages_module(update_lines=[f"{OWN}: 0.3.1 -> 0.10.0"])
        self_update.apply_packages(module)
        self.assertEqual(module.build_package_update_lines({}, {}), [f"{OWN}: 0.3.1 -> 0.10.0"])

    def test_plan_never_installs_older_own_version(self):
        module = make_packages_module(plan=([f"{OWN}==0.3.0", "yt-dlp==2026.1.2"], ["yt-dlp"]))
        self_update.apply_packages(module)

        self.assertEqual(
            module.build_package_install_plan({OWN: "0.3.1"}, {}),
            (["yt-dlp==2026.1.2"], ["yt-dlp"]),
        )
        self.assertEqual(
            module.build_package_install_plan({OWN: "0.2.0"}, {}),
            ([f"{OWN}==0.3.0", "yt-dlp==2026.1.2"], ["yt-dlp", OWN]),
        )

    def test_plan_keeps_requested_older_version(self):
        module = make_packages_module(plan=([f"{OWN}==0.3.0"], []))
        self_update.apply_packages(module)

        self.assertEqual(
            module.build_package_install_plan({OWN: "0.3.1"}, {}, custom_versions={OWN: "0.3.0"}),
            ([f"{OWN}==0.3.0"], [OWN]),
        )

    def test_skips_unknown_layout(self):
        module = make_packages_module()
        del module.version_from_install_target

        self.assertFalse(self_update.apply_packages(module))


class NewestVersionTests(unittest.TestCase):
    def test_compares_by_pep440(self):
        self.assertEqual(self_update.newest_version(["0.9.0", "0.10.0", None]), "0.10.0")

    def test_returns_none_without_versions(self):
        self.assertIsNone(self_update.newest_version([None, ""]))


if __name__ == "__main__":
    unittest.main()
