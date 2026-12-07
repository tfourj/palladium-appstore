"""Detect which Palladium app version is running.

Patches only target the App Store release. The version comes from the app's
Info.plist, found next to the executable Palladium reports in
PALLADIUM_EXECUTABLE_PATH, or next to PYTHONHOME as a fallback.
"""

import os
import plistlib

SUPPORTED_APP_VERSIONS = ("1.3.0",)

_cached_version = None
_version_loaded = False


def info_plist_candidates():
    executable_path = os.environ.get("PALLADIUM_EXECUTABLE_PATH", "").strip()
    if executable_path:
        yield os.path.join(os.path.dirname(executable_path), "Info.plist")

    python_home = os.environ.get("PYTHONHOME", "").strip().rstrip("/")
    if python_home:
        yield os.path.join(os.path.dirname(python_home), "Info.plist")


def read_app_version():
    for plist_path in info_plist_candidates():
        try:
            with open(plist_path, "rb") as plist_file:
                info = plistlib.load(plist_file)
        except Exception:
            continue
        version = str(info.get("CFBundleShortVersionString", "")).strip()
        if version:
            return version
    return None


def app_version():
    global _cached_version, _version_loaded
    if not _version_loaded:
        _cached_version = read_app_version()
        _version_loaded = True
    return _cached_version


def is_supported_app():
    return app_version() in SUPPORTED_APP_VERSIONS
