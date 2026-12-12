"""Log palladium-appstore messages.

Palladium's console only shows output printed while one of its flows runs,
when stdout is redirected to the console. Messages printed outside a flow,
such as at startup, are also kept so the console-log patch can replay them.

Outside a flow, stdout is whatever it was at startup. On iOS that is CPython's
system log stream, not sys.__stdout__, so compare against the startup value.

Applied patches are collected and reported in one line when the startup
messages are replayed. Patches applied after that are logged one by one.
"""

import sys

PREFIX = "[palladium-appstore]"
MAX_PENDING = 50

_pending = []
_applied = []
_applied_reported = False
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


def log_applied(name):
    """Record an applied patch for the one-line summary."""
    if _applied_reported:
        log(f"applied {name}")
    elif name not in _applied:
        _applied.append(name)


def applied_summary():
    noun = "patch" if len(_applied) == 1 else "patches"
    return f"applied {len(_applied)} {noun}: {', '.join(_applied)}"


def take_pending():
    """Return and clear the messages logged outside a flow.

    The first call that has applied patches adds their summary line and also
    prints it to the startup stdout.
    """
    global _applied_reported
    lines = list(_pending)
    del _pending[:]

    if _applied and not _applied_reported:
        _applied_reported = True
        line = format_line(applied_summary())
        lines.append(line)
        try:
            print(line, file=_startup_stdout)
        except Exception:
            pass
    return lines
