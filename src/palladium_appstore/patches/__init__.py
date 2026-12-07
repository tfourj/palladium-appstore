from collections import namedtuple

from . import package_list, version_compare

Patch = namedtuple("Patch", ["name", "apply"])

# Maps a Palladium module name to the patches applied right after it loads.
PATCHES = {
    version_compare.MODULE: [Patch(version_compare.NAME, version_compare.apply)],
    package_list.MODULE: [Patch(package_list.NAME, package_list.apply)],
}
