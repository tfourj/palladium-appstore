# palladium-appstore
Payload patches for AppStore Palladium version

Fixes bugs in the [Palladium](https://github.com/tfourj/Palladium) App Store release (v1.3.0), which can't be updated yet. Install it as a payload bundle. Other Palladium versions are left alone.

## Patches

The Palladium fix column links the upstream pull request each patch backports. Patches without one support the patcher itself.

| Patch | Does | Palladium fix |
| --- | --- | --- |
| `version-compare` | Fixes Package Manager showing an update after updating | [#93](https://github.com/tfourj/Palladium/pull/93) |
| `package-list` | Shows `palladium-appstore` and its version in Package Manager | |
| `self-update` | Checks for and installs new `palladium-appstore` versions with the other packages | |
| `audio-codec` | Fixes ffprobe audio codec detection through the ffmpeg bridge | [#29](https://github.com/tfourj/Palladium/pull/29) |
| `ffmpeg-version` | Fixes ffmpeg version and libfdk-aac detection through the ffmpeg bridge | [#31](https://github.com/tfourj/Palladium/pull/31) |
| `ffprobe-output` | Fixes ffprobe metadata parsing when log output gets mixed in | [#32](https://github.com/tfourj/Palladium/pull/32) |
| `console-log` | Shows `palladium-appstore` startup messages in Palladium's console | |
| `title-length` | Limits titles in default filenames to 200 bytes, so long titles no longer fail to download | [#69](https://github.com/tfourj/Palladium/pull/69) |

## Install

1. Download `palladium-appstore-<version>.zip` from Releases.
2. In Palladium, open Settings > Package Manager > Package Manager Settings and tap **Import Payload Bundle**.
3. Pick the `.zip` file.
4. Fully close and reopen Palladium.

Use the `.zip`, not the `.whl`. iOS often renames a downloaded `.whl`, and Palladium then can't install it.

After that, new versions arrive through Package Manager updates. An updated copy is installed into Palladium's pip packages, so clearing payload packages no longer removes it. The newest installed copy always runs, so importing an older `.zip` doesn't downgrade.

## Uninstall

1. Download `palladium-appstore-uninstaller-<version>.zip` from Releases.
2. Import it with **Import Payload Bundle**, like the install.
3. Fully close and reopen Palladium.

On that launch it removes every copy of `palladium-appstore`, then itself. To downgrade, uninstall first, then install the older `.zip`.

## Build

```bash
python3 scripts/build.py
```

The wheel, the `.zip` payload bundle and the uninstaller bundle are written to `dist/`.

## Test

```bash
PALLADIUM_REPO=/path/to/Palladium python3 -m unittest discover -s tests
```

`PALLADIUM_REPO` must be a Palladium checkout with release tags. Without it, only the unit tests run.

## Release

Publish a GitHub release with a version tag such as `v0.2.0`. The `Publish` workflow then:

1. Sets `__version__` to match the tag and builds.
2. Uploads the wheel to PyPI.
3. Attaches the `.whl`, the `.zip` and the uninstaller `.zip` to the release.
4. Commits the new `__version__` to `main` if it changed.

PyPI publishing uses a trusted publisher for this repo's `publish.yml` with the `pypi` environment.

## How it works

The wheel ships a `sitecustomize.py`. Palladium puts its payload and pip folders on `PYTHONPATH`, so Python imports it at startup. It loads the newest installed copy of `palladium_appstore`, which reads the app version from `Info.plist`. On v1.3.0 it registers an import hook that patches Palladium's bundled modules as they load.

To add a patch, create a module in `src/palladium_appstore/patches/` with an `apply(module)` function and register it in `patches/__init__.py`.
