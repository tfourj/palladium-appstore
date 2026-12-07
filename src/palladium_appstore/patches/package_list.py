"""Show palladium-appstore in Package Manager.

v1.3.0 builds the package list in Swift from a fixed set of names, so a new
row can't be added from Python. Swift joins each version as "name: version"
lines and only trims the ends of each value, so appending a second line to the
last listed version adds a "palladium-appstore: <version>" row.

Only the JSON returned to Swift is changed. Python's own update logic keeps
the real versions.
"""

import functools
import json

NAME = "package-list"
MODULE = "palladium_ytdlp.maintenance"
PACKAGE_NAME = "palladium-appstore"

# Rows v1.3.0 shows, in order. pip is hidden when it isn't installed.
SWIFT_LISTED_PACKAGES = ("yt-dlp", "yt-dlp-apple-webkit-jsi", "curl-cffi", "gallery-dl", "pip")

MISSING_VERSIONS = ("", "not installed", "unknown")


def is_installed_version(value):
    return str(value or "").strip().lower() not in MISSING_VERSIONS


def inject_package_row(versions, fallback_version):
    """Append a palladium-appstore row after the last listed installed package."""
    if not isinstance(versions, dict):
        return False

    target_name = None
    for name in SWIFT_LISTED_PACKAGES:
        if is_installed_version(versions.get(name)):
            target_name = name
    if target_name is None:
        return False

    own_version = versions.get(PACKAGE_NAME)
    row_version = str(own_version).strip() if is_installed_version(own_version) else fallback_version

    current_value = str(versions[target_name]).strip()
    versions[target_name] = f"{current_value}\n{PACKAGE_NAME}: {row_version}"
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
            if inject_package_row(result.get("versions"), __version__):
                return json.dumps(result)
        except Exception:
            pass
        return payload

    module.run_package_maintenance = run_package_maintenance
    return True
