import os
import plistlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from palladium_appstore import app  # noqa: E402


class AppVersionTests(unittest.TestCase):
    def make_app(self, version, fmt=plistlib.FMT_BINARY):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        with open(os.path.join(temp_dir.name, "Info.plist"), "wb") as plist_file:
            plistlib.dump({"CFBundleShortVersionString": version}, plist_file, fmt=fmt)
        return temp_dir.name

    def read_version(self, **env):
        with mock.patch.dict(os.environ, env, clear=True):
            return app.read_app_version()

    def test_reads_version_next_to_executable(self):
        app_dir = self.make_app("1.3.0")
        executable = os.path.join(app_dir, "Palladium")

        self.assertEqual(self.read_version(PALLADIUM_EXECUTABLE_PATH=executable), "1.3.0")

    def test_reads_xml_plist(self):
        app_dir = self.make_app("1.3.0", fmt=plistlib.FMT_XML)
        executable = os.path.join(app_dir, "Palladium")

        self.assertEqual(self.read_version(PALLADIUM_EXECUTABLE_PATH=executable), "1.3.0")

    def test_falls_back_to_python_home(self):
        app_dir = self.make_app("1.3.0")

        self.assertEqual(self.read_version(PYTHONHOME=os.path.join(app_dir, "python") + "/"), "1.3.0")

    def test_returns_none_without_plist(self):
        self.assertIsNone(self.read_version(PALLADIUM_EXECUTABLE_PATH="/nonexistent/Palladium"))
        self.assertIsNone(self.read_version())

    def test_supports_only_app_store_release(self):
        self.assertEqual(app.SUPPORTED_APP_VERSIONS, ("1.3.0",))


if __name__ == "__main__":
    unittest.main()
