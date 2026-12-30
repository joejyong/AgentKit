"""Source boundaries and portable installer contracts."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import build
from check_branch import validate


class BranchChecks(unittest.TestCase):
    def test_shared_scope(self):
        self.assertEqual(validate("dev", "main", ["Shared/kit.py"], ["Shared/kit.py"]), "shared")
        self.assertEqual(validate("ue/5.9", "ue/5.9", ["Shared/kit.py"], ["Shared/kit.py"]), "shared")
        with self.assertRaises(ValueError):
            validate("ue/5.9", "ue/5.7", [], [])

    def test_no_engine_code_on_shared_branches(self):
        engine = "Shared/Modules/Unreal/README.md"
        for branch in ("main", "dev"):
            with self.subTest(branch=branch), self.assertRaises(ValueError):
                validate(branch, "main", [engine], [engine])
        self.assertEqual(validate("ue/5.9", "ue/5.9", [engine], [engine]), "engine")

    def test_no_mixed_or_local_files(self):
        with self.assertRaisesRegex(ValueError, "Split shared"):
            validate("ue/5.7", "ue/5.7", [], ["Shared/kit.py", "UNREAL.md"])
        with self.assertRaisesRegex(ValueError, "workspace files"):
            validate("dev", "main", [".codex/config.toml"], [])

    def test_build_is_deterministic_and_installable(self):
        manifest, payload = build.build()
        self.assertEqual((manifest, payload), build.build())
        self.assertEqual(manifest["sha256"], build.digest(payload))
        self.assertEqual(manifest["edition"], json.loads(
            (build.ROOT / "Shared/Tools/edition.json").read_bytes())["name"])
        for name in manifest["files"]:
            if name.endswith(".py"):
                ast.parse((build.ROOT / name).read_text(encoding="utf-8-sig"), feature_version=(3, 10))

    def test_protect_existing_project_on_wrong_edition(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp).resolve()
            cli = [sys.executable, "-B", "-I", "-X", "utf8", build.ROOT / "Shared/kit.py",
                   "setup", target, "--entry", "--apply"]
            subprocess.run(cli, check=True, capture_output=True)
            marker = target / "Agent Kit/Shared/Tools/edition.json"
            marker.write_text('{"name":"different"}', encoding="utf-8")
            before = {f: f.read_bytes() for f in target.rglob("*") if f.is_file()}
            result = subprocess.run(cli, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"Different Kit edition", result.stderr)
            self.assertEqual(before, {f: f.read_bytes() for f in target.rglob("*") if f.is_file()})
