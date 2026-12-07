"""Run the built payload against real Palladium releases.

Each test installs the payload bundle with that release's own payload
installer, then imports its bundled palladium_ytdlp in a fresh interpreter so
sitecustomize runs exactly as it does at app startup. A fake Info.plist next
to a fake executable reports the release's app version.

Set PALLADIUM_REPO to a Palladium checkout with release tags. Tests are
skipped when it is not available.
"""

import io
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import unittest
from collections import namedtuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import build  # noqa: E402
from palladium_appstore import __version__  # noqa: E402
from palladium_appstore.patches import package_list  # noqa: E402

PALLADIUM_REPO = os.environ.get("PALLADIUM_REPO", "")
PYTHON_SOURCE = "Palladium/Services/Python"
MANAGED_PACKAGES_MANIFEST = "Palladium/Resources/ManagedPipPackages.txt"
SUPPORTED_TAG = "v1.3.0"
OTHER_TAGS = ("v1.4.0", "v1.4.6", "v1.5.0", "v1.5.2")
PACKAGE_NAME = "palladium-appstore"
NEXT_VERSION = "99.0.0"

Release = namedtuple("Release", ["scripts_dir", "packages_dir", "payload_dir", "app_dir"])

PROBE_PREFIX = textwrap.dedent(
    """
    import json
    import os
    import palladium_ytdlp.maintenance as maintenance
    import palladium_ytdlp.packages as packages
    import palladium_ytdlp.shared as shared
    from palladium_ytdlp.entrypoints import run_package_maintenance

    install_target = os.environ["PALLADIUM_PYTHON_PACKAGES"]

    def applied(module):
        return getattr(module, "__palladium_appstore_patches__", [])

    """
)


def has_palladium_repo():
    if not PALLADIUM_REPO or not os.path.isdir(PALLADIUM_REPO):
        return False
    result = subprocess.run(
        ["git", "-C", PALLADIUM_REPO, "rev-parse", "--verify", "--quiet", "v1.3.0^{commit}"],
        capture_output=True,
    )
    return result.returncode == 0


def release_has_path(tag, path):
    result = subprocess.run(
        ["git", "-C", PALLADIUM_REPO, "cat-file", "-e", f"{tag}:{path}"],
        capture_output=True,
    )
    return result.returncode == 0


def extract_release(tag, destination):
    paths = [PYTHON_SOURCE]
    if release_has_path(tag, MANAGED_PACKAGES_MANIFEST):
        paths.append(MANAGED_PACKAGES_MANIFEST)

    archive = subprocess.run(
        ["git", "-C", PALLADIUM_REPO, "archive", "--format=tar", tag, *paths],
        capture_output=True,
        check=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(destination, filter="data")
    return os.path.join(destination, PYTHON_SOURCE)


def clean_env(**values):
    env = {key: value for key, value in os.environ.items() if not key.startswith("PALLADIUM_")}
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    env.update(values)
    return env


def install_payload(scripts_dir, payload_path, payload_dir, file_name=None):
    """Install a payload the way Palladium does, optionally under another file name."""
    if file_name:
        renamed_path = os.path.join(os.path.dirname(payload_dir), file_name)
        shutil.copyfile(payload_path, renamed_path)
        payload_path = renamed_path

    script = (
        "import sys\n"
        "from palladium_ytdlp.packages import install_payload_zip\n"
        "install_payload_zip(sys.argv[1], sys.argv[2])\n"
    )
    return subprocess.run(
        [sys.executable, "-c", script, payload_path, payload_dir],
        cwd=scripts_dir,
        env=clean_env(PYTHONPATH=scripts_dir),
        capture_output=True,
        text=True,
    )


def write_info_plist(app_dir, app_version):
    os.makedirs(app_dir, exist_ok=True)
    with open(os.path.join(app_dir, "Info.plist"), "wb") as plist_file:
        plistlib.dump({"CFBundleShortVersionString": app_version}, plist_file, fmt=plistlib.FMT_BINARY)


def copy_as_newer_version(payload_dir, packages_dir, version):
    """Simulate Palladium's pip update installing a newer copy into python-packages."""
    shutil.copytree(os.path.join(payload_dir, "palladium_appstore"), os.path.join(packages_dir, "palladium_appstore"))
    shutil.copy2(os.path.join(payload_dir, "sitecustomize.py"), packages_dir)

    old_dist_info = f"palladium_appstore-{__version__}.dist-info"
    new_dist_info = os.path.join(packages_dir, f"palladium_appstore-{version}.dist-info")
    shutil.copytree(os.path.join(payload_dir, old_dist_info), new_dist_info)

    replacements = (
        (os.path.join(new_dist_info, "METADATA"), r"^Version: .*$", f"Version: {version}"),
        (os.path.join(packages_dir, "palladium_appstore", "__init__.py"),
         r'^__version__ = ".*"$', f'__version__ = "{version}"'),
    )
    for path, pattern, replacement in replacements:
        with open(path, "r", encoding="utf-8") as source_file:
            text = source_file.read()
        with open(path, "w", encoding="utf-8") as source_file:
            source_file.write(re.sub(pattern, replacement, text, count=1, flags=re.MULTILINE))


@unittest.skipUnless(has_palladium_repo(), "set PALLADIUM_REPO to a Palladium checkout with tags")
class PalladiumReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wheel_path = build.build()
        cls.bundle_path = build.build_bundle(cls.wheel_path)

    def make_release(self, tag, with_payload=True, app_version=None):
        temp_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, temp_dir, ignore_errors=True)

        scripts_dir = extract_release(tag, os.path.join(temp_dir, "release"))
        packages_dir = os.path.join(temp_dir, "python-packages")
        payload_dir = os.path.join(temp_dir, "manual-payload-packages")
        app_dir = os.path.join(temp_dir, "Palladium.app")
        os.makedirs(packages_dir)
        os.makedirs(payload_dir)

        if app_version is None:
            app_version = tag.lstrip("v")
        if app_version:
            write_info_plist(app_dir, app_version)

        if with_payload:
            result = install_payload(scripts_dir, self.bundle_path, payload_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
        return Release(scripts_dir, packages_dir, payload_dir, app_dir)

    def probe(self, release, code):
        env = clean_env(
            PYTHONPATH=os.pathsep.join([release.payload_dir, release.packages_dir, release.scripts_dir]),
            PALLADIUM_PYTHON_PACKAGES=release.packages_dir,
            PALLADIUM_MANUAL_PAYLOAD_PACKAGES=release.payload_dir,
            PALLADIUM_EXECUTABLE_PATH=os.path.join(release.app_dir, "Palladium"),
        )
        script = PROBE_PREFIX + textwrap.dedent(code) + "\nprint(json.dumps(result))\n"
        completed = subprocess.run(
            [sys.executable, "-c", script],
            cwd=release.scripts_dir,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout.strip().splitlines()[-1])

    def try_install(self, tag, payload_path, file_name):
        with tempfile.TemporaryDirectory() as temp_dir:
            scripts_dir = extract_release(tag, os.path.join(temp_dir, "release"))
            payload_dir = os.path.join(temp_dir, "manual-payload-packages")
            os.makedirs(payload_dir)
            result = install_payload(scripts_dir, payload_path, payload_dir, file_name)
            installed = os.path.isfile(os.path.join(payload_dir, "sitecustomize.py"))
            return result, installed

    def test_bundle_installs_under_ios_file_names(self):
        names = (
            "palladium-appstore-0.1.0.zip",
            "palladium-appstore-0.1.0 2.zip",
            "palladium-appstore-0.1.0.zip 2",
            "payload",
        )
        for name in names:
            with self.subTest(name=name):
                result, installed = self.try_install(SUPPORTED_TAG, self.bundle_path, name)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(installed)

    def test_renamed_wheel_fails(self):
        wheel_name = os.path.basename(self.wheel_path)
        for name in (wheel_name + ".zip", wheel_name + " 2"):
            with self.subTest(name=name):
                result, installed = self.try_install(SUPPORTED_TAG, self.wheel_path, name)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("does not contain wheels", result.stderr)
                self.assertFalse(installed)

    def test_applies_all_patches_on_v1_3_0(self):
        result = self.probe(self.make_release(SUPPORTED_TAG), """
            result = {
                "shared": applied(shared),
                "packages": applied(packages),
                "maintenance": applied(maintenance),
            }
        """)
        self.assertEqual(result, {
            "shared": ["self-update"],
            "packages": ["version-compare", "self-update"],
            "maintenance": ["package-list"],
        })

    def test_leaves_other_app_versions_untouched(self):
        code = """
            result = {
                "applied": applied(shared) + applied(packages) + applied(maintenance),
                "tracked": "palladium-appstore" in shared.TRACKED_PACKAGES,
                "versions": json.loads(run_package_maintenance("versions"))["versions"],
            }
        """
        cases = [(tag, None) for tag in OTHER_TAGS] + [(SUPPORTED_TAG, ""), (SUPPORTED_TAG, "1.3.1")]
        for tag, app_version in cases:
            with self.subTest(tag=tag, app_version=app_version):
                original = self.probe(self.make_release(tag, with_payload=False, app_version=app_version), code)
                patched = self.probe(self.make_release(tag, app_version=app_version), code)
                self.assertEqual(patched["applied"], [])
                self.assertFalse(patched["tracked"])
                self.assertEqual(patched["versions"], original["versions"])

    def test_version_compare(self):
        code = """
            installed = {"gallery-dl": "1.0.0dev", "yt-dlp": "2026.1.1"}
            indexed = {"gallery-dl": ["1.0.0.dev0"], "yt-dlp": ["2026.1.2"]}
            result = {
                "lines": packages.build_package_update_lines(installed, indexed),
                "plan": packages.build_package_install_plan(installed, indexed)[0],
            }
        """
        original = self.probe(self.make_release(SUPPORTED_TAG, with_payload=False), code)
        patched = self.probe(self.make_release(SUPPORTED_TAG), code)

        self.assertIn("gallery-dl: 1.0.0dev -> 1.0.0.dev0", original["lines"])
        self.assertEqual(patched["lines"], ["yt-dlp: 2026.1.1 -> 2026.1.2"])
        self.assertEqual(patched["plan"], ["yt-dlp==2026.1.2"])

    def test_package_row(self):
        code = 'result = json.loads(run_package_maintenance("versions"))["versions"]'
        original = self.probe(self.make_release(SUPPORTED_TAG, with_payload=False), code)
        patched = self.probe(self.make_release(SUPPORTED_TAG), code)

        expected = dict(original, **{PACKAGE_NAME: __version__})
        self.assertTrue(package_list.inject_package_row(expected, __version__))
        self.assertEqual(patched, expected)
        self.assertIn(f"\n{PACKAGE_NAME}: {__version__}", "\n".join(patched.values()))

    def test_self_update_is_offered(self):
        result = self.probe(self.make_release(SUPPORTED_TAG), f"""
            installed = packages.collect_versions(install_target=install_target, allow_cache_fallback=False)
            indexed = {{"{PACKAGE_NAME}": ["{NEXT_VERSION}"]}}
            result = {{
                "installed": installed.get("{PACKAGE_NAME}"),
                "pinned": packages.is_bundled_runtime_package("{PACKAGE_NAME}"),
                "lines": packages.build_package_update_lines(installed, indexed),
                "plan": packages.build_package_install_plan(installed, indexed),
            }}
        """)
        self.assertEqual(result["installed"], __version__)
        self.assertFalse(result["pinned"])
        self.assertEqual(result["lines"], [f"{PACKAGE_NAME}: {__version__} -> {NEXT_VERSION}"])
        self.assertEqual(result["plan"], [[f"{PACKAGE_NAME}=={NEXT_VERSION}"], [PACKAGE_NAME]])

    def test_updated_copy_loads_on_next_launch(self):
        release = self.make_release(SUPPORTED_TAG)
        copy_as_newer_version(release.payload_dir, release.packages_dir, NEXT_VERSION)

        result = self.probe(release, f"""
            import palladium_appstore
            installed = packages.collect_versions(install_target=install_target, allow_cache_fallback=False)
            indexed = {{"{PACKAGE_NAME}": ["{NEXT_VERSION}"]}}
            result = {{
                "loaded_from": os.path.dirname(os.path.dirname(palladium_appstore.__file__)),
                "loaded_version": palladium_appstore.__version__,
                "installed": installed.get("{PACKAGE_NAME}"),
                "lines": packages.build_package_update_lines(installed, indexed),
                "packages": applied(packages),
            }}
        """)
        self.assertEqual(result["loaded_from"], release.packages_dir)
        self.assertEqual(result["loaded_version"], NEXT_VERSION)
        self.assertEqual(result["installed"], NEXT_VERSION)
        self.assertEqual(result["lines"], [])
        self.assertEqual(result["packages"], ["version-compare", "self-update"])


if __name__ == "__main__":
    unittest.main()
