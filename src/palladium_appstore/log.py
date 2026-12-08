"""Log palladium-appstore messages.

Palladium's console only shows output printed while one of its flows runs,
when stdout is redirected to the console. Messages printed outside a flow,
such as at startup, are also kept so the console-log patch can replay them.
"""

import sys

PREFIX = "[palladium-appstore]"
MAX_PENDING = 50

_pending = []


def format_line(message):
    return f"{PREFIX} {message}"


def log(message):
    line = format_line(message)
    try:
        print(line)
    except Exception:
        pass

    if sys.stdout is sys.__stdout__ and len(_pending) < MAX_PENDING:
        _pending.append(line)


def take_pending():
    """Return and clear the messages logged outside a flow."""
    lines = list(_pending)
    del _pending[:]
    return lines
