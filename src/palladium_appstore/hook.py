import importlib.abc
import sys

from .log import log, log_applied


def run_patches(module, patches):
    applied = getattr(module, "__palladium_appstore_patches__", None)
    if applied is None:
        applied = []
        try:
            module.__palladium_appstore_patches__ = applied
        except Exception:
            pass

    for patch in patches:
        if patch.name in applied:
            continue
        try:
            if patch.apply(module):
                applied.append(patch.name)
                log_applied(patch.name)
        except Exception as error:
            log(f"failed to apply {patch.name}: {error!r}")


class _PatchingLoader(importlib.abc.Loader):
    def __init__(self, loader, patches):
        self._loader = loader
        self._patches = patches

    def create_module(self, spec):
        return self._loader.create_module(spec)

    def exec_module(self, module):
        self._loader.exec_module(module)
        run_patches(module, self._patches)

    def __getattr__(self, name):
        return getattr(self._loader, name)


class PatchFinder(importlib.abc.MetaPathFinder):
    def __init__(self, patches_by_module):
        self._patches_by_module = patches_by_module

    def find_spec(self, fullname, path=None, target=None):
        patches = self._patches_by_module.get(fullname)
        if not patches:
            return None

        for finder in sys.meta_path:
            if finder is self or not hasattr(finder, "find_spec"):
                continue
            spec = finder.find_spec(fullname, path, target)
            if spec is None:
                continue
            if spec.loader is not None and hasattr(spec.loader, "exec_module"):
                spec.loader = _PatchingLoader(spec.loader, patches)
            return spec
        return None


def install_hook(patches_by_module):
    for finder in sys.meta_path:
        if isinstance(finder, PatchFinder):
            return

    sys.meta_path.insert(0, PatchFinder(patches_by_module))

    for module_name, patches in patches_by_module.items():
        module = sys.modules.get(module_name)
        if module is not None:
            run_patches(module, patches)
