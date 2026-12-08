"""Build the palladium-appstore wheel and payload bundle into dist/.

The payload bundle is a .zip with the wheel inside. iOS often saves a
downloaded .whl as .zip or .whl.zip, and Palladium only installs a file as a
wheel when its name ends in .whl. A .zip bundle installs through Palladium's
zip path, which finds the wheel inside whatever the file is named.

The uninstaller bundle holds a separate wheel that removes palladium-appstore.
Its wheel is only written inside the bundle, so it never goes to PyPI.
"""

import base64
import hashlib
import os
import re
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DIR = os.path.join(ROOT, "src")
UNINSTALLER_SOURCE = os.path.join(ROOT, "uninstaller", "sitecustomize.py")
DIST_DIR = os.path.join(ROOT, "dist")

NAME = "palladium-appstore"
SUMMARY = "Patches for older Palladium App Store versions, installed as a payload wheel"
UNINSTALLER_NAME = "palladium-appstore-uninstaller"
UNINSTALLER_SUMMARY = "Removes palladium-appstore from Palladium, installed as a payload bundle"
FIXED_TIMESTAMP = (2026, 1, 1, 0, 0, 0)


def read_version():
    init_path = os.path.join(SOURCE_DIR, "palladium_appstore", "__init__.py")
    with open(init_path, "r", encoding="utf-8") as init_file:
        match = re.search(r'^__version__ = "([^"]+)"', init_file.read(), re.MULTILINE)
    if not match:
        raise SystemExit("Missing __version__ in palladium_appstore/__init__.py")
    return match.group(1)


def source_files():
    for directory, dir_names, file_names in os.walk(SOURCE_DIR):
        dir_names[:] = sorted(name for name in dir_names if name != "__pycache__")
        for file_name in sorted(file_names):
            if file_name.endswith(".py"):
                full_path = os.path.join(directory, file_name)
                yield os.path.relpath(full_path, SOURCE_DIR).replace(os.sep, "/"), full_path


def record_hash(data):
    digest = hashlib.sha256(data).digest()
    return "sha256=" + base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def write_entry(archive, records, archive_path, data):
    info = zipfile.ZipInfo(archive_path, date_time=FIXED_TIMESTAMP)
    info.external_attr = 0o644 << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    archive.writestr(info, data)
    records.append(f"{archive_path},{record_hash(data)},{len(data)}")


def write_wheel(wheel_path, name, version, summary, files):
    """Write a pure Python wheel holding files, a list of (archive path, data)."""
    dist_info = f"{name.replace('-', '_')}-{version}.dist-info"
    metadata = (
        "Metadata-Version: 2.1\n"
        f"Name: {name}\n"
        f"Version: {version}\n"
        f"Summary: {summary}\n"
        "Requires-Python: >=3.10\n"
    ).encode("utf-8")
    wheel = (
        "Wheel-Version: 1.0\n"
        "Generator: palladium-appstore build.py\n"
        "Root-Is-Purelib: true\n"
        "Tag: py3-none-any\n"
    ).encode("utf-8")

    os.makedirs(os.path.dirname(wheel_path), exist_ok=True)
    records = []
    with zipfile.ZipFile(wheel_path, "w") as archive:
        for archive_path, data in files:
            write_entry(archive, records, archive_path, data)
        write_entry(archive, records, f"{dist_info}/METADATA", metadata)
        write_entry(archive, records, f"{dist_info}/WHEEL", wheel)
        records.append(f"{dist_info}/RECORD,,")
        record_info = zipfile.ZipInfo(f"{dist_info}/RECORD", date_time=FIXED_TIMESTAMP)
        record_info.external_attr = 0o644 << 16
        archive.writestr(record_info, "\n".join(records) + "\n")
    return wheel_path


def read_files(files):
    for archive_path, full_path in files:
        with open(full_path, "rb") as source_file:
            yield archive_path, source_file.read()


def build():
    version = read_version()
    dist_name = NAME.replace("-", "_")
    wheel_path = os.path.join(DIST_DIR, f"{dist_name}-{version}-py3-none-any.whl")
    write_wheel(wheel_path, NAME, version, SUMMARY, read_files(source_files()))
    print(wheel_path)
    return wheel_path


def build_bundle(wheel_path, bundle_path=None):
    if bundle_path is None:
        bundle_path = os.path.join(DIST_DIR, f"{NAME}-{read_version()}.zip")
    os.makedirs(os.path.dirname(bundle_path), exist_ok=True)

    with open(wheel_path, "rb") as wheel_file:
        wheel_data = wheel_file.read()

    with zipfile.ZipFile(bundle_path, "w") as archive:
        info = zipfile.ZipInfo(os.path.basename(wheel_path), date_time=FIXED_TIMESTAMP)
        info.external_attr = 0o644 << 16
        archive.writestr(info, wheel_data)

    print(bundle_path)
    return bundle_path


def build_uninstaller():
    version = read_version()
    dist_name = UNINSTALLER_NAME.replace("-", "_")
    bundle_path = os.path.join(DIST_DIR, f"{UNINSTALLER_NAME}-{version}.zip")
    files = read_files([("sitecustomize.py", UNINSTALLER_SOURCE)])

    with tempfile.TemporaryDirectory() as temp_dir:
        wheel_path = os.path.join(temp_dir, f"{dist_name}-{version}-py3-none-any.whl")
        write_wheel(wheel_path, UNINSTALLER_NAME, version, UNINSTALLER_SUMMARY, files)
        return build_bundle(wheel_path, bundle_path)


if __name__ == "__main__":
    build_bundle(build())
    build_uninstaller()
    sys.exit(0)
