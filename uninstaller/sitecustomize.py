"""Uninstall palladium-appstore at Python startup.

Ships in the uninstaller payload bundle. Installing it replaces
palladium-appstore's sitecustomize in Palladium's payload folder, which comes
first on PYTHONPATH, so this file runs on the next launch instead. It removes
every installed copy of palladium-appstore, from both the payload and pip
folders, then removes itself.
"""

import os
import shutil
import sys

PACKAGE = "palladium_appstore"
DIST_INFO_PREFIXES = ("palladium_appstore-", "palladium_appstore_uninstaller-")
DIST_INFO_SUFFIX = ".dist-info"
SITECUSTOMIZE = "sitecustomize.py"
ENV_FOLDERS = ("PALLADIUM_MANUAL_PAYLOAD_PACKAGES", "PALLADIUM_PYTHON_PACKAGES")


def _log(message):
    try:
        print(f"[palladium-appstore-uninstaller] {message}")
    except Exception:
        pass


def _folders():
    folders = [os.environ.get(name, "").strip() for name in ENV_FOLDERS] + list(sys.path)
    seen = set()
    for folder in folders:
        if not folder or not os.path.isdir(folder):
            continue
        real_path = os.path.realpath(folder)
        if real_path not in seen:
            seen.add(real_path)
            yield folder


def _is_own_sitecustomize(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as source_file:
            return PACKAGE in source_file.read()
    except OSError:
        return False


def _own_entries(folder):
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []

    entries = []
    for name in names:
        path = os.path.join(folder, name)
        if name == PACKAGE and os.path.isdir(path):
            entries.append(path)
        elif name.startswith(DIST_INFO_PREFIXES) and name.endswith(DIST_INFO_SUFFIX):
            entries.append(path)
        elif name == SITECUSTOMIZE and _is_own_sitecustomize(path):
            entries.append(path)
            entries.extend(_sitecustomize_bytecode(folder))
    return entries


def _sitecustomize_bytecode(folder):
    cache_dir = os.path.join(folder, "__pycache__")
    try:
        names = sorted(os.listdir(cache_dir))
    except OSError:
        return []
    return [os.path.join(cache_dir, name) for name in names if name.startswith("sitecustomize.")]


def _remove(path):
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path)
    else:
        os.remove(path)


def _remove_empty_cache(folder):
    try:
        os.rmdir(os.path.join(folder, "__pycache__"))
    except OSError:
        pass


def uninstall():
    removed = 0
    failed = 0
    for folder in _folders():
        entries = _own_entries(folder)
        for path in entries:
            try:
                _remove(path)
                removed += 1
            except OSError as error:
                failed += 1
                _log(f"failed to remove {path}: {error}")
        if entries:
            _remove_empty_cache(folder)

    _log(f"removed {removed} entries" + (f", {failed} failed" if failed else ""))
    return removed, failed


try:
    uninstall()
except Exception as error:
    _log(f"failed: {error!r}")
