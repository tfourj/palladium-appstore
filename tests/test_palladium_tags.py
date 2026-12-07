"""Run the built wheel against real Palladium releases.

Each test installs the wheel with that release's own payload installer, then
imports its bundled palladium_ytdlp in a fresh interpreter so sitecustomize
runs exactly as it does at app startup.

Set PALLADIUM_REPO to a Palladium checkout with release tags. Tests are
skipped when it is not available.
"""

import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import build_wheel  # noqa: E402

PALLADIUM_REPO = os.environ.get("PALLADIUM_REPO", "")
PYTHON_SOURCE = "Palladium/Services/Python"
MANAGED_PACKAGES_MANIFEST = "Palladium/Resources/ManagedPipPackages.txt"
PATCHED_TAGS = ("v1.3.0", "v1.4.0", "v1.4.6")
FIXED_TAGS = ("v1.5.0", "v1.5.2")

INSTALLED = {"gallery-dl": "1.0.0dev", "yt-dlp": "2026.1.1"}
INDEXED = {"gallery-dl": ["1.0.0.dev0"], "yt-dlp": ["2026.1.2"]}

PROBE = textwrap.dedent(
    f"""
    import json
    import palladium_ytdlp.packages as packages

    installed = {INSTALLED!r}
    indexed = {INDEXED!r}
    print(json.dumps({{
        "applied": getattr(packages, "__palladium_appstore_patches__", []),
        "lines": packages.build_package_update_lines(installed, indexed),
        "plan": list(packages.build_package_install_plan(installed, indexed)[0]),
    }}))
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
    env.update(values)
    return env


def install_payload(scripts_dir, wheel_path, payload_dir):
    script = (
        "import sys\n"
        "from palladium_ytdlp.packages import install_payload_zip\n"
        "install_payload_zip(sys.argv[1], sys.argv[2])\n"
    )
    subprocess.run(
        [sys.executable, "-c", script, wheel_path, payload_dir],
        cwd=scripts_dir,
        env=clean_env(PYTHONPATH=scripts_dir),
        capture_output=True,
        check=True,
    )


def probe(scripts_dir, payload_dir=None):
    path_entries = [payload_dir, scripts_dir] if payload_dir else [scripts_dir]
    result = subprocess.run(
        [sys.executable, "-c", PROBE],
        cwd=scripts_dir,
        env=clean_env(PYTHONPATH=os.pathsep.join(path_entries)),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout.strip().splitlines()[-1])


@unittest.skipUnless(has_palladium_repo(), "set PALLADIUM_REPO to a Palladium checkout with tags")
class PalladiumReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wheel_path = build_wheel.build()

    def run_release(self, tag, with_payload=True):
        with tempfile.TemporaryDirectory() as temp_dir:
            scripts_dir = extract_release(tag, os.path.join(temp_dir, "release"))
            payload_dir = None
            if with_payload:
                payload_dir = os.path.join(temp_dir, "manual-payload-packages")
                os.makedirs(payload_dir)
                install_payload(scripts_dir, self.wheel_path, payload_dir)
            return probe(scripts_dir, payload_dir)

    def test_bug_reproduces_without_payload(self):
        result = self.run_release("v1.3.0", with_payload=False)
        self.assertIn("gallery-dl: 1.0.0dev -> 1.0.0.dev0", result["lines"])

    def test_patch_fixes_affected_releases(self):
        for tag in PATCHED_TAGS:
            with self.subTest(tag=tag):
                result = self.run_release(tag)
                self.assertEqual(result["applied"], ["version-compare"])
                self.assertEqual(result["lines"], ["yt-dlp: 2026.1.1 -> 2026.1.2"])
                self.assertEqual(result["plan"], ["yt-dlp==2026.1.2"])

    def test_patch_skips_fixed_releases(self):
        for tag in FIXED_TAGS:
            with self.subTest(tag=tag):
                result = self.run_release(tag)
                self.assertEqual(result["applied"], [])
                self.assertEqual(result["lines"], ["yt-dlp: 2026.1.1 -> 2026.1.2"])
                self.assertEqual(result["plan"], ["yt-dlp==2026.1.2"])


if __name__ == "__main__":
    unittest.main()
