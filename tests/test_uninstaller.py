import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import build  # noqa: E402

FOREIGN_SITECUSTOMIZE = "print('foreign sitecustomize')\n"


def run_python(python_path, cwd):
    env = {key: value for key, value in os.environ.items() if not key.startswith("PALLADIUM_")}
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    env["PYTHONPATH"] = os.pathsep.join(python_path)
    return subprocess.run(
        [sys.executable, "-s", "-c", "pass"],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )


class UninstallerTests(unittest.TestCase):
    def make_folder(self, root, name, entries):
        folder = os.path.join(root, name)
        for entry, content in entries.items():
            path = os.path.join(folder, entry)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as entry_file:
                entry_file.write(content)
        return folder

    def test_removes_own_entries_and_keeps_others(self):
        with tempfile.TemporaryDirectory() as root:
            payload = self.make_folder(root, "payload", {
                "palladium_appstore_uninstaller-0.3.0.dist-info/METADATA": "",
                "palladium_appstore/__init__.py": "",
                "palladium_appstore-0.2.0.dist-info/METADATA": "",
                "other/__init__.py": "",
            })
            shutil.copy2(build.UNINSTALLER_SOURCE, os.path.join(payload, "sitecustomize.py"))
            packages = self.make_folder(root, "packages", {
                "palladium_appstore/__init__.py": "",
                "palladium_appstore-0.3.0.dist-info/METADATA": "",
                "palladium_appstore_extra/__init__.py": "",
                "sitecustomize.py": "import palladium_appstore\n",
                "__pycache__/sitecustomize.cpython-313.pyc": "",
                "__pycache__/other.cpython-313.pyc": "",
            })
            foreign = self.make_folder(root, "foreign", {"sitecustomize.py": FOREIGN_SITECUSTOMIZE})

            result = run_python([payload, packages, foreign], root)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("[palladium-appstore-uninstaller] removed", result.stdout)
            self.assertNotIn("failed", result.stdout)
            self.assertEqual(os.listdir(payload), ["other"])
            self.assertEqual(sorted(os.listdir(packages)), ["__pycache__", "palladium_appstore_extra"])
            self.assertEqual(os.listdir(os.path.join(packages, "__pycache__")), ["other.cpython-313.pyc"])
            self.assertEqual(os.listdir(foreign), ["sitecustomize.py"])

            second_run = run_python([payload, packages, foreign], root)
            self.assertEqual(second_run.returncode, 0, second_run.stderr)
            self.assertIn("foreign sitecustomize", second_run.stdout)


class UninstallerBundleTests(unittest.TestCase):
    def test_bundle_holds_only_uninstaller_wheel(self):
        bundle_path = build.build_uninstaller()
        version = build.read_version()
        wheel_name = f"palladium_appstore_uninstaller-{version}-py3-none-any.whl"
        dist_info = f"palladium_appstore_uninstaller-{version}.dist-info"

        with zipfile.ZipFile(bundle_path) as bundle:
            self.assertEqual(bundle.namelist(), [wheel_name])
            with tempfile.TemporaryDirectory() as temp_dir:
                wheel_path = bundle.extract(wheel_name, temp_dir)
                with zipfile.ZipFile(wheel_path) as wheel:
                    names = wheel.namelist()

        self.assertEqual(names, [
            "sitecustomize.py",
            f"{dist_info}/METADATA",
            f"{dist_info}/WHEEL",
            f"{dist_info}/RECORD",
        ])
        self.assertFalse(os.path.exists(os.path.join(build.DIST_DIR, wheel_name)))


if __name__ == "__main__":
    unittest.main()
