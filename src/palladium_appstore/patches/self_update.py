"""Let Palladium check and update palladium-appstore like its other packages.

v1.3.0 only checks a fixed package list, and treats any tracked package found
in the payload folder as pinned. This patch:

- adds palladium-appstore to the tracked list, so update checks fetch it
  from PyPI and Update installs it into Palladium's pip folder
- stops treating the payload copy as pinned
- reports the newest installed copy's version, so a finished update isn't
  offered again
- cleans up the old pip copy before installing a new one
- never offers an older version, which v1.3.0 does when the index it reads
  is out of date, since it treats any version difference as an update

The payload copy stays in place. sitecustomize loads whichever copy is newest.
"""

import functools
import re

from .version_compare import parse_version

NAME = "self-update"
SHARED_MODULE = "palladium_ytdlp.shared"
PACKAGES_MODULE = "palladium_ytdlp.packages"
PACKAGE_NAME = "palladium-appstore"

OWN_UPDATE_LINE = re.compile(rf"^{re.escape(PACKAGE_NAME)}: (?P<old>\S+) -> (?P<new>\S+)$")

PACKAGES_FUNCTIONS = (
    "bundled_runtime_package_source",
    "installed_version",
    "build_package_update_lines",
    "build_package_install_plan",
    "canonical_package_name",
    "version_from_install_target",
    "manual_payload_packages_path",
)


def is_own_package(name, canonical_package_name):
    return canonical_package_name(name) == PACKAGE_NAME


def newest_version(versions):
    versions = [str(version).strip() for version in versions if str(version or "").strip()]
    if not versions:
        return None

    def sort_key(version):
        parsed = parse_version(version)
        return (parsed is not None, parsed if parsed is not None else version)

    try:
        return max(versions, key=sort_key)
    except TypeError:
        return versions[-1]


def is_newer(candidate, current):
    """True unless both versions parse and candidate isn't newer than current."""
    candidate_version = parse_version(candidate)
    current_version = parse_version(current)
    if candidate_version is None or current_version is None:
        return True
    return candidate_version > current_version


def is_own_downgrade_line(line):
    match = OWN_UPDATE_LINE.match(str(line).strip())
    return bool(match) and not is_newer(match.group("new"), match.group("old"))


def plan_argument(args, kwargs, index, name):
    if len(args) > index:
        return args[index]
    return kwargs.get(name)


def apply_shared(module):
    tracked = getattr(module, "TRACKED_PACKAGES", None)
    display = getattr(module, "DISPLAY_PACKAGES", None)
    if not isinstance(tracked, tuple) or not isinstance(display, tuple):
        return False

    if PACKAGE_NAME not in tracked:
        module.TRACKED_PACKAGES = tracked + (PACKAGE_NAME,)
    if PACKAGE_NAME not in display:
        module.DISPLAY_PACKAGES = display + (PACKAGE_NAME,)
    return True


def apply_packages(module):
    for function_name in PACKAGES_FUNCTIONS:
        if not callable(getattr(module, function_name, None)):
            return False

    canonical_package_name = module.canonical_package_name
    version_from_install_target = module.version_from_install_target
    manual_payload_packages_path = module.manual_payload_packages_path
    original_source = module.bundled_runtime_package_source
    original_installed_version = module.installed_version
    original_update_lines = module.build_package_update_lines
    original_install_plan = module.build_package_install_plan

    @functools.wraps(original_source)
    def bundled_runtime_package_source(package_name):
        if is_own_package(package_name, canonical_package_name):
            return None
        return original_source(package_name)

    @functools.wraps(original_installed_version)
    def installed_version(package_name, install_target=None):
        if not is_own_package(package_name, canonical_package_name):
            return original_installed_version(package_name, install_target)
        return newest_version([
            version_from_install_target(package_name, manual_payload_packages_path()),
            version_from_install_target(package_name, install_target),
        ])

    @functools.wraps(original_update_lines)
    def build_package_update_lines(*args, **kwargs):
        return [line for line in original_update_lines(*args, **kwargs) if not is_own_downgrade_line(line)]

    @functools.wraps(original_install_plan)
    def build_package_install_plan(*args, **kwargs):
        packages, cleanup_packages = original_install_plan(*args, **kwargs)
        installed_versions = plan_argument(args, kwargs, 0, "installed_versions") or {}
        custom_versions = plan_argument(args, kwargs, 2, "custom_versions")
        package_source = plan_argument(args, kwargs, 3, "package_source") or {}
        if not custom_versions and package_source.get("mode") != "custom":
            current_version = installed_versions.get(PACKAGE_NAME)
            packages = [
                spec for spec in packages
                if not is_own_package(str(spec).partition("==")[0], canonical_package_name)
                or is_newer(str(spec).partition("==")[2], current_version)
            ]

        updates_self = any(
            is_own_package(str(spec).partition("==")[0], canonical_package_name)
            for spec in packages
        )
        if updates_self and PACKAGE_NAME not in cleanup_packages:
            cleanup_packages = list(cleanup_packages) + [PACKAGE_NAME]
        return packages, cleanup_packages

    module.bundled_runtime_package_source = bundled_runtime_package_source
    module.installed_version = installed_version
    module.build_package_update_lines = build_package_update_lines
    module.build_package_install_plan = build_package_install_plan
    return True
