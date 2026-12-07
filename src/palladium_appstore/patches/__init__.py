from collections import namedtuple

from . import version_compare

Patch = namedtuple("Patch", ["name", "apply"])

# Maps a Palladium module name to the patches applied right after it loads.
PATCHES = {
    version_compare.MODULE: [Patch(version_compare.NAME, version_compare.apply)],
}
