from collections import namedtuple

Patch = namedtuple("Patch", ["name", "apply"])

# Maps a Palladium module name to the patches applied right after it loads.
PATCHES = {}
