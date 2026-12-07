# palladium-appstore
Payload patches for AppStore Palladium version

Fixes bugs in older Palladium App Store builds that can't be updated yet. Install it as a payload bundle. Newer Palladium versions that already have a fix are left alone.

## Patches

| Patch | Fixes | Affected versions |
| --- | --- | --- |
| `version-compare` | Package Manager keeps showing an update after updating ([#92](https://github.com/tfourj/Palladium/issues/92)) | v1.3.0 to v1.4.6 |
| `package-list` | Shows `palladium-appstore` and its version in Package Manager | v1.3.0 and later |

## Install

1. Download `palladium-appstore-<version>.zip` from Releases.
2. In Palladium, open Settings > Package Manager and tap **Import Payload Bundle**.
3. Pick the `.zip` file.
4. Fully close and reopen Palladium.

Use the `.zip`, not the `.whl`. iOS often renames a downloaded `.whl`, and Palladium then can't install it.

Clearing payload packages removes the patches.

## Build

```bash
python3 scripts/build.py
```

The wheel and the `.zip` payload bundle are written to `dist/`.

## Test

```bash
PALLADIUM_REPO=/path/to/Palladium python3 -m unittest discover -s tests
```

`PALLADIUM_REPO` must be a Palladium checkout with release tags. Without it, only the unit tests run.

## Release

Publish a GitHub release with a version tag such as `v0.2.0`. The `Publish` workflow then:

1. Sets `__version__` to match the tag and builds.
2. Uploads the wheel to PyPI.
3. Attaches the `.whl` and `.zip` to the release.
4. Commits the new `__version__` to `main` if it changed.

PyPI publishing uses a trusted publisher for this repo's `publish.yml` with the `pypi` environment.

## How it works

The wheel ships a `sitecustomize.py`. Palladium puts its payload folder on `PYTHONPATH`, so Python imports it at startup. It registers an import hook that patches Palladium's bundled modules as they load. Each patch checks for the upstream fix first and skips itself on fixed versions.

To add a patch, create a module in `src/palladium_appstore/patches/` with an `apply(module)` function and register it in `patches/__init__.py`.
