"""Runtime patches for the Palladium App Store release (v1.3.0).

Palladium imports ``sitecustomize`` from its manual payload folder at Python
startup. That module calls ``install()``, which registers an import hook that
patches Palladium's bundled modules as they load. Other app versions are left
untouched.
"""

__version__ = "0.1.0"

_installed = False


def install():
    global _installed
    if _installed:
        return
    _installed = True

    from .app import app_version, is_supported_app
    from .log import log

    if not is_supported_app():
        log(f"app version {app_version() or 'unknown'} not supported, patches off")
        return

    from .hook import install_hook
    from .patches import PATCHES

    install_hook(PATCHES)
