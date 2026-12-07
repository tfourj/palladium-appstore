"""Runtime patches for older Palladium App Store builds.

Palladium imports ``sitecustomize`` from its manual payload folder at Python
startup. That module calls ``install()``, which registers an import hook that
patches Palladium's bundled modules as they load.
"""

__version__ = "0.1.0"

_installed = False


def install():
    global _installed
    if _installed:
        return
    _installed = True

    from .hook import install_hook
    from .patches import PATCHES

    install_hook(PATCHES)
