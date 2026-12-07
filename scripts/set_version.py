"""Set __version__ in palladium_appstore/__init__.py from a version or release tag.

Usage: python3 scripts/set_version.py v0.2.0
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INIT_PATH = os.path.join(ROOT, "src", "palladium_appstore", "__init__.py")

VERSION_LINE = re.compile(r'^__version__ = "([^"]*)"$', re.MULTILINE)
VERSION_FORMAT = re.compile(r"[0-9]+(\.[0-9]+)*((a|b|rc)[0-9]+)?(\.post[0-9]+)?(\.dev[0-9]+)?")


def version_from_tag(tag):
    version = str(tag or "").strip()
    if version.startswith("refs/tags/"):
        version = version[len("refs/tags/"):]
    if version[:1] in ("v", "V"):
        version = version[1:]
    if not VERSION_FORMAT.fullmatch(version):
        raise ValueError(f"Tag is not a valid version: {tag!r}")
    return version


def set_version(version, init_path=INIT_PATH):
    with open(init_path, "r", encoding="utf-8") as init_file:
        text = init_file.read()

    match = VERSION_LINE.search(text)
    if not match:
        raise ValueError(f"Missing __version__ in {init_path}")

    current = match.group(1)
    if current == version:
        print(f"__version__ already {version}")
        return False

    updated = VERSION_LINE.sub(f'__version__ = "{version}"', text, count=1)
    with open(init_path, "w", encoding="utf-8") as init_file:
        init_file.write(updated)
    print(f"__version__ updated {current} -> {version}")
    return True


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        set_version(version_from_tag(argv[1]))
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
