"""Compare package versions by PEP 440 instead of raw strings.

Palladium v1.3.0 to v1.4.6 compared installed and indexed versions as plain
strings, so equal versions written differently (1.0.0dev vs 1.0.0.dev0) kept
showing an update. Fixed upstream in v1.5.0 (tfourj/Palladium#93).

The buggy comparisons are inline, so this patch wraps the affected functions
and drops results where both versions are equal by PEP 440.
"""

import functools
import re

NAME = "version-compare"
MODULE = "palladium_ytdlp.packages"

REQUIRED_FUNCTIONS = (
    "build_package_update_lines",
    "build_package_install_plan",
    "check_package_updates",
    "normalized_version_text",
)

UP_TO_DATE_MESSAGE = "All packages are up to date."

_UPDATE_LINE = re.compile(r"^(?P<name>[^:\s]+): (?P<old>\S+) -> (?P<new>\S+)$")


_version_class = None


def load_version_class():
    """Import the Version class once.

    Call this before Palladium runs pip, which warns about imports of new
    modules after an in-process install.
    """
    global _version_class
    if _version_class is not None:
        return _version_class

    try:
        from packaging.version import Version
    except ImportError:
        try:
            from pip._vendor.packaging.version import Version
        except ImportError:
            return None

    _version_class = Version
    return Version


def parse_version(value):
    Version = load_version_class()
    if Version is None:
        return None

    try:
        return Version(str(value or "").strip())
    except Exception:
        return None


def versions_match(first, second):
    first_text = str(first or "").strip()
    second_text = str(second or "").strip()
    if first_text == second_text:
        return True

    first_version = parse_version(first_text)
    second_version = parse_version(second_text)
    if first_version is None or second_version is None:
        return False
    return first_version == second_version


def is_redundant_update_line(line):
    match = _UPDATE_LINE.match(str(line).strip())
    if not match:
        return False
    return versions_match(match.group("old"), match.group("new"))


def filter_update_lines(lines):
    return [line for line in lines if not is_redundant_update_line(line)]


def apply(module):
    if hasattr(module, "versions_match"):
        return False
    for function_name in REQUIRED_FUNCTIONS:
        if not callable(getattr(module, function_name, None)):
            return False

    load_version_class()
    original_update_lines = module.build_package_update_lines
    original_install_plan = module.build_package_install_plan
    original_check_updates = module.check_package_updates
    normalized_version_text = module.normalized_version_text

    @functools.wraps(original_update_lines)
    def build_package_update_lines(*args, **kwargs):
        return filter_update_lines(original_update_lines(*args, **kwargs))

    @functools.wraps(original_install_plan)
    def build_package_install_plan(
        installed_versions,
        indexed_versions,
        custom_versions=None,
        package_source=None,
    ):
        packages, cleanup_packages = original_install_plan(
            installed_versions,
            indexed_versions,
            custom_versions=custom_versions,
            package_source=package_source,
        )
        if (package_source or {}).get("mode") == "custom":
            return packages, cleanup_packages

        kept_packages = []
        kept_cleanup = list(cleanup_packages)
        for spec in packages:
            package_name, separator, requested_version = str(spec).partition("==")
            current_version = normalized_version_text((installed_versions or {}).get(package_name))
            if separator and current_version and versions_match(requested_version, current_version):
                print(f"[palladium] skipping {package_name}; already on requested version {requested_version}")
                if package_name in kept_cleanup:
                    kept_cleanup.remove(package_name)
                continue
            kept_packages.append(spec)
        return kept_packages, kept_cleanup

    @functools.wraps(original_check_updates)
    def check_package_updates(*args, **kwargs):
        result = original_check_updates(*args, **kwargs)
        if not (isinstance(result, tuple) and len(result) == 2):
            return result

        has_updates, summary = result
        if has_updates is not True or not isinstance(summary, str):
            return result

        lines = summary.splitlines()
        kept_lines = filter_update_lines(lines)
        if len(kept_lines) == len(lines):
            return result
        if not kept_lines:
            return False, UP_TO_DATE_MESSAGE
        return True, "\n".join(kept_lines)

    module.build_package_update_lines = build_package_update_lines
    module.build_package_install_plan = build_package_install_plan
    module.check_package_updates = check_package_updates
    return True
