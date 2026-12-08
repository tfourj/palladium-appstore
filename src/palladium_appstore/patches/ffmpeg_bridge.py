"""Backport ffmpeg bridge fixes from later Palladium releases.

Palladium runs ffmpeg and ffprobe in process through a Swift bridge, and
patches yt-dlp to call it. v1.3.0 had these bugs, fixed upstream in v1.3.1:

- audio-codec: yt-dlp's own ffprobe audio codec detection fails through the
  bridge. The patch reads the codec from ffprobe's JSON metadata instead.
- ffmpeg-version: the ffmpeg version and libfdk-aac support were read from
  `ffmpeg -bsfs` output and often came back missing. The patch reads them
  from `ffmpeg -version` and keeps `-bsfs` for the filter checks.
"""

import contextlib
import functools

MODULE = "palladium_ytdlp.ffmpeg_bridge"
AUDIO_CODEC = "audio-codec"
FFMPEG_VERSION = "ffmpeg-version"
LOG_PREFIX = "[palladium][ffmpeg-bridge]"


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


def apply_ffmpeg_version(module):
    bridge_class = getattr(module, "SwiftFFmpegBridge", None)
    parse_version = getattr(module, "parse_bridge_executable_version", None)
    lists_bsf = getattr(module, "bridge_lists_bsf", None)
    if bridge_class is None or not callable(parse_version) or not callable(lists_bsf):
        return False
    if not callable(getattr(bridge_class, "probe_capabilities", None)):
        return False

    @functools.wraps(bridge_class.probe_capabilities)
    def probe_capabilities(self):
        if self._capabilities is not None:
            return self._capabilities

        versions = {"ffmpeg": None, "ffprobe": None}
        ffmpeg_version_text = ""
        ffmpeg_bsfs_text = ""

        try:
            ffmpeg_version_text = self.run_ffmpeg(["-version"]).combined_output
            versions["ffmpeg"] = parse_version(ffmpeg_version_text, "ffmpeg")
        except Exception as error:
            print(f"{LOG_PREFIX} ffmpeg version probe failed: {error}")

        try:
            ffmpeg_bsfs_text = self.run_ffmpeg(["-bsfs"]).combined_output
        except Exception as error:
            print(f"{LOG_PREFIX} ffmpeg capability probe failed: {error}")

        features = {
            "fdk": "--enable-libfdk-aac" in ffmpeg_version_text,
            "setts": lists_bsf(ffmpeg_bsfs_text, "setts"),
            "needs_adtstoasc": lists_bsf(ffmpeg_bsfs_text, "aac_adtstoasc"),
        }

        try:
            ffprobe_result = self.run_ffprobe(["-version"])
            ffprobe_text = ffprobe_result.combined_output or ffprobe_result.stdout
            versions["ffprobe"] = parse_version(ffprobe_text, "ffprobe")
        except Exception as error:
            print(f"{LOG_PREFIX} ffprobe version probe failed: {error}")

        self._capabilities = {"versions": versions, "features": features}
        if versions["ffmpeg"] or versions["ffprobe"]:
            print(
                f"{LOG_PREFIX} probed versions:"
                f" ffmpeg={versions['ffmpeg'] or 'unknown'}"
                f" ffprobe={versions['ffprobe'] or 'unknown'}"
            )
        print(f"{LOG_PREFIX} probed features: {features}")
        return self._capabilities

    bridge_class.probe_capabilities = probe_capabilities
    return True
