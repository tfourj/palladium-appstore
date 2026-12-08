"""Minimal stand-ins for the yt-dlp modules Palladium's ffmpeg bridge patches."""

import sys
import types


class PostProcessingError(Exception):
    pass


def install():
    """Register stub yt-dlp modules and return the stub FFmpegPostProcessor."""

    class YoutubeDL:
        def to_screen(self, message, *args, **kwargs):
            return None

    class FileDownloader:
        def report_progress(self, status):
            return None

    class FFmpegPostProcessor:
        probe_executable = "ffprobe"

        def __init__(self):
            self.debug_messages = []

        def write_debug(self, message):
            self.debug_messages.append(message)

        def get_audio_codec(self, path):
            return "yt-dlp"

        def get_metadata_object(self, path, opts=None):
            return {}

        def _get_ffmpeg_version(self, prog):
            return None, {}

    def popen(*args, **kwargs):
        raise RuntimeError("stub Popen")

    modules = {
        "yt_dlp": {"YoutubeDL": YoutubeDL},
        "yt_dlp.downloader": {},
        "yt_dlp.downloader.common": {"FileDownloader": FileDownloader},
        "yt_dlp.downloader.external": {"Popen": popen},
        "yt_dlp.postprocessor": {},
        "yt_dlp.postprocessor.ffmpeg": {"FFmpegPostProcessor": FFmpegPostProcessor, "Popen": popen},
        "yt_dlp.utils": {"Popen": popen},
        "yt_dlp.utils._utils": {"Popen": popen, "PostProcessingError": PostProcessingError},
    }
    for name, attributes in modules.items():
        module = types.ModuleType(name)
        module.__path__ = []
        module.__dict__.update(attributes)
        sys.modules[name] = module

    for name in modules:
        parent, _, child = name.rpartition(".")
        if parent:
            setattr(sys.modules[parent], child, sys.modules[name])
    return FFmpegPostProcessor


def uninstall():
    for name in list(sys.modules):
        if name == "yt_dlp" or name.startswith("yt_dlp."):
            del sys.modules[name]
