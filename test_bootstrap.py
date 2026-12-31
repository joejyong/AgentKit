"""Exercise the optional Unreal setup in disposable folders, without running an editor."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent / "Shared"
sys.path.insert(0, str(HERE / "Modules/Unreal"))
import bootstrap as setup


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return path


def snapshot(path):
    return {p.relative_to(path): p.read_bytes() if p.is_file() else None for p in path.rglob("*")}


class Bootstrap(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="Kit Unreal & tests ")
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.target = self.base / "New project"
        self.target.mkdir()
        self.engine = self.base / "UE/Engine"
        self.registry = self.base / "local state/unreal-ports.json"
        env = patch.dict(os.environ, {"AGENT_KIT_STATE_DIR": str(self.registry.parent)})
        env.start()
        self.addCleanup(env.stop)
        put(self.engine / "Build/Build.version", {"MajorVersion": 5, "MinorVersion": 9})
        for key, folder in setup.PLUGINS.items():
            put(self.engine / f"Plugins/Experimental/{folder}/{key}.uplugin", {"EnabledByDefault": True})
        self.options = ["--engine", str(self.engine.parent), "--create", "Sample"]
        self.descriptor = self.target / "Sample.uproject"
        self.client = self.target / setup.CLIENT
        self.settings = self.target / setup.SETTINGS
        self.plugin = self.base / "Local add-on"
        self.source = put(self.plugin / "Extension.uplugin",
                          {"FileVersion": 3, "Modules": [{"Name": "Extension"}]})
        put(self.plugin / "Source/Extension/Extension.Build.cs", b"// approved source\n")

    def invoke(self, *extra, write=False, target=None, options=None):
        args = [str(target or self.target), *(self.options if options is None else options), *map(str, extra)]
        with contextlib.redirect_stdout(io.StringIO()) as output:
            setup.run(HERE, args + (["--apply"] if write else []))
        return output.getvalue()

    def existing(self):
        self.options = ["--engine", str(self.engine)]
        put(self.descriptor, {"FileVersion": 3, "EngineAssociation": "5.9"})

    def preview(self, *extra):
        with contextlib.redirect_stdout(io.StringIO()):
            return setup.preview_plan(self.target, [*self.options, *map(str, extra)])

    def refused(self, *extra, message=None):
        before = snapshot(self.base)
        with self.assertRaises((ValueError, OSError)) as error:
            self.invoke(*extra, write=True)
        if message:
            self.assertIn(message, str(error.exception))
        self.assertEqual(before, snapshot(self.base))

    def test_blank_and_repeat(self):
        before = snapshot(self.base)
        plan = self.preview()
        self.assertTrue(plan.fresh)
        self.assertEqual(plan.descriptor, self.descriptor)
        self.assertIn("Preview only", self.invoke())
        self.assertEqual(before, snapshot(self.base))
        setup.execute(self.target, self.options, plan)
        self.assertTrue((self.target / "Content").is_dir())
        for path, data in plan.files.items():
            self.assertEqual(data, path.read_bytes())
        project = json.loads(self.descriptor.read_bytes())
        self.assertEqual(project["Modules"][0]["Name"], "Sample")
        self.assertEqual({p["Name"] for p in project["Plugins"]}, set(setup.PLUGINS))
        self.assertTrue(all(p["TargetAllowList"] == ["Editor"] for p in project["Plugins"]))
        self.assertIn("+IniSectionDenylist=HTTPServer.Listeners", (self.target / "Config/DefaultGame.ini").read_text())
        target = (self.target / "Source/Sample.Target.cs").read_text()
        self.assertIn("TargetType.Game", target)
        self.assertIn("UnrealTargetConfiguration.Shipping", target)
        self.assertIn("UnrealTargetConfiguration.Test", target)
        rules = (self.target / "Config/DefaultPakFileRules.ini").read_text()
        self.assertIn('Targets="Shipping,Test"', rules)
        for plugin in ("ToolsetRegistry", "ModelContextProtocol", "AllToolsets"):
            self.assertIn(plugin, target)
            self.assertIn(plugin, rules)
            self.assertNotIn(plugin, (self.target / "Source/SampleEditor.Target.cs").read_text())
        self.assertIn("TargetType.Editor", (self.target / "Source/SampleEditor.Target.cs").read_text())
        self.assertIn("IMPLEMENT_PRIMARY_GAME_MODULE", (self.target / "Source/Sample/Sample.cpp").read_text())
        self.assertIn(f"ServerPortNumber={plan.port}", self.settings.read_text())
        self.assertIn(f"Port={plan.port},BindAddress=127.0.0.1", (self.target / "Config/DefaultEngine.ini").read_text())
        self.assertIn(setup.endpoint(plan.port), self.client.read_text())
        self.assertNotIn(str(self.target), self.registry.read_text())
        put(self.target / "Source/Sample/Sample.cpp", b"// owner edit\n")
        installed = snapshot(self.base)
        self.assertEqual(self.preview().files, {})
        self.assertIn("Applied 0", self.invoke(write=True))
        self.assertEqual(snapshot(self.base), installed)

    def test_kit_before_unreal(self):
        for name in ("Agent Kit/Project.json", ".git/HEAD", ".p4ignore", "p4ignore", ".gitignore", "AGENTS.md",
                     ".agents/skills/check/SKILL.md", "Install Agent Kit.cmd", "Agent-Kit-2.0.0.zip"):
            put(self.target / name, b"local")
        prior = snapshot(self.target)
        self.invoke(write=True)
        self.assertEqual(prior, {p: snapshot(self.target)[p] for p in prior})

    @unittest.skipIf(setup.tomllib is None, "General TOML merge requires Python 3.11+")
    def test_existing_bytes_preserved(self):
        self.existing()
        descriptor = (b'\xef\xbb\xbf{\r\n "FileVersion":3, "Description":"a [ Plugins ]",\r\n'
                      b' "Plugins": [ {"Name":"Other", "Enabled":false} ], "More": [1,2] }\r\n')
        put(self.descriptor, descriptor)
        put(self.client, b'# keep\r\n[mcp_servers.other]\r\ncommand = "local"\r\n')
        put(self.settings, f"[{setup.MCP}]\r\nInstructions=Keep this\r\n[Other]\r\nCustom=1\r\n".encode())
        put(self.target / "Config/DefaultEngine.ini", b"[Existing]\r\nKey=Value\r\n")
        self.invoke(write=True)
        self.assertIn(b'"Plugins": [ {"Name":"Other", "Enabled":false},', self.descriptor.read_bytes())
        self.assertTrue(self.descriptor.read_bytes().startswith(descriptor[:64]))
        self.assertTrue(self.descriptor.read_bytes().endswith(b', "More": [1,2] }\r\n'))
        self.assertTrue(self.client.read_bytes().startswith(b'# keep\r\n[mcp_servers.other]\r\ncommand = "local"\r\n'))
        self.assertIn(b"Instructions=Keep this\r\n", self.settings.read_bytes())
        self.assertTrue(self.settings.read_bytes().endswith(b"[Other]\r\nCustom=1\r\n"))
        self.assertFalse((self.target / "Source").exists())
        self.assertEqual(self.preview().files, {})

    @unittest.skipIf(setup.tomllib is None, "General TOML merge requires Python 3.11+")
    def test_existing_matching_endpoint(self):
        self.existing()
        port = self.preview().port
        keep = (f"[mcp_servers.'unreal-mcp']\nurl = '{setup.endpoint(port)}'\n"
                "enabled = true\nstartup_timeout_sec = 9\n").encode()
        put(self.client, keep)
        put(self.settings, f"[{setup.MCP}]\nServerPortNumber={port}\n".encode())
        self.invoke(write=True)
        self.assertEqual(self.client.read_bytes(), keep)
        self.assertIn("bAutoStartServer=True", self.settings.read_text())
        self.assertEqual(self.preview().port, port)

    def test_toml_conflicts(self):
        for raw in (b'[mcp_servers.unreal-mcp]\nurl = "http://localhost:9001/mcp"\n',
                    b'[mcp_servers."unreal-mcp"]\ncommand = "other"\n',
                    b'[mcp_servers.unreal-mcp]\nenabled = false\nurl = "http://127.0.0.1:8123/mcp"\n',
                    b'mcp_servers = { other = { command = "local" } }\n',
                    b"invalid ["):
            with self.subTest(raw=raw):
                put(self.client, raw)
                self.refused()

    def test_python_310_fallback(self):
        with patch.object(setup, "tomllib", None):
            put(self.client, b"unknown = 1\n")
            self.refused(message="3.11")
            put(self.client, b"")
            self.invoke(write=True)
            self.assertEqual(self.preview().files, {})


    def test_reject_unsafe_targets_and_names(self):
        for name in ("../../other", "NUL", "10test", "Two words", "a" * 21, "Engine", "class", "int", "new"):
            with self.subTest(name=name):
                self.options[-1] = name
                self.refused()
        self.options[-1] = "Sample"
        put(self.target / "already here.txt", b"keep")
        self.refused(message="empty")

    def test_engine_and_project_validation(self):
        put(self.engine / "Build/Build.version", {"MajorVersion": 5, "MinorVersion": 8})
        self.refused(message="5.9")
        put(self.engine / "Build/Build.version", {"MajorVersion": 5, "MinorVersion": 9})
        path = self.engine / "Plugins/Experimental/Toolsets/AllToolsets/AllToolsets.uplugin"
        put(path, {"EnabledByDefault": False})
        self.refused(message="AllToolsets")
        path.unlink()
        self.refused(message="AllToolsets")
        put(path, {"EnabledByDefault": True})
        self.existing()
        put(self.descriptor, {"FileVersion": 3, "EngineAssociation": "5.8"})
        self.refused(message="5.9")
        put(self.descriptor, b"")
        self.refused(message="Empty")
        put(self.descriptor, {"FileVersion": 3, "Plugins": []})
        put(self.target / "Other.uproject", {"FileVersion": 3})
        self.refused(message="single")
        self.refused("--project", "../Sample.uproject")
        self.invoke("--project", "Sample.uproject", write=True)
        self.assertEqual(len(json.loads(self.descriptor.read_bytes())["Plugins"]), 2)

    def test_disabled_duplicate_or_wrong_targets(self):
        self.existing()
        for plugins in ([{"Name": "ModelContextProtocol", "Enabled": False}],
                        [{"Name": "ModelContextProtocol", "Enabled": True}],
                        [{"Name": "AllToolsets", "Enabled": True}],
                        [{"Name": "AllToolsets", "Enabled": True, "TargetAllowList": ["Game"]}],
                        [{"Name": "AllToolsets", "Enabled": True, "TargetAllowList": ["Editor"],
                          "PlatformAllowList": ["Android"]}],
                        [{"Name": "ModelContextProtocol", "Enabled": True, "TargetAllowList": ["Editor"],
                          "TargetConfigurationDenyList": ["Development"]}],
                        [{"Name": "Other"}, {"Name": "other"}],
                        [{"Name": "Extension", "Enabled": False}]):
            with self.subTest(plugins=plugins):
                put(self.descriptor, {"FileVersion": 3, "Plugins": plugins})
                self.refused("--plugin", self.plugin)

    def test_legacy_editor_filters(self):
        self.existing()
        entries = [{"Name": name, "Enabled": True, "WhitelistTargets": ["Editor"]} for name in setup.PLUGINS]
        put(self.descriptor, {"FileVersion": 3, "Plugins": entries})
        before = self.descriptor.read_bytes()
        self.invoke(write=True)
        self.assertEqual(self.descriptor.read_bytes(), before)

    def test_ini_conflicts_and_saved_overrides(self):
        self.existing()
        for setting in ("bAutoStartServer=False", "ServerUrlPath=/other", "bAutoStartServerExternallyManaged=True",
                        "+AdditionalAllowedOrigins=http://example.invalid", "ServerPortNumber=0", "ServerPortNumber=8_123",
                        "ServerPortNumber=8300\nServerPortNumber=8300"):
            with self.subTest(setting=setting):
                put(self.settings, f"[{setup.MCP}]\n{setting}\n".encode())
                self.refused()
        put(self.settings, f"[{setup.MCP}]\nServerPortNumber=8600\n".encode())
        self.refused("--port", 8601, message="Port conflict")
        platform = "Windows" if os.name == "nt" else "Mac" if sys.platform == "darwin" else "Linux"
        saved = self.target / f"Saved/Config/{platform}Editor"
        put(saved / "EditorPerProjectUserSettings.ini", f"[{setup.MCP}]\nServerPortNumber=8601\n".encode())
        self.refused(message="Port conflict")

    def test_legacy_ini_and_listener_override(self):
        self.existing()
        put(self.settings, b"[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]\n")
        self.refused(message="Legacy")
        self.settings.unlink()
        port = self.preview().port
        ini = f"[HTTPServer.Listeners]\n+ListenerOverrides=(Port={port},BindAddress=any)\n".encode()
        defaults = put(self.engine / "Config/BaseEngine.ini", ini)
        self.refused("--port", port, message="listener")
        defaults.unlink()
        put(self.target / "Config/DefaultEngine.ini", ini)
        self.refused("--port", port, message="listener")

    def test_plugin_identity(self):
        self.existing()
        shadow = put(self.target / "Plugins/Sub/AllToolsets/AllToolsets.uplugin", {"FileVersion": 3})
        self.refused(message="shadows")
        shadow.unlink()
        nested = put(self.target / "Plugins/Sub/Extension/Extension.uplugin", {"FileVersion": 3})
        self.refused("--plugin", self.plugin, message="Duplicate installed")
        self.invoke("--plugin", nested, write=True)
        self.assertFalse((self.target / "Plugins/Extension").exists())
        self.assertIn({"Name": "Extension", "Enabled": True}, json.loads(self.descriptor.read_bytes())["Plugins"])

    def test_plugin_selection_and_caches(self):
        for rel in ("Source/Extension/Private/Code.cpp", "Content/Item.uasset", "Config/DefaultEngine.ini",
                    "Shaders/Test.usf", "Resources/Icon.png"):
            put(self.plugin / rel, b"data")
        for rel in ("Saved/Test.log", "Source/Intermediate/Build.dll", "Binaries/Test.dll", ".git/config",
                    ".env", "Other/Private.txt", "Source/Extension/.env", "Source/Extension/__pycache__/x.pyc"):
            put(self.plugin / rel, b"excluded")
        self.assertFalse(any(p.suffix == ".uplugin" for p in self.preview().files))
        self.refused("--plugin", self.source, "--plugin", self.plugin, message="Duplicate")
        self.invoke("--plugin", self.source, write=True)
        installed = self.target / "Plugins/Extension"
        self.assertTrue((installed / "Source/Extension/Private/Code.cpp").exists())
        self.assertTrue((installed / "Content/Item.uasset").exists())
        self.assertNotIn(b"excluded", snapshot(installed).values())
        self.assertIn({"Name": "Extension", "Enabled": True}, json.loads(self.descriptor.read_bytes())["Plugins"])
        self.assertEqual(self.preview("--plugin", self.plugin).files, {})
        put(installed / "Source/Extension/Private/Code.cpp", b"keep my edit")
        self.refused("--plugin", self.plugin, message="differs")

    def test_grouped_plugin_preview(self):
        other = put(self.base / "Another plugin/Other.uplugin", {"FileVersion": 3})
        extra = put(self.plugin / "Source/Extension/Private/Code.cpp", b"initial")
        args = ["--plugin", self.plugin, "--plugin", other]
        plan = self.preview(*args)
        first = self.invoke(*args)
        self.assertEqual(self.invoke(*args), first)
        self.assertEqual(first.count("ADD Plugins/"), 2)
        self.assertIn("ADD Plugins/Other/Other.uplugin | 1 file |", first)
        self.assertNotIn("Code.cpp", first)
        self.assertIn("ADD Sample.uproject", first)
        self.assertIn("ADD " + str(Path(setup.CLIENT)), first)
        expected = hashlib.sha256()
        for path in sorted(self.plugin.rglob("*"), key=lambda p: p.as_posix()):
            if path.is_file():
                rel = "Plugins/Extension/" + path.relative_to(self.plugin).as_posix()
                expected.update(rel.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
        self.assertIn(f"ADD Plugins/Extension/Extension.uplugin | 3 files | SHA-256 {expected.hexdigest()}", first)
        self.assertIn(self.target / "Config/DefaultPakFileRules.ini", plan.files)
        base = self.preview()
        self.assertEqual(set(plan.files) - set(base.files), {
            self.target / "Plugins/Other/Other.uplugin",
            *(self.target / "Plugins/Extension" / f.relative_to(self.plugin)
              for f in self.plugin.rglob("*") if f.is_file()),
        })
        self.assertTrue(set(base.files).issubset(plan.files))
        extra.write_bytes(b"revised")
        self.assertNotIn(expected.hexdigest(), self.invoke(*args))

    def test_vendor_api_header(self):
        folder = "Source/ThirdParty/Library/include"
        put(self.plugin / folder / "password_callback.hpp", b"// public callback interface")
        self.assertIn(self.target / "Plugins/Extension" / folder / "password_callback.hpp",
                      self.preview("--plugin", self.plugin).files)
        for name in ("password_callback.json", "password.hpp", "token.key", "secrets/password_callback.hpp"):
            with self.subTest(name=name):
                path = put(self.plugin / folder / name, b"private")
                self.refused("--plugin", self.plugin, message="Unexpected file")
                path.unlink()

    def test_plugin_documents(self):
        manifest = {
            "schema": 1, "guides": ["Docs/AgentContext/README.md"], "inputs": ["Schemas/World.json"],
            "toolsets": [{"name": "World", "target": "editor", "tools": ["World"], "guides": ["Docs/Tools.md"]}],
        }
        paths = ["Docs/AgentContext/README.md", "Schemas/World.json", "Docs/Tools.md", "README.md",
                 "AGENTS.md", "Tools/MCP/README.md"]
        for rel in paths:
            put(self.plugin / rel, b"public documentation")
        put(self.plugin / "Docs/Personal.md", b"private")
        put(self.plugin / "Docs/AgentContext/Capabilities.json", manifest)
        self.invoke("--plugin", self.plugin, write=True)
        target = self.target / "Plugins/Extension"
        self.assertEqual(json.loads((target / "Docs/AgentContext/Capabilities.json").read_bytes()), manifest)
        self.assertTrue(all((target / rel).read_bytes() == b"public documentation" for rel in paths))
        self.assertFalse((target / "Docs/Personal.md").exists())

    def test_plugin_unsafe_or_missing_files(self):
        manifest = self.plugin / "Docs/AgentContext/Capabilities.json"
        for path in ("../outside.json", "Schemas/Missing.json", "Binaries/private.txt", ".env", "Secrets/token.json"):
            with self.subTest(path=path):
                put(manifest, {"schema": 1, "inputs": [path]})
                if path != "Schemas/Missing.json":
                    put(self.plugin / path, b"must not copy")
                self.refused("--plugin", self.plugin)
        manifest.unlink()
        put(self.plugin / "Source/Extension/key.pem", b"private")
        self.refused("--plugin", self.plugin)
        (self.plugin / "Source/Extension/key.pem").unlink()
        (self.plugin / "Source/Extension/Extension.Build.cs").unlink()
        self.refused("--plugin", self.plugin, message="Binary-only")

    def test_hard_link(self):
        os.link(self.source, self.plugin / "Content.uplugin.bak")
        self.refused("--plugin", self.plugin, message="unlinked")

    def pins(self, extras):
        files = {}
        for name in extras:
            data = b"mock bytes only " + name.encode()
            put(self.plugin / name, data)
            files[name] = hashlib.sha256(data).hexdigest()
        return put(self.plugin / setup.INSTALL, {"schema": 1, "plugin": "Extension", "files": files})

    def test_explicit_approved_extras(self):
        extras = ["Source/ThirdParty/Library/Library.dll", "Tools/MCP/Program.cs", "Tools/MCP/Service.csproj",
                  "Source/ThirdParty/VendorSDK/1.0.4/bin/Win64/Loader.dll", "ThirdPartyNotices/Widget/Version.json",
                  "Tools/MCP/Publish-Host.ps1", "Tools/MCP/Guide.md", "Documentation/Diagram.png",
                  "Docs/Guide.png", "ThirdPartyNotices/Version.json", "ThirdPartyNotices/License.txt", "NOTICE"]
        manifest = self.pins(extras)
        put(self.plugin / "Tools/MCP/NotSelected.ps1", b"excluded")
        put(self.plugin / "Docs/AgentContext/Capabilities.json", {"schema": 1, "inputs": extras})
        self.refused("--plugin", self.plugin)
        self.refused("--plugin", self.source)
        plan = self.preview("--plugin", manifest)
        self.assertEqual(snapshot(self.target), {})
        setup.execute(self.target, [*self.options, "--plugin", str(manifest)], plan)
        destination = self.target / "Plugins/Extension"
        for rel in (*extras, setup.INSTALL):
            self.assertEqual((destination / rel).read_bytes(), (self.plugin / rel).read_bytes())
        self.assertFalse((destination / "Tools/MCP/NotSelected.ps1").exists())
        self.assertEqual(self.preview("--plugin", manifest).files, {})
        put(destination / extras[1], b"my edit")
        self.refused("--plugin", manifest, message="SHA-256")

    def test_extra_selection_never_implicit(self):
        self.pins(["Tools/MCP/Program.cs", "Tools/MCP/Service.csproj"])
        self.invoke("--plugin", self.plugin, write=True)
        self.assertFalse((self.target / "Plugins/Extension/Tools").exists())
        self.assertFalse((self.target / "Plugins/Extension" / setup.INSTALL).exists())

    def test_pin_mismatch_and_late_edits(self):
        rel = "Source/ThirdParty/Vendor/Library.dll"
        manifest = self.pins([rel])
        plan = self.preview("--plugin", manifest)
        put(self.plugin / rel, b"another version")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            setup.execute(self.target, [*self.options, "--plugin", str(manifest)], plan)
        self.assertFalse(self.registry.exists())
        self.assertEqual(snapshot(self.target), {})
        self.refused("--plugin", manifest, message="SHA-256")
        (self.plugin / rel).unlink()
        self.refused("--plugin", manifest, message="Missing file")

    def test_manifest_restrictions(self):
        manifest = self.plugin / setup.INSTALL
        for rel in ("../other.cs", "Tools/../../other.cs", "D:/Tools/Test.cs", "Tools/*", "Tools/.hidden/x.cs",
                    "Tools/MCP/local.settings.json", "Tools/MCP/secrets.txt", "Tools/MCP/bin/Code.cs",
                    "Source/ThirdParty/Library/Build/Test.dll", "Tools/Library.dll", "Source/Other/Test.dll",
                    "Source/ThirdParty/evil.exe", "Docs/Private/Notes.txt", "ThirdPartyNotices/other.json",
                    "Docs/AgentContext/Install.json", "Tools/MCP/obj/cache.cs", "Tools/private.ps1",
                    "Tools/credentials/README.md", "Tools/config.ps1", "Tools/MCP/upload.bat",
                    "Documentation/.git/config", "Tools/MCP/key.pem", "Tools/MCP/README.md:secret"):
            with self.subTest(rel=rel):
                put(manifest, {"schema": 1, "plugin": "Extension", "files": {rel: "0" * 64}})
                with self.assertRaisesRegex(ValueError, "(Unsafe path|Unsupported file) in selected plugin"):
                    self.preview("--plugin", manifest)
                self.assertEqual(snapshot(self.target), {})

    def test_manifest_identity_and_links(self):
        rel = "Tools/MCP/Program.cs"
        path = self.pins([rel])
        doc = json.loads(path.read_bytes())
        for update in ({"schema": True}, {"schema": 2}, {"plugin": "Different"}, {"extra": 1},
                       {"files": {}}, {"files": {rel: "A" * 64}},
                       {"files": {rel: "0" * 64, rel.upper(): "0" * 64}}):
            with self.subTest(update=update):
                put(path, {**doc, **update})
                self.refused("--plugin", path)
        put(path, doc)
        os.link(self.plugin / rel, self.base / "link.cs")
        self.refused("--plugin", path, message="unlinked")

    def test_ports(self):
        first = self.preview().port
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", first))
            self.assertNotEqual(self.preview().port, first)
            self.refused("--port", first, message="unavailable")
        for invalid in (-42, 0, 1023, 65536):
            self.refused("--port", invalid)
        self.invoke("--port", first, write=True)
        self.refused("--port", first + 1, message="conflict")
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", first))
            self.refused(message="unavailable")
        self.target = self.base / "Another project"
        self.target.mkdir()
        self.refused("--port", first, message="reserved")
        self.invoke(write=True)
        self.assertEqual(len(set(json.loads(self.registry.read_bytes()).values())), 2)


    def test_invalid_registry(self):
        for data in ({"bad": 9000}, {"a" * 64: 8888, "b" * 64: 8888}, {"c" * 64: True}, b"not json"):
            put(self.registry, data)
            self.refused()

    def test_stale_preview(self):
        args = [*self.options, "--plugin", str(self.source)]
        plan = self.preview("--plugin", self.source)
        put(self.plugin / "Source/Extension/Extension.Build.cs", b"// revision changed")
        with self.assertRaisesRegex(ValueError, "changed since preview"):
            setup.execute(self.target, args, plan)
        self.assertEqual(snapshot(self.target), {})
        self.assertFalse(self.registry.exists())
        self.existing()
        plan = self.preview()
        put(self.client, b"# local edit")
        with self.assertRaisesRegex(ValueError, "changed since preview"):
            setup.execute(self.target, self.options, plan)
        self.assertEqual(self.client.read_bytes(), b"# local edit")
        self.assertFalse(self.registry.exists())

    def test_read_only(self):
        self.existing()
        self.descriptor.chmod(0o444)
        try:
            self.refused(message="Read-only")
        finally:
            self.descriptor.chmod(0o600)

    def test_fresh_rollback(self):
        plan = self.preview("--plugin", self.plugin)

        def fail():
            self.assertTrue(self.registry.exists())
            self.assertTrue(self.descriptor.exists())
            with socket.socket() as contender, self.assertRaises(OSError):
                contender.bind(("127.0.0.1", plan.port))
            raise RuntimeError("Installation failed")

        with self.assertRaisesRegex(RuntimeError, "Installation failed"):
            setup.execute(self.target, [*self.options, "--plugin", str(self.plugin)], plan, fail)
        self.assertEqual(snapshot(self.target), {})
        self.assertFalse(self.registry.exists())

    @unittest.skipIf(setup.tomllib is None, "General TOML merge requires Python 3.11+")
    def test_restore_prior_files_and_registry(self):
        other = self.base / "Separate"
        other.mkdir()
        self.invoke(write=True, target=other)
        self.existing()
        put(self.settings, b"[Other]\r\nKey=Value\r\n")
        put(self.client, b"# earlier settings\r\n")
        before = snapshot(self.base)

        def fail():
            raise RuntimeError("Stop")

        with self.assertRaisesRegex(RuntimeError, "Stop"):
            setup.execute(self.target, self.options, self.preview(), fail)
        self.assertEqual(snapshot(self.base), before)

    def test_interrupted_write_and_external_edit(self):
        self.existing()
        put(self.settings, b"[Unrelated]\nKey=Value\n")
        initial = snapshot(self.target)
        original = setup.replace

        def fail(path, *args):
            if path == self.descriptor:
                raise OSError("Disk error")
            original(path, *args)

        with patch.object(setup, "replace", fail), self.assertRaisesRegex(OSError, "Disk error"):
            setup.execute(self.target, self.options, self.preview())
        self.assertEqual(snapshot(self.target), initial)
        self.assertFalse(self.registry.exists())

        def owner_edit():
            put(self.client, b"# concurrent edit")
            raise RuntimeError("Abort")

        with contextlib.redirect_stderr(io.StringIO()) as output, self.assertRaisesRegex(RuntimeError, "Abort"):
            setup.execute(self.target, self.options, self.preview(), owner_edit)
        self.assertIn("preserved a changed file", output.getvalue())
        self.assertEqual(self.client.read_bytes(), b"# concurrent edit")
        self.assertFalse(self.registry.exists())

    def test_concurrent_claims(self):
        targets = [self.base / str(i) for i in range(5)]
        for target in targets:
            target.mkdir()
        port = self.preview().port

        def launch(roots, options):
            processes = [subprocess.Popen(
                [sys.executable, "-B", str(HERE / "kit.py"), "unreal", str(target),
                 *self.options, *options, "--apply"], cwd=self.base, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for target in roots]
            output = [proc.communicate(timeout=30)[0] for proc in processes]
            self.assertFalse(any("Traceback" in line for line in output), output)
            return [proc.returncode for proc in processes], output

        codes, output = launch(targets[:2], ["--port", str(port)])
        self.assertEqual(sorted(codes), [0, 2], output)
        self.assertEqual(sum((t / "Sample.uproject").exists() for t in targets), 1)
        codes, output = launch(targets[2:], [])
        self.assertEqual(codes, [0, 0, 0], output)
        saved = json.loads(self.registry.read_bytes())
        self.assertEqual(len(saved), 4)
        self.assertEqual(len(set(saved.values())), 4)


    def test_plugin_agent_context(self):
        extra = "Source/ThirdParty/Example/Win64/Loader.dll"
        data = put(self.plugin / extra, b"fixture")
        relative = "AgentContext/Install.json"
        manifest = put(self.plugin / relative, {"schema": 1, "plugin": "Extension",
            "files": {extra: hashlib.sha256(data.read_bytes()).hexdigest()}})
        put(self.plugin / "AgentContext/UI.md", b"UI guide")
        put(self.plugin / "AgentContext/Capabilities.json", {"schema": 1, "guides": ["AgentContext/UI.md"]})
        self.refused("--plugin", self.plugin)
        self.assertIn("Install.json", self.invoke("--plugin", manifest))
        self.invoke("--plugin", manifest, write=True)
        for path in (extra, relative, "AgentContext/UI.md", "AgentContext/Capabilities.json"):
            self.assertEqual((self.target / "Plugins/Extension" / path).read_bytes(), (self.plugin / path).read_bytes())
        self.assertEqual(self.preview("--plugin", manifest).files, {})
        put(data, b"changed")
        self.refused("--plugin", manifest, message="SHA-256")

if __name__ == "__main__":
    unittest.main()
