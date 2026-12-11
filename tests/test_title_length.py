import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from palladium_appstore.patches import title_length  # noqa: E402

SINGLE = "%(title)s.%(ext)s"
PLAYLIST = "%(playlist_index)03d - %(title)s.%(ext)s"


def palladium_argv(output_args, extra_args=()):
    return ["yt-dlp", "-v", "-P", "/out", *output_args, "--no-playlist", *extra_args, "https://example.com"]


class LimitDefaultTemplateTests(unittest.TestCase):
    def test_limits_default_templates(self):
        self.assertEqual(
            title_length.limit_default_template(palladium_argv(["-o", SINGLE])),
            palladium_argv(["-o", "%(title).200B.%(ext)s"]),
        )
        self.assertEqual(
            title_length.limit_default_template(palladium_argv(["-o", PLAYLIST])),
            palladium_argv(["-o", "%(playlist_index)03d - %(title).200B.%(ext)s"]),
        )

    def test_keeps_custom_templates(self):
        for argv in (
            palladium_argv([], ["-o", SINGLE]),
            palladium_argv(["-o", "%(id)s.%(ext)s"]),
            ["yt-dlp", "-o", SINGLE, "https://example.com"],
            ["yt-dlp", "-P"],
        ):
            with self.subTest(argv=argv):
                self.assertEqual(title_length.limit_default_template(argv), argv)


class RunpyWrapperTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        runpy_module = types.SimpleNamespace(
            run_module=lambda name, *args, **kwargs: self.calls.append((name, list(sys.argv), kwargs)),
            run_path="run_path",
        )
        self.module = types.ModuleType(title_length.MODULE)
        self.module.runpy = runpy_module
        self.module.run_yt_dlp_flow = lambda: None
        self.module.has_custom_output_template = lambda args: "-o" in args
        self.assertTrue(title_length.apply(self.module))

    def run_module(self, name, argv):
        with mock.patch.object(sys, "argv", list(argv)):
            self.module.runpy.run_module(name, run_name="__main__")

    def test_limits_before_yt_dlp_runs(self):
        self.run_module("yt_dlp", palladium_argv(["-o", SINGLE]))
        self.assertEqual(self.calls, [
            ("yt_dlp", palladium_argv(["-o", "%(title).200B.%(ext)s"]), {"run_name": "__main__"}),
        ])

    def test_keeps_template_when_download_has_custom_one(self):
        self.module.run_yt_dlp_flow()
        self.assertFalse(self.module.has_custom_output_template([]))
        self.assertTrue(self.module.has_custom_output_template(["-o", SINGLE]))
        self.run_module("yt_dlp", palladium_argv([], ["-o", SINGLE]))
        self.assertEqual(self.calls[0][1], palladium_argv([], ["-o", SINGLE]))

        self.module.run_yt_dlp_flow()
        self.assertFalse(self.module.has_custom_output_template([]))
        self.run_module("yt_dlp", palladium_argv(["-o", SINGLE]))
        self.assertEqual(self.calls[1][1], palladium_argv(["-o", "%(title).200B.%(ext)s"]))

    def test_leaves_other_modules_alone(self):
        self.run_module("gallery_dl", palladium_argv(["-o", SINGLE]))
        self.assertEqual(self.calls[0][1], palladium_argv(["-o", SINGLE]))
        self.assertEqual(self.module.runpy.run_path, "run_path")

    def test_skips_unknown_layout(self):
        self.assertFalse(title_length.apply(types.ModuleType(title_length.MODULE)))


if __name__ == "__main__":
    unittest.main()
