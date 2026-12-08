import contextlib
import json
import os
import sys
import types
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(TESTS_DIR), "src"))
sys.path.insert(0, TESTS_DIR)

import ytdlp_stub  # noqa: E402
from palladium_appstore.patches import ffmpeg_bridge  # noqa: E402

AUDIO_METADATA = {
    "streams": [
        {"codec_type": "video", "codec_name": "h264"},
        {"codec_type": "audio", "codec_name": "aac"},
    ],
}


class FakeAdapter:
    def __init__(self, metadata=None, error=None):
        self.metadata = metadata
        self.error = error
        self.paths = []

    def probe_metadata(self, path, opts=None):
        self.paths.append(path)
        if self.error is not None:
            raise self.error
        return self.metadata


class HelperTests(unittest.TestCase):
    def test_audio_codec_uses_audio_stream(self):
        self.assertEqual(ffmpeg_bridge.audio_codec_from_metadata(AUDIO_METADATA), "aac")

    def test_audio_codec_without_audio_stream(self):
        self.assertIsNone(ffmpeg_bridge.audio_codec_from_metadata({"streams": [{"codec_type": "video"}]}))
        self.assertIsNone(ffmpeg_bridge.audio_codec_from_metadata({"streams": [{"codec_type": "audio"}]}))
        self.assertIsNone(ffmpeg_bridge.audio_codec_from_metadata(None))

    def test_json_parser_skips_log_output(self):
        output = "[palladium] prior output {'not': 'json'}\n{\"streams\": [], \"format\": {}}\ntrailing log"
        self.assertEqual(ffmpeg_bridge.parse_bridge_json_object(output), {"streams": [], "format": {}})

    def test_json_parser_raises_without_object(self):
        for output in ("", "no json here", "[1, 2]", "{broken"):
            with self.subTest(output=output):
                with self.assertRaises(json.JSONDecodeError):
                    ffmpeg_bridge.parse_bridge_json_object(output)

    def test_skips_unknown_layout(self):
        module = types.ModuleType(ffmpeg_bridge.MODULE)
        self.assertFalse(ffmpeg_bridge.apply_audio_codec(module))
        self.assertFalse(ffmpeg_bridge.apply_ffmpeg_version(module))
        self.assertFalse(ffmpeg_bridge.apply_ffprobe_output(module))


class AudioCodecTests(unittest.TestCase):
    def setUp(self):
        self.postprocessor_class = ytdlp_stub.install()
        self.addCleanup(ytdlp_stub.uninstall)
        self.original = self.postprocessor_class.get_audio_codec

    def test_reads_codec_from_metadata(self):
        adapter = FakeAdapter(AUDIO_METADATA)
        with ffmpeg_bridge.patch_audio_codec(adapter):
            self.assertEqual(self.postprocessor_class().get_audio_codec("/tmp/a.m4a"), "aac")
        self.assertEqual(adapter.paths, ["/tmp/a.m4a"])
        self.assertIs(self.postprocessor_class.get_audio_codec, self.original)

    def test_returns_none_when_probe_fails(self):
        postprocessor = self.postprocessor_class()
        with ffmpeg_bridge.patch_audio_codec(FakeAdapter(error=RuntimeError("boom"))):
            self.assertIsNone(postprocessor.get_audio_codec("/tmp/a.m4a"))
        with ffmpeg_bridge.patch_audio_codec(FakeAdapter({"streams": []})):
            self.assertIsNone(postprocessor.get_audio_codec("/tmp/b.m4a"))
        self.assertIn("boom", postprocessor.debug_messages[0])
        self.assertIn("no audio stream", postprocessor.debug_messages[1])

    def test_uses_yt_dlp_without_ffprobe(self):
        postprocessor = self.postprocessor_class()
        postprocessor.probe_executable = "avprobe"
        with ffmpeg_bridge.patch_audio_codec(FakeAdapter(AUDIO_METADATA)):
            self.assertEqual(postprocessor.get_audio_codec("/tmp/a.m4a"), "yt-dlp")

    def test_restores_after_error(self):
        with self.assertRaises(KeyboardInterrupt):
            with ffmpeg_bridge.patch_audio_codec(FakeAdapter(AUDIO_METADATA)):
                raise KeyboardInterrupt
        self.assertIs(self.postprocessor_class.get_audio_codec, self.original)

    def test_wraps_bridge_context_manager(self):
        events = []

        @contextlib.contextmanager
        def patch_ytdlp_for_swiftffmpeg(adapter):
            events.append("enter")
            yield
            events.append("exit")

        module = types.ModuleType(ffmpeg_bridge.MODULE)
        module.patch_ytdlp_for_swiftffmpeg = patch_ytdlp_for_swiftffmpeg
        self.assertTrue(ffmpeg_bridge.apply_audio_codec(module))

        with module.patch_ytdlp_for_swiftffmpeg(FakeAdapter(AUDIO_METADATA)):
            events.append(self.postprocessor_class().get_audio_codec("/tmp/a.m4a"))
        self.assertEqual(events, ["enter", "aac", "exit"])
        self.assertIs(self.postprocessor_class.get_audio_codec, self.original)


if __name__ == "__main__":
    unittest.main()
