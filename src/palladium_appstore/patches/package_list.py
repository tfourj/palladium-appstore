"""Show palladium-appstore in Package Manager.

Palladium builds the package list in Swift from a fixed set of names, so a new
row can't be added from Python. Swift joins each version as "name: version"
lines and only trims the ends of each value, so appending a second line to the
last listed version adds a "palladium-appstore: <version>" row.

Only the JSON returned to Swift is changed. Python's own update logic keeps
the real versions.
"""

import functools
import json
import re

NAME = "package-list"
MODULE = "palladium_ytdlp.maintenance"
PACKAGE_NAME = "palladium-appstore"

MISSING_VERSIONS = ("", "not installed", "unknown")


def canonical_name(name):
    return re.sub(r"[-_.]+", "-", str(name or "").strip().lower())


def inject_package_row(versions, version, hidden_names=()):
    """Append a palladium-appstore row after the last listed installed package."""
    if not isinstance(versions, dict):
        return False
    if any(canonical_name(name) == PACKAGE_NAME for name in versions):
        return False

    hidden = {canonical_name(name) for name in hidden_names}
    target_name = None
    for name, value in versions.items():
        if canonical_name(name) in hidden:
            continue
        if str(value or "").strip().lower() in MISSING_VERSIONS:
            continue
        target_name = name

    if target_name is None:
        return False

    current_value = str(versions[target_name]).strip()
    versions[target_name] = f"{current_value}\n{PACKAGE_NAME}: {version}"
    return True


def apply(module):
    original = getattr(module, "run_package_maintenance", None)
    if not callable(original):
        return False

    from .. import __version__

    @functools.wraps(original)
    def run_package_maintenance(*args, **kwargs):
        payload = original(*args, **kwargs)
        try:
            result = json.loads(payload)
            hidden_names = result.get("removed_additional_packages") or ()
            if inject_package_row(result.get("versions"), __version__, hidden_names):
                return json.dumps(result)
        except Exception:
            pass
        return payload

    module.run_package_maintenance = run_package_maintenance
    return True
