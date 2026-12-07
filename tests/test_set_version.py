import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import set_version  # noqa: E402


class VersionFromTagTests(unittest.TestCase):
    def test_strips_tag_prefixes(self):
        self.assertEqual(set_version.version_from_tag("v0.2.0"), "0.2.0")
        self.assertEqual(set_version.version_from_tag("0.2.0"), "0.2.0")
        self.assertEqual(set_version.version_from_tag("refs/tags/v1.0.0rc1"), "1.0.0rc1")

    def test_rejects_invalid_tags(self):
        for tag in ("", "v", "latest", "v1.0-beta", "1.0.x"):
            with self.subTest(tag=tag):
                with self.assertRaises(ValueError):
                    set_version.version_from_tag(tag)


class SetVersionTests(unittest.TestCase):
    def write_init(self, text):
        handle = tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8")
        with handle:
            handle.write(text)
        self.addCleanup(os.remove, handle.name)
        return handle.name

    def read(self, path):
        with open(path, "r", encoding="utf-8") as init_file:
            return init_file.read()

    def test_updates_mismatched_version(self):
        path = self.write_init('"""Doc."""\n\n__version__ = "0.1.0"\n\n_installed = False\n')

        self.assertTrue(set_version.set_version("0.2.0", path))
        self.assertEqual(self.read(path), '"""Doc."""\n\n__version__ = "0.2.0"\n\n_installed = False\n')

    def test_leaves_matching_version(self):
        text = '__version__ = "0.2.0"\n'
        path = self.write_init(text)

        self.assertFalse(set_version.set_version("0.2.0", path))
        self.assertEqual(self.read(path), text)

    def test_fails_without_version_line(self):
        path = self.write_init("VERSION = '0.1.0'\n")

        with self.assertRaises(ValueError):
            set_version.set_version("0.2.0", path)


if __name__ == "__main__":
    unittest.main()
