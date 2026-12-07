import json
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from palladium_appstore import __version__  # noqa: E402
from palladium_appstore.patches import package_list  # noqa: E402

ROW = f"palladium-appstore: {__version__}"


class InjectPackageRowTests(unittest.TestCase):
    def test_appends_row_to_last_listed_package(self):
        versions = {"yt-dlp": "2026.1.1", "gallery-dl": "1.32.22", "pip": "26.1"}

        self.assertTrue(package_list.inject_package_row(versions, __version__))
        self.assertEqual(versions["pip"], f"26.1\n{ROW}")
        self.assertEqual(versions["yt-dlp"], "2026.1.1")

    def test_skips_missing_packages_at_the_end(self):
        versions = {"yt-dlp": "2026.1.1", "gallery-dl": "unknown", "pip": "not installed"}

        package_list.inject_package_row(versions, __version__)
        self.assertEqual(versions, {
            "yt-dlp": f"2026.1.1\n{ROW}",
            "gallery-dl": "unknown",
            "pip": "not installed",
        })

    def test_ignores_rows_swift_does_not_show(self):
        versions = {"gallery-dl": "1.32.22", "mutagen": "1.47.0", "palladium-appstore": "0.2.0"}

        package_list.inject_package_row(versions, __version__)
        self.assertEqual(versions, {
            "gallery-dl": "1.32.22\npalladium-appstore: 0.2.0",
            "mutagen": "1.47.0",
            "palladium-appstore": "0.2.0",
        })

    def test_uses_installed_version_over_running_version(self):
        versions = {"pip": "26.1", "palladium-appstore": "0.2.0"}

        package_list.inject_package_row(versions, "0.1.0")
        self.assertEqual(versions["pip"], "26.1\npalladium-appstore: 0.2.0")

    def test_skips_when_nothing_is_installed(self):
        versions = {"yt-dlp": "not installed"}

        self.assertFalse(package_list.inject_package_row(versions, __version__))
        self.assertEqual(versions, {"yt-dlp": "not installed"})


class ApplyTests(unittest.TestCase):
    def make_module(self, payload):
        module = types.ModuleType("palladium_ytdlp.maintenance")
        module.run_package_maintenance = lambda *args, **kwargs: payload
        return module

    def test_wraps_versions_in_returned_json(self):
        module = self.make_module(json.dumps({"versions": {"pip": "26.1"}, "success": True}))

        self.assertTrue(package_list.apply(module))
        result = json.loads(module.run_package_maintenance("versions"))
        self.assertEqual(result["versions"], {"pip": f"26.1\n{ROW}"})
        self.assertTrue(result["success"])

    def test_returns_payload_unchanged_when_not_json(self):
        module = self.make_module("not json")
        package_list.apply(module)

        self.assertEqual(module.run_package_maintenance("versions"), "not json")

    def test_skips_module_without_entrypoint(self):
        self.assertFalse(package_list.apply(types.ModuleType("palladium_ytdlp.maintenance")))


if __name__ == "__main__":
    unittest.main()
