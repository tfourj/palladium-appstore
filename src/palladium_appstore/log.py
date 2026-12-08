"""Log palladium-appstore messages.

Palladium's console only shows output printed while one of its flows runs,
when stdout is redirected to the console. Messages printed outside a flow,
such as at startup, are also kept so the console-log patch can replay them.

Outside a flow, stdout is whatever it was at startup. On iOS that is CPython's
system log stream, not sys.__stdout__, so compare against the startup value.
"""

import sys

PREFIX = "[palladium-appstore]"
MAX_PENDING = 50

_pending = []
_startup_stdout = sys.stdout


def format_line(message):
    return f"{PREFIX} {message}"


def log(message):
    line = format_line(message)
    try:
        print(line)
    except Exception:
        pass

    if sys.stdout is _startup_stdout and len(_pending) < MAX_PENDING:
        _pending.append(line)


def take_pending():
    """Return and clear the messages logged outside a flow."""
    lines = list(_pending)
    del _pending[:]
    return lines
