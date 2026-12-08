"""Show palladium-appstore's startup messages in Palladium's console.

Palladium's console only receives output written to a flow's live log stream.
palladium-appstore logs at startup and when Palladium's modules first load,
before any flow runs, so those messages never showed up. This patch writes
them to the next flow's live log stream when it opens.
"""

import functools

from ..log import take_pending

NAME = "console-log"
MODULE = "palladium_ytdlp.shared"


def write_pending(stream):
    lines = take_pending()
    if not lines:
        return
    try:
        stream.write("".join(f"{line}\n" for line in lines))
        stream.flush()
    except Exception:
        pass


def apply(module):
    original_open = getattr(module, "open_live_log_stream", None)
    if not callable(original_open):
        return False

    @functools.wraps(original_open)
    def open_live_log_stream(live_fd_value):
        stream = original_open(live_fd_value)
        if stream is not None:
            write_pending(stream)
        return stream

    module.open_live_log_stream = open_live_log_stream
    return True
