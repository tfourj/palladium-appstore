"""Limit the title in default download filenames to 200 bytes.

v1.3.0 names downloads "%(title)s.%(ext)s", or with the playlist number in
front. A long title then makes a filename longer than iOS allows (255 bytes)
and the download fails. Fixed upstream in v1.4.4 by limiting the title to 200
bytes.

Palladium builds these arguments inline before running yt-dlp with runpy, so
this patch gives its ytdlp module a runpy wrapper that rewrites the default
template in sys.argv just before yt-dlp starts. Palladium only adds its default
when has_custom_output_template() finds no custom template, so the patch
records that answer for each download and leaves custom templates alone.
"""

import functools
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
        self.custom_template = False

    def __getattr__(self, name):
        return getattr(self._runpy, name)

    def run_module(self, mod_name, *args, **kwargs):
        if mod_name == "yt_dlp" and not self.custom_template:
            limited = limit_default_template(sys.argv)
            if limited != sys.argv:
                log("limited filename title to 200 bytes")
                sys.argv = limited
        return self._runpy.run_module(mod_name, *args, **kwargs)


def apply(module):
    runpy_module = getattr(module, "runpy", None)
    if not callable(getattr(runpy_module, "run_module", None)):
        return False
    for function_name in ("run_yt_dlp_flow", "has_custom_output_template"):
        if not callable(getattr(module, function_name, None)):
            return False

    wrapper = RunpyWrapper(runpy_module)
    original_flow = module.run_yt_dlp_flow
    original_has_custom = module.has_custom_output_template

    @functools.wraps(original_flow)
    def run_yt_dlp_flow(*args, **kwargs):
        wrapper.custom_template = False
        return original_flow(*args, **kwargs)

    @functools.wraps(original_has_custom)
    def has_custom_output_template(args):
        found = original_has_custom(args)
        if found:
            wrapper.custom_template = True
        return found

    module.runpy = wrapper
    module.run_yt_dlp_flow = run_yt_dlp_flow
    module.has_custom_output_template = has_custom_output_template
    return True
