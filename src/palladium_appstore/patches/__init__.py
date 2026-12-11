from collections import namedtuple

from . import console_log, ffmpeg_bridge, package_list, self_update, title_length, version_compare

Patch = namedtuple("Patch", ["name", "apply"])

# Maps a Palladium module name to the patches applied right after it loads.
PATCHES = {
    self_update.SHARED_MODULE: [
        Patch(self_update.NAME, self_update.apply_shared),
        Patch(console_log.NAME, console_log.apply),
    ],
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
    title_length.MODULE: [Patch(title_length.NAME, title_length.apply)],
}
