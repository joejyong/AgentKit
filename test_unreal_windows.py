"""Windows package checks for editor setup."""
import json
import re

import test_windows


class UnrealSetup(test_windows.WindowsSetup):
    test_agent_profiles_and_existing_instructions = None
    test_double_click = None
    test_conflict_and_archive_failures = None

    def test_unreal_selection_and_reinstall(self):
        descriptor = self.source / "Game.uproject"
        descriptor.write_text('{"FileVersion":3,"EngineAssociation":"5.9"}')
        self.assertIn("installed and verified", self.launch(answer="u\ny\n\n"))
        kit = self.source / "Agent Kit"
        self.assertTrue((kit / "Capabilities.json").exists())
        self.assertTrue((self.source / ".agents/skills/unreal-dev/SKILL.md").is_file())
        self.assertFalse((self.source / ".codex").exists())
        guide = self.source / "Plugins/Library/Docs/AgentContext/README.md"
        guide.parent.mkdir(parents=True)
        guide.write_text("Local operating notes.")
        (self.source / "Plugins/Library/Library.uplugin").write_text('{"EnabledByDefault":true}')
        settings = (kit / "Project.json").read_bytes()
        old = (kit / "Capabilities.json").read_bytes()
        self.assertIn("Capabilities.json", self.launch("--preview"))
        self.assertEqual((kit / "Capabilities.json").read_bytes(), old)
        self.assertIn("installed and verified", self.launch("--apply"))
        self.assertIn("plugin:Library", (kit / "Capabilities.json").read_text())
        self.assertEqual((kit / "Project.json").read_bytes(), settings)
        self.assertIn("Applied 0 Kit file(s)", self.launch("--apply"))
        self.launch("--unreal off --apply")
        self.assertFalse((kit / "Capabilities.json").exists())
        self.assertFalse((self.source / ".agents/skills/unreal-dev/SKILL.md").exists())
        self.assertTrue(guide.is_file())
        self.assertIn("Applied 0 Kit file(s)", self.launch("--apply"))

    def test_project_creation_with_bundled_installer(self):
        engine = self.root / "Engine"
        directory = engine / "Build"
        directory.mkdir(parents=True)
        (directory / "Build.version").write_text('{"MajorVersion":5,"MinorVersion":9}')
        for rel in ("ModelContextProtocol/ModelContextProtocol", "Toolsets/AllToolsets/AllToolsets"):
            descriptor = engine / "Plugins/Experimental" / (rel + ".uplugin")
            descriptor.parent.mkdir(parents=True)
            descriptor.write_text('{"EnabledByDefault":true}')
        args = f'--create Blank --engine "{engine}" --skills'
        self.launch(args + " --preview")
        self.assertEqual(len(list(self.source.iterdir())), 2)
        self.assertFalse((self.root / "state").exists())
        self.assertIn("installed and verified", self.launch(args + " --apply"))
        self.assertTrue((self.source / "Blank.uproject").is_file())
        self.assertTrue((self.source / ".codex/config.toml").exists())
        self.assertTrue((self.source / "Agent Kit/Capabilities.json").is_file())
        self.assertIn("Applied 0 Kit file(s)", self.launch(args + " --apply"))
        self.assertEqual((self.source / ".codex/config.toml").read_text().count("mcp_servers."), 1)

    def test_detect_multiple_launcher_engines_before_creating_a_project(self):
        home = self.root / "Local records"
        file = home / "com.epicgames.eglv2/installations.jsonl"
        file.parent.mkdir(parents=True)
        folders = [self.root / "UE 5.9 A", self.root / "UE 5.9 B"]
        rows = [{"version": 1}]
        for i, root in enumerate(folders):
            engine = root / "Engine"
            (engine / "Build").mkdir(parents=True)
            (engine / "Build/Build.version").write_text('{"MajorVersion":5,"MinorVersion":9}')
            for rel in ("ModelContextProtocol/ModelContextProtocol", "Toolsets/AllToolsets/AllToolsets"):
                plugin = engine / "Plugins/Experimental" / (rel + ".uplugin")
                plugin.parent.mkdir(parents=True)
                plugin.write_text('{"EnabledByDefault":true}')
            rows.append(dict(installationId=str(i), complete=True, namespace="ue", artifactId="UE_5.9",
                             dir=str(root)))
        file.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
        env = {"LOCALAPPDATA": str(home), "PROGRAMDATA": str(self.root / "Machine records")}
        args = f'--target "{self.target}" --create Blank'
        message = self.launch(args + " --apply", success=False, **env)
        self.assertIn("Multiple usable Unreal Engine 5.9", message)
        self.assertIn("--engine", message)
        self.assertEqual(list(self.target.iterdir()), [])
        self.assertFalse((self.root / "state").exists())
        chosen = str((folders[1] / "Engine").resolve(strict=True))
        match = re.search(r"(?m)^\s*(\d+)\. " + re.escape(chosen), message)
        self.assertIsNotNone(match, message)
        self.assertIn("Cancelled", self.launch(args, answer="\n", **env))
        self.assertEqual(list(self.target.iterdir()), [])
        output = self.launch(args, answer=match[1] + "\ny\n", **env)
        self.assertIn(f"Unreal Engine 5.9 | {chosen}", output)
        self.assertIn("installed and verified", output)
        self.assertIn("Preview only. 0 file(s)", self.launch(
            args + f' --engine "{chosen}" --preview', **env
        ))
        self.assertEqual((self.target / ".codex/config.toml").read_text().count("mcp_servers."), 1)
