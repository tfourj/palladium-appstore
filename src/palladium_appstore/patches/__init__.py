from collections import namedtuple

from . import package_list, self_update, version_compare

Patch = namedtuple("Patch", ["name", "apply"])

# Maps a Palladium module name to the patches applied right after it loads.
PATCHES = {
    self_update.SHARED_MODULE: [Patch(self_update.NAME, self_update.apply_shared)],
    version_compare.MODULE: [
        Patch(version_compare.NAME, version_compare.apply),
        Patch(self_update.NAME, self_update.apply_packages),
    ],
    package_list.MODULE: [Patch(package_list.NAME, package_list.apply)],
}
