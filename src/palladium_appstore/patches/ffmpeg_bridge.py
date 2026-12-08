"""Backport ffmpeg bridge fixes from later Palladium releases.

Palladium runs ffmpeg and ffprobe in process through a Swift bridge, and
patches yt-dlp to call it. v1.3.0 had these bugs, fixed upstream in v1.3.1:

- audio-codec: yt-dlp's own ffprobe audio codec detection fails through the
  bridge. The patch reads the codec from ffprobe's JSON metadata instead.
"""

import contextlib
import functools

MODULE = "palladium_ytdlp.ffmpeg_bridge"
AUDIO_CODEC = "audio-codec"


def audio_codec_from_metadata(metadata):
    if not isinstance(metadata, dict):
        return None

    for stream in metadata.get("streams") or []:
        if not isinstance(stream, dict) or stream.get("codec_type") != "audio":
            continue
        codec_name = str(stream.get("codec_name") or "").strip()
        if codec_name:
            return codec_name
    return None


@contextlib.contextmanager
def patch_audio_codec(adapter):
    try:
        import yt_dlp.postprocessor.ffmpeg as ydl_ffmpeg_pp
    except Exception:
        yield
        return

    postprocessor = ydl_ffmpeg_pp.FFmpegPostProcessor
    original_get_audio_codec = getattr(postprocessor, "get_audio_codec", None)
    if original_get_audio_codec is None:
        yield
        return

    def get_audio_codec(self, path):
        if getattr(self, "probe_executable", None) != "ffprobe":
            return original_get_audio_codec(self, path)
        try:
            codec_name = audio_codec_from_metadata(adapter.probe_metadata(path))
        except Exception as error:
            self.write_debug(f"SwiftFFmpeg audio codec probe failed for {path}: {error}")
            return None
        if not codec_name:
            self.write_debug(f"SwiftFFmpeg metadata contained no audio stream for {path}")
        return codec_name

    postprocessor.get_audio_codec = get_audio_codec
    try:
        yield
    finally:
        postprocessor.get_audio_codec = original_get_audio_codec


def apply_audio_codec(module):
    original_patch = getattr(module, "patch_ytdlp_for_swiftffmpeg", None)
    if not callable(original_patch):
        return False

    @contextlib.contextmanager
    @functools.wraps(original_patch)
    def patch_ytdlp_for_swiftffmpeg(adapter):
        with original_patch(adapter), patch_audio_codec(adapter):
            yield

    module.patch_ytdlp_for_swiftffmpeg = patch_ytdlp_for_swiftffmpeg
    return True
