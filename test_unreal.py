"""Offline verification of this edition. Never alter a developer's engine or project."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import build

ROOT = build.ROOT
SHARED = ROOT / "Shared"
EDITION = json.loads((SHARED / "Tools/edition.json").read_bytes())["name"]
VERSION = EDITION.split("/")[1]


class EngineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Kit edition ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.project = self.base / "Game"
        self.project.mkdir()
        self.kit = self.project / "Agent Kit"
        self.descriptor = self.project / "Demo.uproject"
        self.env = dict(os.environ, AGENT_KIT_STATE_DIR=str(self.base / "state"), PYTHONUTF8="1")

    def invoke(self, script, *args, code=0):
        r = subprocess.run([sys.executable, "-B", "-I", "-X", "utf8", script, *args],
                           cwd=self.base, env=self.env, text=True, encoding="utf-8",
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        self.assertEqual(r.returncode, code, r.stdout)
        self.assertNotIn("Traceback", r.stdout)
        return r.stdout

    def setup(self, *args, code=0):
        return self.invoke(SHARED / "kit.py", "setup", self.project, "--entry", *args, code=code)

    def call(self, *args, code=0):
        return self.invoke(self.kit / "Shared/kit.py", *args, code=code)

    def test_installed_engine_rules_and_paths(self):
        self.descriptor.write_text(json.dumps({"EngineAssociation": VERSION, "FileVersion": 3}))
        self.setup("--skills")
        self.assertFalse(self.kit.exists())
        self.setup("--skills", "--apply")
        rules = self.call("rules")
        self.assertIn(f"UE {VERSION}", rules)
        self.assertIn("Skills/unreal-dev/SKILL.md", rules)
        self.assertIn("Skills/unreal-qa/SKILL.md", rules)
        self.assertIn("Preview only. 0 file(s)", self.setup("--skills"))
        self.assertIn("Preview only. 0 file(s)", self.call("skills"))
        self.assertFalse((self.project / ".codex").exists())
        self.assertFalse((self.base / "state").exists())
        self.call("check")
        guide = self.kit / "Shared/Modules/Unreal/Paths.md"
        example = guide.read_text(encoding="utf-8").split("```json", 1)[1]
        (self.project / "case.json").write_text(example.split("```", 1)[0], encoding="utf8")
        path = json.loads(self.call("paths", "case.json", "--json"))
        self.assertTrue(path["valid"])
        self.assertFalse(path["executed"])
        self.assertEqual(path["golden"], 1)

    def test_declared_different_version_stops_before_writing(self):
        wrong = "5.7" if VERSION == "5.9" else "5.9"
        self.descriptor.write_text(json.dumps({"EngineAssociation": wrong, "FileVersion": 3}))
        original = self.descriptor.read_bytes()
        self.assertIn("matching branch", self.setup("--apply", code=2))
        self.assertEqual(list(self.project.iterdir()), [self.descriptor])
        self.assertEqual(original, self.descriptor.read_bytes())

    def test_disabled_project_stays_generic(self):
        self.descriptor.write_text("invalid but irrelevant")
        self.setup("--unreal", "off", "--apply")
        self.call("check")
        self.assertNotIn("Skills/unreal-", self.call("rules"))
        self.assertIn("0 file(s)", self.call("skills"))
        self.assertFalse((self.kit / "Shared/Modules/Unreal/README.md").exists())

    def test_company_standard_examples_and_exceptions(self):
        self.setup("--profile", "unreal-perforce", "--name", "Example Game", "--prefix", "EG", "--apply")
        self.call("check", "--asset", "StaticMesh=SM_Example")
        self.call("check", "--asset", "SkeletalMesh=SK_Wrong", code=1)
        sys.path.insert(0, str(SHARED / "Validation"))
        from architecture_tests import exercise

        def run(root, *args, **kwargs):
            self.assertEqual(root, self.project)
            return self.call(*args, **kwargs)

        exercise(self.project, run, self.assertTrue)

    def test_edition_specific_commands(self):
        command = self.invoke(SHARED / "kit.py", "setup", "--help")
        if VERSION == "5.7":
            for flag in ("--mcp", "--port", "--engine", "--create"):
                self.assertNotIn(flag, command)
            self.setup("--mcp", "--apply", code=2)
            self.assertFalse(self.kit.exists())
            self.setup("--unreal", "on", "--skills", "--apply")
            self.assertFalse((self.kit / "Capabilities.json").exists())
            self.assertFalse((self.project / ".codex").exists())
            self.assertIn("commandlets", self.call("rules"))
            for f in (self.kit / "Shared").rglob("*"):
                if f.is_file():
                    self.assertNotRegex(f.read_text(encoding="utf-8-sig").lower(),
                                        r"mcp|alltoolsets|modelcontextprotocol|capabilities\.json|serverportnumber",
                                        str(f))
        else:
            self.assertIn("--mcp", command)
            self.setup("--unreal", "on", "--apply")
            self.assertIn("capabilities check", self.call("rules"))
