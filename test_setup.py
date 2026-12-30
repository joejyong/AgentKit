"""Integration checks for portable setup. Everything lives under a temporary directory."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SHARED = Path(__file__).resolve().parent / "Shared"


def put(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(obj, dict):
        obj = json.dumps(obj, indent=2)
    path.write_bytes(obj.encode() if isinstance(obj, str) else obj)
    return path


def read(path):
    return json.loads(path.read_bytes())


def files(root):
    return {f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in root.rglob("*") if f.is_file()}


class Setup(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="Kit setup ")
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve()
        self.root = self.base / "Project with spaces"
        self.root.mkdir()
        self.kit = self.root / "Agent Kit"
        self.settings = self.kit / "Project.json"
        self.index = self.kit / "Capabilities.json"
        self.entry = self.root / "AGENTS.md"
        self.desc = self.root / "Sample.uproject"
        self.engine = self.base / "Engine"
        self.state = self.base / "Local"
        self.env = dict(os.environ, AGENT_KIT_STATE_DIR=str(self.state), PYTHONUTF8="1")
        self.call = lambda *args, **kwargs: self.cli(self.kit / "Shared/kit.py", *args, **kwargs)

    def cli(self, script, *args, code=0):
        result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", script, *args],
                                cwd=self.base, text=True, encoding="utf-8", env=self.env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
        self.assertEqual(result.returncode, code, result.stdout)
        self.assertNotIn("Traceback", result.stdout)
        return result.stdout

    def setup(self, *args, **kwargs):
        return self.cli(SHARED / "kit.py", "setup", self.root, "--entry", *args, **kwargs)

    def project(self, plugins=None):
        put(self.desc, {"FileVersion": 3, "EngineAssociation": "5.9", "Plugins": plugins or []})

    def add_tools(self, base):
        put(base / "Fleet.uplugin", {"FileVersion": 3, "VersionName": "2.4",
                                    "Modules": [{"Name": "FleetEditor", "Type": "Editor"}]})
        put(base / "Source/FleetEditor/FleetEditor.Build.cs", "// Module")
        put(base / "Source/FleetEditor/Actions.h", "UFUNCTION(meta=(AICallable))")
        put(base / "Docs/Usage.md", "Read the selected object.")
        return put(base / "Docs/AgentContext/Capabilities.json", {
            "schema": 1, "version": "1.0", "guides": ["Docs/Usage.md"],
            "toolsets": [{"target": "editor", "name": "Fleet", "module": "FleetEditor", "tools": ["Locate"]}]
        })

    def engine_fixture(self):
        put(self.engine / "Build/Build.version", {"MajorVersion": 5, "MinorVersion": 9})
        for plugin in ("ModelContextProtocol/ModelContextProtocol", "Toolsets/AllToolsets/AllToolsets"):
            put(self.engine / ("Plugins/Experimental/" + plugin + ".uplugin"), {"EnabledByDefault": True})

    def test_minimal_unreal_auto_then_new_plugin_and_disable(self):
        put(self.entry, "# Project\n\nPreserve me.\n")
        before = files(self.root)
        self.assertIn("Preview only", self.setup())
        self.assertEqual(before, files(self.root))
        self.setup("--apply")
        self.assertNotIn("Capabilities Index", self.call("rules"))
        self.assertFalse((self.kit / "Shared/Modules/Unreal").exists())
        self.assertFalse((self.kit / "Shared/Skills/unreal-qa").exists())
        self.assertFalse(self.index.exists())
        self.assertIn("0 file(s)", self.call("skills"))
        self.call("check")
        self.assertIn("Preview only. 0 file(s)", self.setup())
        saved = put(self.kit / "Documentation/Tasks/Local.md", "# Keep this\n")
        self.project()
        self.setup("--apply")
        self.assertIn("Capabilities Index", self.call("rules"))
        self.assertEqual(len(read(self.index)["providers"]), 1)
        self.assertFalse((self.root / ".codex").exists())
        self.assertFalse(self.state.exists())
        self.assertFalse((self.root / ".agents").exists())
        current = self.settings.read_bytes()
        manifest = self.add_tools(self.root / "Plugins/Fleet")
        self.project([{"Name": "Fleet", "Enabled": True}])
        before = files(self.root)
        self.assertIn("stale", self.call("check", code=1))
        self.setup()
        self.assertEqual(before, files(self.root))
        self.setup("--apply")
        self.assertIn("Locate", self.call("capabilities", "show", "Locate"))
        self.call("capabilities", "check")
        self.call("check")
        self.assertIn("Preview only. 0 file(s)", self.setup())
        self.project([{"Name": "Fleet", "Enabled": False}])
        put(manifest, "invalid metadata must be ignored while disabled")
        self.setup("--apply")
        self.assertNotIn("Locate", self.index.read_text())
        self.assertEqual(self.settings.read_bytes(), current)
        self.assertEqual(saved.read_text(), "# Keep this\n")
        self.assertEqual(self.entry.read_text().count("Agent Kit begin"), 1)

    def test_unreal_explicit_off_skips_malformed_or_multiple_projects(self):
        for name in ("One", "Two"):
            put(self.root / f"{name}.uproject", "not JSON")
        put(self.root / "Plugins/Bad/Bad.uplugin", "not JSON")
        self.setup("--unreal", "off", "--apply")
        self.assertNotIn("Unreal", self.call("rules"))
        self.assertIn("Preview only. 0 file(s)", self.setup())
        self.assertFalse(self.index.exists())
        self.call("check")
        self.call("capabilities", "show", code=2)
        self.setup("--unreal", "off", "--skills", code=2)
        self.assertFalse((self.root / ".agents").exists())

    def test_choose_one_and_protect_missing_project(self):
        self.project()
        put(self.root / "Other.uproject", {})
        self.setup("--apply", code=2)
        self.assertFalse(self.kit.exists())
        self.setup("--project", "Sample.uproject", "--apply")
        self.assertEqual(read(self.index)["project"], "Sample.uproject")
        self.assertIn("Preview only. 0 file(s)", self.setup())
        self.desc.unlink()
        self.setup("--apply", code=2)
        self.assertEqual(read(self.index)["project"], "Sample.uproject")
        self.setup("--project", "Other.uproject", "--apply")
        self.call("check")

    def test_orphan_unpinned_index(self):
        self.project()
        self.setup("--apply")
        self.desc.unlink()
        self.assertIn("no selected project", self.setup("--apply", code=2))
        self.call("check", code=1)
        self.setup("--unreal", "off", "--apply")
        self.assertFalse(self.index.exists())
        self.call("check")

    def test_pause_preserves_rules_and_user_files(self):
        self.project()
        self.setup("--profile", "unreal-perforce", "--skills", "--apply")
        cfg = read(self.settings)
        cfg["localRules"].append({"id": "local-check", "level": "required", "when": "Review",
                                  "instruction": "Preserve all approved work."})
        cfg["rules"]["architecture"] = "required"
        put(self.settings, cfg)
        local = put(self.root / ".agents/skills/private/SKILL.md", "Mine")
        stub = self.root / ".agents/skills/unreal-qa/SKILL.md"
        self.assertTrue(stub.is_file())
        self.call("configure", "--unreal", "off", "--apply", code=2)
        self.setup("--unreal", "off", "--apply")
        self.assertFalse(stub.exists() or self.index.exists())
        self.assertNotIn("Unreal", self.call("rules"))
        self.assertIn("Preserve all approved work.", self.call("rules"))
        self.assertEqual(local.read_text(), "Mine")
        self.call("check")
        self.assertIn("Preview only. 0 file(s)", self.setup())
        self.setup("--unreal", "on", "--apply")
        self.assertEqual(cfg, read(self.settings))
        self.assertFalse(stub.exists())
        self.call("check")

    def test_preexisting_custom_skills_and_index_conflict(self):
        self.project()
        custom = put(self.root / ".agents/skills/unreal-qa/SKILL.md", "User workflow")
        before = files(self.root)
        self.setup("--skills", "--apply", code=2)
        self.assertEqual(files(self.root), before)
        self.setup("--apply")
        self.assertEqual(custom.read_text(), "User workflow")
        put(self.index, "Hand-edited")
        before = files(self.root)
        self.setup("--apply", code=2)
        self.setup("--unreal", "off", "--apply", code=2)
        self.call("capabilities", "refresh", code=2)
        self.assertEqual(files(self.root), before)

    def test_manual_disable_respected_even_with_old_files(self):
        self.project()
        self.setup("--skills", "--apply")
        cfg = read(self.settings)
        cfg["rules"]["unreal"] = "off"
        put(self.settings, cfg)
        before = files(self.root)
        self.engine_fixture()
        self.call("unreal", self.root, "--engine", self.engine, "--apply", code=2)
        self.assertEqual(before, files(self.root))
        self.setup("--apply")
        self.assertFalse(self.index.exists())
        self.assertFalse((self.root / ".agents/skills/unreal-qa/SKILL.md").exists())
        self.assertFalse((self.kit / "Shared/Modules/Unreal/bootstrap.py").exists())
        self.call("check")

    def test_index_entry_postimage_and_changed_contract(self):
        self.project()
        manifest = put(self.root / "Docs/AgentContext/Capabilities.json",
                       {"schema": 1, "guides": ["AGENTS.md"], "toolsets": [
                           {"name": "Render", "target": "runtime", "tools": ["ListJobs"]}]})
        self.setup("--apply")
        self.call("check")
        first = read(self.index)["revision"]
        body = read(manifest)
        body["toolsets"][0]["tools"] = ["Jobs"]
        put(manifest, body)
        self.call("capabilities", "check", code=1)
        self.call("check", code=1)
        self.call("capabilities", "refresh")
        self.call("check")
        self.assertNotEqual(first, read(self.index)["revision"])
        self.assertNotIn("ListJobs", self.index.read_text())
        self.assertIn("Jobs", self.call("capabilities", "show", "Jobs"))

    def test_combined_setup_and_editor_command_agree(self):
        self.engine_fixture()
        plugin = self.base / "Library/Fleet"
        self.add_tools(plugin)
        opts = ("--create", "Sample", "--engine", self.engine, "--plugin", plugin, "--skills")
        self.setup(*opts)
        self.assertEqual(files(self.root), {})
        self.assertFalse(self.state.exists())
        self.setup(*opts, "--apply")
        self.call("check")
        self.assertIn("Locate", self.call("capabilities", "show", "Locate"))
        before = files(self.root)
        self.assertIn("Preview only. 0 file(s)", self.setup(*opts))
        self.assertIn("Applied 0 Kit file(s)", self.setup(*opts, "--apply"))
        self.assertEqual(files(self.root), before)
        source = self.root / "Plugins/Fleet/Source/FleetEditor/Actions.h"
        put(source, "UFUNCTION(meta=(AICallable)) void Added();")
        self.call("check", code=1)
        self.call("unreal", self.root, "--engine", self.engine, "--apply")
        self.call("check")
        self.assertFalse(any(b in self.index.read_bytes() for b in (b"http://", b"127.0.0.1")))

    def test_editor_only_target_off_cannot_be_overridden(self):
        self.project()
        self.engine_fixture()
        self.setup("--unreal", "off", "--apply")
        before = files(self.root)
        self.cli(SHARED / "kit.py", "unreal", self.root, "--engine", self.engine, "--apply", code=2)
        self.assertEqual(files(self.root), before)
        self.assertFalse(self.state.exists())

    def test_interactive_conflict_preserves_new_settings_and_source(self):
        self.project()
        self.setup("--apply")
        config = read(self.settings)
        config["project"] = "Changed by the owner"
        source = put(self.root / "Source/Sample/New.cpp", "int x;")
        for prompts, path, payload in ((["o", "y"], self.settings, json.dumps(config)),
                                       (["", "y"], source, "int y;")):
            with self.subTest(path=path):
                script = """
from pathlib import Path
import sys,runpy,builtins,json
script,root,path,payload,prompts=sys.argv[1:]
answers=iter(json.loads(prompts))
def reply(prompt):
    answer=next(answers)
    if answer in ("o", "y"):
        Path(path).write_text(payload,encoding="utf-8")
    return answer
builtins.input=reply
sys.argv=[script,"setup",root,"--entry","--confirm"]
runpy.run_path(script,run_name="__main__")
"""
                args = [sys.executable, "-I", "-B", "-X", "utf8", "-c", script, SHARED / "kit.py",
                        self.root, path, payload, json.dumps(prompts)]
                result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                                        cwd=self.base, env=self.env, timeout=30)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("changed", result.stderr)
                self.assertEqual(path.read_text(), payload)
                self.assertEqual(read(self.settings)["rules"]["unreal"], "required")

    def test_modified_installed_workflow_prevents_edits(self):
        self.project()
        self.setup("--apply")
        put(self.kit / "Shared/Skills/unreal-dev/SKILL.md", "local notes")
        before = files(self.root)
        self.setup("--unreal", "off", "--apply", code=2)
        self.assertEqual(files(self.root), before)


if __name__ == "__main__":
    unittest.main()
