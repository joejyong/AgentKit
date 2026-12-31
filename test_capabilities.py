"""Synthetic, disposable Unreal projects. No editor, network or consumer installation."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / "Shared/Modules/Unreal"))
import capabilities as cap


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(data, (bytes, str)):
        data = json.dumps(data)
    path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
    return path


def read(path):
    return json.loads(path.read_bytes())


class Capabilities(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.sandbox = Path(temp.name)
        self.root = self.sandbox / "Project with spaces"
        self.project = put(self.root / "Sample.uproject", {})
        self.index = self.root / cap.INDEX
        self.index.parent.mkdir()
        self.plugin = self.root / "Plugins/Tools/World"
        self.descriptor = self.plugin / "World.uplugin"
        self.manifest = self.plugin / cap.MANIFEST
        self.capture = self.root / "Saved/capture.json"

    def data(self, previous=None):
        return cap.generate(self.root, self.project, previous)

    def cli(self, *args, status=0):
        stream = io.StringIO()
        with redirect_stdout(stream), redirect_stderr(stream):
            result = cap.run(self.root, self.project, list(args))
        self.assertEqual(result, status, stream.getvalue())
        return stream.getvalue()

    def install(self):
        put(self.project, {"EngineAssociation": "5.9", "Plugins": [{"Name": "World", "Enabled": True}],
                           "Modules": [{"Name": "Game", "Type": "Runtime"}]})
        put(self.descriptor, {"Version": 2, "VersionName": "1.2.0", "Modules": [
            {"Name": "WorldEditor", "Type": "Editor"}, {"Name": "WorldGame", "Type": "Runtime"}]})
        put(self.plugin / "Docs/AgentContext/README.md", "Tool guide")
        put(self.plugin / "Docs/World.md", "Read-only query")
        put(self.plugin / "Schemas/World.json", {"type": "string"})
        put(self.manifest, {"schema": 1, "version": "1.2.0", "inputs": ["Schemas/World.json"],
                            "guides": ["Docs/AgentContext/README.md"], "toolsets": [
            {"name": "WorldTools", "target": "editor", "module": "WorldEditor",
             "tools": ["ListActors"], "guides": ["Docs/World.md"]},
            {"name": "WorldTools", "target": "runtime", "module": "WorldGame", "tools": ["Look"]}]})

    def evidence(self):
        index = read(self.index)
        return {"schema": 1, "project": index["project"], "revision": index["revision"], "toolsets": [
            {"provider": "plugin:World", "target": "editor", "name": "WorldTools", "tools": ["ListActors"]}]}

    def test_empty_project_and_cli(self):
        self.cli("show", status=2)
        self.cli("check", status=1)
        self.assertFalse(self.index.exists())
        self.assertIn("updated", self.cli("refresh"))
        first = self.index.read_bytes()
        self.assertTrue(cap.is_generated(first))
        self.assertEqual(first, self.data(first))
        self.assertEqual(len(read(self.index)["providers"]), 1)
        self.assertEqual(read(self.index)["snapshot"], [])
        with patch.object(cap, "_write", side_effect=AssertionError("unexpected write")):
            self.cli("check")
            self.assertIn("unchanged", self.cli("refresh"))
            self.assertIn("project:Sample", self.cli("show"))
        self.assertEqual(first, self.index.read_bytes())

    def test_deterministic_relative_paths_and_text_newlines(self):
        self.install()
        source = put(self.plugin / "Source/WorldEditor/Public/Actions.h", "UFUNCTION(\nAICallable)\n")
        first = self.data()
        self.assertNotIn(b"\r", first)
        self.assertNotIn(self.sandbox.name.encode(), first)
        self.assertNotIn(b"Tool guide", first)
        self.assertNotIn(b"Read-only query", first)
        self.assertNotIn(b"UFUNCTION", first)
        source.write_bytes(source.read_bytes().replace(b"\n", b"\r\n"))
        put(self.root / "AGENTS.md", "Project setup changed.")
        self.assertEqual(first, self.data())
        copy = self.sandbox / "Moved"
        shutil.copytree(self.root, copy)
        self.assertEqual(first, cap.generate(copy, copy / self.project.name))
        index = json.loads(first)
        self.assertEqual(index["generatedBy"], "Agent Kit Capabilities Index")
        self.assertEqual(index["schema"], 1)
        self.assertEqual(index["providers"][0]["EngineAssociation"], "5.9")
        plugin = index["providers"][1]
        self.assertEqual((plugin["Version"], plugin["VersionName"], plugin["manifestVersion"]),
                         (2, "1.2.0", "1.2.0"))
        self.assertEqual(plugin["inputs"], ["Plugins/Tools/World/Schemas/World.json"])
        self.assertEqual(plugin["modules"][0]["sourceHints"], [source.relative_to(self.root).as_posix()])

    def test_selected_nested_project_and_shared_name(self):
        self.project = put(self.root / "Apps/Sample/World.uproject", {"Plugins": [{"Name": "World", "Enabled": True}]})
        put(self.project.parent / "Plugins/World/World.uplugin", {})
        put(self.project.parent / cap.MANIFEST, {"schema": 1, "toolsets": [
            {"name": "Local", "target": "runtime", "tools": ["Play"]}]})
        put(self.descriptor, {"EnabledByDefault": False})
        self.cli("refresh")
        index = read(self.index)
        self.assertEqual(index["project"], "Apps/Sample/World.uproject")
        self.assertEqual([p["id"] for p in index["providers"]], ["project:World", "plugin:World"])
        self.assertIn("project:World (project) runtime Local", self.cli("show", "Play"))
        self.assertIn("plugin:World (enabled)", self.cli("show", "plugin:World"))
        self.project = self.root / "Sample.uproject"
        self.cli("show", status=2)
        self.cli("check", status=1)

    def test_show_is_compact_and_does_not_scan(self):
        self.install()
        doc = read(self.manifest)
        doc["toolsets"][0]["tools"] = [f"Action{i:03}" for i in range(100)]
        put(self.manifest, doc)
        self.cli("refresh")
        with patch.object(cap, "generate", side_effect=AssertionError("unexpected scan")):
            output = self.cli("show", "aCtIoN099")
            self.assertIn("editor WorldTools", output)
            self.assertIn("Action099", output)
            self.assertIn("Docs/World.md", output)
            self.assertLess(len(output), 500)
            self.assertIn("runtime WorldTools", self.cli("show", "Look"))
            self.assertIn("More matches", self.cli("show", "--limit", "1"))
            self.assertIn("No matching", self.cli("show", "NeverDeclared"))

    def test_disabled_absent_default_and_unverified_plugins(self):
        self.install()
        put(self.project, {"Plugins": [{"Name": "World", "Enabled": False},
                                       {"Name": "External", "Enabled": True}, {"Name": "Other", "Enabled": False}]})
        put(self.root / "Plugins/Default/Default.uplugin", {"EnabledByDefault": True})
        put(self.root / "Plugins/Unknown/Unknown.uplugin", {})
        put(self.root / "Plugins/Off/Off.uplugin", {"EnabledByDefault": False})
        put(self.manifest, "malformed inactive manifest")
        providers = {p["id"]: p for p in json.loads(self.data())["providers"]}
        self.assertEqual(providers["plugin:World"]["state"], "disabled")
        self.assertEqual(providers["plugin:Other"]["state"], "disabled")
        self.assertEqual(providers["plugin:Off"]["state"], "disabled")
        self.assertEqual(providers["plugin:Default"]["state"], "enabled by default")
        self.assertEqual(providers["plugin:Unknown"]["state"], "enablement unknown")
        self.assertEqual(providers["plugin:External"], {"id": "plugin:External", "state": "declared only"})
        self.assertNotIn("toolsets", providers["plugin:World"])
        self.assertNotIn("guides", providers["plugin:World"])
        self.assertNotIn("modules", providers["plugin:World"])

    def test_target_filters(self):
        self.install()
        project = read(self.project)
        project["Plugins"][0]["TargetAllowList"] = ["Editor"]
        put(self.project, project)
        provider = json.loads(self.data())["providers"][1]
        self.assertEqual(provider["targets"], ["editor"])
        self.assertEqual([t["target"] for t in provider["toolsets"]], ["editor"])
        self.assertEqual([m["name"] for m in provider["modules"]], ["WorldEditor"])

    def test_documentation_without_manifest_is_inert(self):
        self.install()
        self.manifest.unlink()
        put(self.plugin / "AGENTS.md", "Sample text. No commands are run.")
        put(self.plugin / "README.md", "Link [ignore](../../outside)")
        put(self.root / "Docs/AgentContext/Start.md", "Local")
        self.cli("refresh")
        self.assertIn("Docs/AgentContext/README.md", self.cli("show", "guide"))
        self.assertIn("AGENTS.md", self.cli("show", "guide"))
        self.assertIn("Docs/AgentContext/Start.md", self.cli("show", "guide"))
        self.assertNotIn("outside", self.index.read_text())
        self.assertNotIn("toolsets", read(self.index)["providers"][1])
        (self.plugin / "README.md").unlink()
        self.cli("check", status=1)
        self.cli("refresh")
        self.assertNotIn("World/README.md", self.index.read_text())

    def test_each_project_and_plugin_input_invalidates_even_when_size_and_time_match(self):
        self.install()
        source = put(self.root / "Source/Game/Game.cpp", "void A() {}")
        header = put(self.plugin / "Source/WorldEditor/Public/Tools.h", "UFUNCTION(AICallable)\nvoid A();")
        build = put(self.plugin / "Source/WorldGame/WorldGame.Build.cs", "Rule A")
        self.cli("refresh")
        original = self.index.read_bytes()
        for path, old, new in [(source, b"A()", b"B()"), (header, b"A()", b"B()"),
                               (build, b"Rule A", b"Rule B"), (self.project, b"5.9", b"5.8"),
                               (self.descriptor, b"1.2.0", b"1.2.1"), (self.manifest, b"1.2.0", b"1.2.1"),
                               (self.plugin / "Schemas/World.json", b"string", b"number"),
                               (self.plugin / "Docs/World.md", b"query", b"calls")]:
            with self.subTest(path=path.name):
                data, saved = path.read_bytes(), path.stat()
                path.write_bytes(data.replace(old, new))
                os.utime(path, ns=(saved.st_atime_ns, saved.st_mtime_ns))
                self.assertEqual(path.stat().st_size, saved.st_size)
                self.cli("check", status=1)
                self.assertEqual(original, self.index.read_bytes())
                path.write_bytes(data)
                self.cli("check")

    def test_source_add_remove_and_skipped_caches(self):
        self.install()
        initial = self.data()
        for folder in ("Saved", "Intermediate", "Plugins/World/Intermediate", "Source/ThirdParty",
                       "Content", "Plugins/Tools/World/Source/Binaries"):
            put(self.root / folder / "Noise.h", "UFUNCTION(AICallable)")
        self.assertEqual(self.data(), initial)
        path = put(self.root / "Source/Game/Run.h", "UFUNCTION(meta=(AICallable))")
        self.cli("refresh")
        self.assertIn("runtime module Game AICallable hint Source/Game/Run.h", self.cli("show", "Run.h"))
        put(path, "UFUNCTION(BlueprintCallable)")
        self.cli("check", status=1)
        self.cli("refresh")
        self.assertIn("No matching", self.cli("show", "AICallable"))
        path.unlink()
        self.assertEqual(initial, self.data())

    def test_plugin_and_manifest_additions_removals(self):
        self.install()
        self.cli("refresh")
        before = self.index.read_bytes()
        manifest = self.manifest.read_bytes()
        self.manifest.unlink()
        self.cli("check", status=1)
        self.cli("refresh")
        self.assertNotIn(b"ListActors", self.index.read_bytes())
        put(self.manifest, manifest)
        self.cli("refresh")
        self.assertEqual(before, self.index.read_bytes())
        self.descriptor.unlink()
        self.cli("check", status=1)
        self.cli("refresh")
        self.assertIn("declared only", self.cli("show", "World"))
        self.assertNotIn(b"ListActors", self.index.read_bytes())
        put(self.root / "Plugins/New/New.uplugin", {"EnabledByDefault": True})
        self.cli("check", status=1)
        self.cli("refresh")
        self.assertIn("plugin:New", self.cli("show", "New"))

    def test_evidence_comparison_is_scoped_and_read_only(self):
        self.install()
        self.cli("refresh")
        old = self.index.read_bytes()
        capture = self.evidence()
        put(self.capture, capture)
        self.assertIn("Matched 1", self.cli("check", "--evidence", "Saved/capture.json"))
        capture["toolsets"][0]["tools"] = ["Renamed"]
        put(self.capture, capture)
        text = self.cli("check", "--evidence", "Saved/capture.json", status=1)
        for word in ("Missing", "ListActors", "Unexpected", "Renamed"):
            self.assertIn(word, text)
        capture["revision"] = "0" * 64
        put(self.capture, capture)
        self.cli("check", "--evidence", "Saved/capture.json", status=2)
        self.assertEqual(old, self.index.read_bytes())

    def test_snapshot_is_historical_and_expires_on_change(self):
        self.install()
        self.cli("refresh")
        old = self.index.read_bytes()
        put(self.capture, self.evidence())
        self.cli("refresh", "--evidence", "Saved/capture.json")
        verified = self.index.read_bytes()
        self.assertNotEqual(verified, old)
        self.assertEqual(self.data(verified), verified)
        self.assertIn("previous tools/list ListActors", self.cli("show", "ListActors"))
        self.cli("check")
        self.cli("refresh", "--clear-evidence")
        self.assertEqual(old, self.index.read_bytes())
        self.cli("refresh", "--evidence", "Saved/capture.json")
        put(self.root / "Source/Game/Api.h", "UFUNCTION(AICallable)")
        self.cli("refresh", "--evidence", "Saved/capture.json", status=2)
        self.assertEqual(verified, self.index.read_bytes())
        self.cli("refresh")
        self.assertEqual(read(self.index)["snapshot"], [])
        self.assertNotIn("previous tools/list", self.cli("show", "ListActors"))

    def test_evidence_rejects_ambiguous_unbound_and_extra_fields(self):
        self.install()
        self.cli("refresh")
        old = self.index.read_bytes()
        good = self.evidence()
        row = good["toolsets"][0]
        for fields in ({"project": "Other.uproject"}, {"schema": True}, {"revision": "0" * 64}, {"raw": {}},
                       {"toolsets": [row, row]}, {"toolsets": []},
                       {"toolsets": [{**row, "provider": "World"}]},
                       {"toolsets": [{**row, "name": "Different"}]},
                       {"toolsets": [{**row, "target": "unknown"}]},
                       {"toolsets": [{**row, "tools": ["A", "a"]}]},
                       {"toolsets": [{**row, "tools": ["../path"]}]}):
            with self.subTest(fields=fields):
                put(self.capture, {**good, **fields})
                self.cli("refresh", "--evidence", "Saved/capture.json", status=2)
                self.assertEqual(old, self.index.read_bytes())
        self.cli("refresh", "--evidence", "../capture.json", status=2)
        self.cli("refresh", "--evidence", str(self.capture), status=2)

    def test_plugin_documents_are_relative_and_include_selected_inputs(self):
        self.install()
        put(self.plugin / "README.md", "Fallback")
        self.assertEqual(cap.plugin_documents(self.descriptor),
                         [cap.MANIFEST, "Docs/AgentContext/README.md", "Docs/World.md", "Schemas/World.json"])
        self.manifest.unlink()
        put(self.plugin / "Tools/MCP/README.md", "Fallback")
        self.assertEqual(cap.plugin_documents(self.descriptor),
                         ["Docs/AgentContext/README.md", "README.md", "Tools/MCP/README.md"])
        with self.assertRaises(ValueError):
            cap.plugin_documents(Path("Relative.uplugin"))
        with self.assertRaises(ValueError):
            cap.plugin_documents(self.project)

    def test_documented_manifest_and_capture_examples(self):
        self.install()
        guide = Path(cap.__file__).with_name("Capabilities.md").read_text(encoding="utf-8")
        examples = re.findall(r"^```json\n(.*?)\n```$", guide, re.MULTILINE | re.DOTALL)
        manifest, evidence = [json.loads(text) for text in examples]
        put(self.manifest, manifest)
        self.cli("refresh")
        evidence["revision"] = read(self.index)["revision"]
        put(self.capture, evidence)
        self.cli("refresh", "--evidence", "Saved/capture.json")
        self.assertIn("previous tools/list ListActors", self.cli("show", "ListActors"))
        self.assertEqual(read(self.index)["snapshot"], evidence["toolsets"])

    def test_nested_plugin_categories_and_ambiguous_ownership(self):
        put(self.project, {"Plugins": [{"Name": "World", "Enabled": True}]})
        folder = self.root / "Plugins/ThirdParty/World"
        put(folder / "World.uplugin", {})
        self.assertEqual(json.loads(self.data())["providers"][1]["state"], "enabled")
        put(folder / "Other.uplugin", {})
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            self.data()

    def test_reject_ambiguous_descriptors_and_bad_enablement(self):
        self.install()
        duplicate = put(self.root / "Plugins/Alternate/world.uplugin", {})
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            self.data()
        duplicate.unlink()
        for bad in ({"Plugins": [{"Name": "World"}, {"Name": "world"}]},
                    {"Modules": [{"Name": "Game"}, {"Name": "GAME"}]},
                    {"Plugins": [{"Name": "World", "Enabled": "false"}]},
                    {"Plugins": [{"Name": "World", "TargetAllowList": "Editor"}]},
                    {"Plugins": [{"Name": "../Other"}]},
                    {"Plugins": None}, {"Modules": [None]}, b'{"Plugins":[],"Plugins":[]}'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                put(self.project, bad)
                self.data()

    def test_bad_manifests_block_refresh_and_preserve_previous_index(self):
        self.install()
        self.cli("refresh")
        old = self.index.read_bytes()
        toolset = read(self.manifest)["toolsets"][0]
        for bad in (b"[]", b"\xff", b'{"schema":1,"schema":2}', {"schema": True}, {"schema": 2},
                    {"schema": 1, "instructions": "Run something"}, {"schema": 1, "toolsets": {}},
                    {"schema": 1, "guides": ["Schemas/World.json"]},
                    {"schema": 1, "inputs": ["Schemas/Missing.json"]},
                    {"schema": 1, "toolsets": [toolset, toolset]},
                    {"schema": 1, "toolsets": [{**toolset, "target": "runtime"}]},
                    {"schema": 1, "toolsets": [{**toolset, "target": "other"}]},
                    {"schema": 1, "toolsets": [{**toolset, "module": "Missing"}]},
                    {"schema": 1, "toolsets": [{**toolset, "tools": ["A", "a"]}]}):
            with self.subTest(bad=bad):
                put(self.manifest, bad)
                self.cli("refresh", status=2)
                self.cli("check", status=2)
                self.assertEqual(old, self.index.read_bytes())

    def test_unsafe_file_paths_and_outside_project(self):
        self.install()
        outside = put(self.sandbox / "Outside.uproject", {})
        with self.assertRaises(ValueError):
            cap.generate(self.root, outside)
        with self.assertRaises(ValueError):
            cap.generate(self.root, self.root / ".." / outside.name)
        for path in ("", "/absolute.md", "//share/path", "../escape.md", "Docs/../README.md",
                     "Docs//README.md", "Docs/./README.md", "Docs\\README.md", "c:/file.md",
                     "Docs/file.md:alt", "Docs/.. /escape.md", "Docs/CON.md", ".secret/token",
                     "Agent Kit/Capabilities.json", "Plugins/Other/README.md", "Saved/Output.json"):
            with self.subTest(path=path):
                put(self.manifest, {"schema": 1, "inputs": [path]})
                with self.assertRaises(ValueError):
                    self.data()
                with self.assertRaises(ValueError):
                    cap.plugin_documents(self.descriptor)

    def test_reparse_points_block_traversal_and_output(self):
        self.install()
        self.cli("refresh")
        old = self.index.read_bytes()
        real_lstat = Path.lstat

        def marked(path):
            info = real_lstat(path)
            if path == blocked:
                return type("ReparsePoint", (), {"st_mode": info.st_mode, "st_file_attributes": 0x400})
            return info

        for blocked in (self.root / "Plugins", self.plugin, self.plugin / "Docs", self.descriptor,
                        self.manifest, self.plugin / "Schemas/World.json", self.project,
                        self.index.parent, self.index):
            with self.subTest(blocked=blocked), patch.object(Path, "lstat", marked):
                self.cli("refresh", status=2)
                self.assertEqual(self.index.read_bytes(), old)

    def test_real_link_or_windows_junction(self):
        outside = self.sandbox / "Elsewhere"
        original = put(outside / "File.md", "untrusted")
        link = self.root / "Docs"
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(outside), str(link))
        else:
            link.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.data()
        if os.name == "nt":
            link.rmdir()
            self.index.parent.rmdir()
            _winapi.CreateJunction(str(outside), str(self.index.parent))
        else:
            link.unlink()
            self.index.symlink_to(original)
        self.cli("refresh", status=2)
        self.assertEqual(original.read_text(), "untrusted")
        self.assertEqual(list(outside.iterdir()), [original])

    def test_index_overwrite_guard(self):
        good = self.data()
        for bad in (b"", b"Handwritten", b'{"generatedBy":"Agent Kit Capabilities Index"}',
                    good.replace(b'"schema": 1', b'"schema": 2'), good.replace(b"Sample", b"Manual"),
                    good + b"\n"):
            with self.subTest(bad=bad[:20]):
                self.assertFalse(cap.is_generated(bad))
                put(self.index, bad)
                self.cli("refresh", status=2)
                self.cli("check", status=2)
                self.assertEqual(self.index.read_bytes(), bad)

    def test_detect_concurrent_file_change(self):
        self.cli("refresh")
        put(self.project, {"EngineAssociation": "5.9"})
        real_generate = cap.generate

        def concurrent(*args):
            data = real_generate(*args)
            put(self.index, b"Different writer")
            return data

        with patch.object(cap, "generate", concurrent):
            self.assertIn("changed during refresh", self.cli("refresh", status=2))
        self.assertEqual(self.index.read_bytes(), b"Different writer")
        self.assertEqual(list(self.index.parent.iterdir()), [self.index])

    def test_failed_replace_and_read_only_do_not_damage_index(self):
        self.cli("refresh")
        old = self.index.read_bytes()
        put(self.project, {"EngineAssociation": "5.9"})
        with patch.object(os, "replace", side_effect=OSError("busy")):
            self.cli("refresh", status=2)
        self.assertEqual(old, self.index.read_bytes())
        self.assertEqual(list(self.index.parent.iterdir()), [self.index])
        mode = self.index.stat().st_mode
        try:
            self.index.chmod(mode & ~stat.S_IWUSR)
            self.cli("refresh", status=2)
            self.assertEqual(old, self.index.read_bytes())
            self.assertEqual(list(self.index.parent.iterdir()), [self.index])
        finally:
            self.index.chmod(mode)


    def test_plugin_agent_context(self):
        put(self.descriptor, {"EnabledByDefault": True})
        put(self.root / "Docs/AgentContext/README.md", "Project")
        ui = put(self.plugin / "AgentContext/UI.md", "Widget contract")
        self.cli("refresh")
        self.assertIn("Plugins/Tools/World/AgentContext/UI.md", self.cli("show", "guide"))
        self.assertIn("Docs/AgentContext/README.md", self.cli("show", "guide"))
        put(self.plugin / "AgentContext/Capabilities.json",
            {"schema": 1, "version": "2.0", "guides": ["AgentContext/UI.md"]})
        self.cli("check", status=1)
        self.cli("refresh")
        self.assertEqual(cap.plugin_documents(self.descriptor),
                         ["AgentContext/Capabilities.json", "AgentContext/UI.md"])
        put(ui, "Changed contract")
        self.cli("check", status=1)
        put(self.manifest, {"schema": 1})
        self.cli("refresh", status=2)
        put(self.project, {"Plugins": [{"Name": "World", "Enabled": False}]})
        self.cli("refresh")
        self.assertNotIn("UI.md", self.cli("show", "guide"))

if __name__ == "__main__":
    unittest.main()
