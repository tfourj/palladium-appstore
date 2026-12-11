"""Limit the title in default download filenames to 200 bytes.

v1.3.0 names downloads "%(title)s.%(ext)s", or with the playlist number in
front. A long title then makes a filename longer than iOS allows (255 bytes)
and the download fails. Fixed upstream in v1.4.4 by limiting the title to 200
bytes.

Palladium builds these arguments inline before running yt-dlp with runpy, so
this patch gives its ytdlp module a runpy wrapper that rewrites the default
template in sys.argv just before yt-dlp starts. Custom templates are left alone.
"""

import sys

from ..log import log

NAME = "title-length"
MODULE = "palladium_ytdlp.ytdlp"

DEFAULT_TEMPLATES = {
    "%(title)s.%(ext)s": "%(title).200B.%(ext)s",
    "%(playlist_index)03d - %(title)s.%(ext)s": "%(playlist_index)03d - %(title).200B.%(ext)s",
}


def limit_default_template(argv):
    """Return argv with Palladium's default output template limited.

    Palladium puts its own "-o" template right after "-P <folder>". Templates
    from presets or extra args come later and are kept as they are.
    """
    args = list(argv)
    try:
        index = args.index("-P")
    except ValueError:
        return args

    template_index = index + 3
    if template_index < len(args) and args[index + 2] == "-o":
        args[template_index] = DEFAULT_TEMPLATES.get(args[template_index], args[template_index])
    return args


class RunpyWrapper:
    def __init__(self, runpy_module):
        self._runpy = runpy_module

    def __getattr__(self, name):
        return getattr(self._runpy, name)

    def run_module(self, mod_name, *args, **kwargs):
        if mod_name == "yt_dlp":
            limited = limit_default_template(sys.argv)
            if limited != sys.argv:
                log("limited filename title to 200 bytes")
                sys.argv = limited
        return self._runpy.run_module(mod_name, *args, **kwargs)


def apply(module):
    runpy_module = getattr(module, "runpy", None)
    if not callable(getattr(runpy_module, "run_module", None)):
        return False
    if not callable(getattr(module, "run_yt_dlp_flow", None)):
        return False

    module.runpy = RunpyWrapper(runpy_module)
    return True
