"""Check installation and suite entry points in a synthetic consumer."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SHARED = Path(__file__).parent / "Shared"

class AgentSuites(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "App"
        self.project.mkdir()
        (self.project / "App.uproject").write_text(json.dumps({
            "FileVersion": 3, "EngineAssociation": "5.9", "Plugins": []}))

    def call(self, *args, installed=False):
        kit = self.project / "Agent Kit/Shared" if installed else SHARED
        return subprocess.run([sys.executable, "-B", kit / "kit.py", *args], cwd=self.project,
                              capture_output=True, text=True, timeout=45)

    def test_installed_command(self):
        setup = self.call("setup", self.project, "--entry", "--skills", "--apply")
        self.assertEqual(setup.returncode, 0, setup.stderr)
        result = self.call("qa", "--help", installed=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for level in ("development", "first-playable", "feature-complete", "production"):
            self.assertIn(level, result.stdout)
        for role in ("unreal-dev","unreal-qa"):
            text = (self.project / "Agent Kit/Shared/Skills" / role / "SKILL.md").read_text(encoding="utf8")
            self.assertIn("Suites.md", text)

    def test_explicit_pins(self):
        folder = self.root / "AgentQA"
        (folder / "Tools").mkdir(parents=True)
        (folder / "AgentContext").mkdir()
        (folder / "AgentQA.uplugin").write_text('{"FileVersion":3}')
        pins = {}
        for name in ("agentqa.py", "encode.py", "qa_suite.py", "schemas.json"):
            rel = "Tools/" + name
            data = b'{}' if name.endswith(".json") else b'raise RuntimeError("never run on install")'
            (folder / rel).write_bytes(data)
            pins[rel] = hashlib.sha256(data).hexdigest()
        manifest = folder / "AgentContext/Install.json"
        manifest.write_text(json.dumps(dict(schema=1,plugin="AgentQA",files=pins)))
        preview = self.call("setup", self.project, "--plugin", manifest)
        self.assertEqual(preview.returncode, 0, preview.stderr + preview.stdout)
        self.assertFalse((self.project / "Plugins/AgentQA").exists())
        (folder / "Tools/agentqa.py").write_text("changed")
        self.assertNotEqual(self.call("setup", self.project, "--plugin", manifest).returncode, 0)
        pins["Tools/unrelated.py"] = hashlib.sha256(b"").hexdigest()
        (folder / "Tools/unrelated.py").write_bytes(b"")
        pins["Tools/agentqa.py"] = hashlib.sha256(b"changed").hexdigest()
        manifest.write_text(json.dumps(dict(schema=1,plugin="AgentQA",files=pins)))
        self.assertNotEqual(self.call("setup", self.project, "--plugin", manifest).returncode, 0)

    def test_optional_without_provider(self):
        setup = self.call("setup", self.project, "--entry", "--skills", "--apply")
        self.assertEqual(setup.returncode, 0, setup.stderr)
        report = self.call("qa","first-playable",installed=True)
        self.assertEqual(report.returncode,0,report.stderr)
        self.assertIn("unavailable",report.stdout.lower())
        self.assertFalse((self.project / "Plugins").exists())
        self.assertNotEqual(self.call("qa","first-playable","--apply",installed=True).returncode,0)
        self.assertFalse((self.project / "Saved").exists())

    def test_stage_ownership_across_guides(self):
        build = (SHARED / "Skills/unreal-qa/references/build.md").read_text(encoding="utf8")
        self.assertNotIn("instead of repeating the suite", build)
        self.assertIn("Suites.md", build)
        self.assertIn("Suites.md", (SHARED / "Modules/Unreal/README.md").read_text(encoding="utf8"))

    def test_helper_free_install_rejects_unreviewed_execution(self):
        setup = self.call("setup", self.project, "--entry", "--skills", "--apply")
        self.assertEqual(setup.returncode, 0, setup.stderr)
        plugin = self.project / "Plugins/AgentQA"
        (plugin / "Tools").mkdir(parents=True)
        (plugin / "AgentQA.uplugin").write_text('{"FileVersion":3,"VersionName":"1.1.0"}')
        (plugin / "Tools/agentqa.py").write_text('open("ran", "w").close()')
        (self.project / "QA").mkdir()
        (self.project / "QA/Paths.json").write_text("{}")
        for enabled in (False,True):
            descriptor = self.project / "App.uproject"
            data = json.loads(descriptor.read_bytes())
            data["Plugins"] = [dict(Name="AgentQA", Enabled=enabled)]
            descriptor.write_text(json.dumps(data))
            attempt = self.call("qa","first-playable","--apply",installed=True)
            self.assertNotEqual(attempt.returncode,0)
            self.assertFalse((self.project / "ran").exists())
