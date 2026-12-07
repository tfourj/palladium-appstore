"""Start palladium-appstore at Python startup.

Copies can exist in both Palladium's payload folder and its pip folder, for
example after a self-update. Python runs the first sitecustomize it finds, so
this file loads whichever installed copy of palladium_appstore is newest.
Keep it small and stable: older copies of it decide which copy runs.
"""

import importlib.util
import os
import re
import sys

PACKAGE = "palladium_appstore"
DIST_INFO_PREFIX = f"{PACKAGE}-"
DIST_INFO_SUFFIX = ".dist-info"


def _version_key(version):
    key = []
    for part in str(version or "").split("."):
        match = re.match(r"\d+", part)
        if not match:
            break
        key.append(int(match.group()))
    return tuple(key)


def _installed_copies():
    for index, entry in enumerate(sys.path):
        if not entry or not os.path.isfile(os.path.join(entry, PACKAGE, "__init__.py")):
            continue
        try:
            names = os.listdir(entry)
        except OSError:
            continue
        versions = [
            name[len(DIST_INFO_PREFIX):-len(DIST_INFO_SUFFIX)]
            for name in names
            if name.startswith(DIST_INFO_PREFIX) and name.endswith(DIST_INFO_SUFFIX)
        ]
        best = max((_version_key(version) for version in versions), default=())
        yield best, -index, entry


def _load_newest_copy():
    copies = sorted(_installed_copies(), reverse=True)
    if not copies:
        return None

    package_dir = os.path.join(copies[0][2], PACKAGE)
    spec = importlib.util.spec_from_file_location(
        PACKAGE,
        os.path.join(package_dir, "__init__.py"),
        submodule_search_locations=[package_dir],
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[PACKAGE] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(PACKAGE, None)
        raise
    return module


try:
    try:
        palladium_appstore = _load_newest_copy()
    except Exception:
        palladium_appstore = None
    if palladium_appstore is None:
        import palladium_appstore

    palladium_appstore.install()
except Exception as error:
    try:
        print(f"[palladium-appstore] failed to start: {error!r}")
    except Exception:
        pass
