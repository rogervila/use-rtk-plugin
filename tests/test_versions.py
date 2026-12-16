import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "bump-version.py"


def load_bump_module():
    spec = importlib.util.spec_from_file_location("bump_version", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BUMP = load_bump_module()


class VersionTests(unittest.TestCase):
    def copy_manifests(self, dest):
        for rel_path in (*BUMP.PLUGIN_MANIFESTS, *BUMP.MARKETPLACE_MANIFESTS):
            target = dest / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel_path, target)

    def test_repo_manifests_share_one_valid_version(self):
        version = BUMP.validate_versions(ROOT)
        self.assertRegex(version, r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")

    def test_bump_patch_minor_major_and_explicit_updates_all_manifests(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            self.copy_manifests(temp_root)

            BUMP.bump_all("0.1.0", temp_root)
            self.assertEqual(BUMP.bump_all("patch", temp_root), "0.1.1")
            self.assertEqual(BUMP.validate_versions(temp_root), "0.1.1")

            self.assertEqual(BUMP.bump_all("minor", temp_root), "0.2.0")
            self.assertEqual(BUMP.validate_versions(temp_root), "0.2.0")

            self.assertEqual(BUMP.bump_all("major", temp_root), "1.0.0")
            self.assertEqual(BUMP.validate_versions(temp_root), "1.0.0")

            self.assertEqual(BUMP.bump_all("2.3.4", temp_root), "2.3.4")
            for rel_path in BUMP.MARKETPLACE_MANIFESTS:
                data = json.loads((temp_root / rel_path).read_text(encoding="utf-8"))
                self.assertEqual(data["version"], "2.3.4")
                self.assertEqual(data["plugins"][0]["version"], "2.3.4")

    def test_detects_version_drift_and_resyncs_with_explicit_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            self.copy_manifests(temp_root)

            marketplace = temp_root / ".claude-plugin/marketplace.json"
            data = json.loads(marketplace.read_text(encoding="utf-8"))
            data["plugins"][0]["version"] = "9.9.9"
            marketplace.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

            with self.assertRaises(ValueError):
                BUMP.validate_versions(temp_root)
            with self.assertRaises(ValueError):
                BUMP.bump_all("patch", temp_root)

            self.assertEqual(BUMP.bump_all("0.1.1", temp_root), "0.1.1")
            self.assertEqual(BUMP.validate_versions(temp_root), "0.1.1")

    def test_rejects_invalid_semver(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            self.copy_manifests(temp_root)
            with self.assertRaises(ValueError):
                BUMP.bump_all("v0.2.0", temp_root)

    def test_cli_check_passes(self):
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--check"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), BUMP.validate_versions(ROOT))
