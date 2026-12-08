from collections import namedtuple

from . import ffmpeg_bridge, package_list, self_update, version_compare

Patch = namedtuple("Patch", ["name", "apply"])

# Maps a Palladium module name to the patches applied right after it loads.
PATCHES = {
    self_update.SHARED_MODULE: [Patch(self_update.NAME, self_update.apply_shared)],
    version_compare.MODULE: [
        Patch(version_compare.NAME, version_compare.apply),
        Patch(self_update.NAME, self_update.apply_packages),
    ],
    package_list.MODULE: [Patch(package_list.NAME, package_list.apply)],
    ffmpeg_bridge.MODULE: [
        Patch(ffmpeg_bridge.AUDIO_CODEC, ffmpeg_bridge.apply_audio_codec),
        Patch(ffmpeg_bridge.FFMPEG_VERSION, ffmpeg_bridge.apply_ffmpeg_version),
        Patch(ffmpeg_bridge.FFPROBE_OUTPUT, ffmpeg_bridge.apply_ffprobe_output),
    ],
}
