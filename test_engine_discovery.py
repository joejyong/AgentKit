"""Read-only engine discovery and setup integration. All registrations here are synthetic."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent / "Shared"
for folder in ("Installer", "Modules/Unreal", "Tools"):
    sys.path.insert(0, str(HERE / folder))

import bootstrap
import deploy
import engine_discovery as discovery


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return path


class Registry:
    """Fake both views. Reject any request for write access."""

    HKEY_CURRENT_USER = "user"
    HKEY_LOCAL_MACHINE = "machine"
    REG_SZ, REG_EXPAND_SZ, KEY_READ, KEY_WOW64_64KEY, KEY_WOW64_32KEY = 1, 2, 4, 8, 16

    def __init__(self):
        self.values = []
        self.machine = {}

    def OpenKey(self, hive, path, reserved, flags):
        assert reserved == 0
        if hive == "user" and path == discovery.BUILDS:
            assert flags == self.KEY_READ
            return contextlib.nullcontext(self.values)
        assert hive == "machine" and path == discovery.MACHINE
        assert flags in (12, 20)
        if flags not in self.machine:
            raise FileNotFoundError
        return contextlib.nullcontext(self.machine[flags])

    def QueryInfoKey(self, key):
        return 0, len(key), 0

    def EnumValue(self, key, n):
        return key[n]

    def QueryValueEx(self, key, field):
        assert field == "InstalledDirectory"
        return key

    def ExpandEnvironmentStrings(self, raw):
        return raw.replace("%GAMES%", os.environ["GAMES"])


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Kit engine paths ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.target = self.base / "Project"
        self.target.mkdir()
        self.state = self.base / "local-state"
        self.default = self.base / "Program Files/Epic Games/UE_5.9"
        self.log = self.base / "User/com.epicgames.eglv2/installations.jsonl"
        self.legacy = self.base / "Machine/Epic/UnrealEngineLauncher/LauncherInstalled.dat"
        self.library = self.base / "Games folder"
        self.a, self.b = self.library / "A", self.library / "B"
        env = patch.dict(os.environ, {"ProgramFiles": str(self.base / "Program Files"),
                                     "LOCALAPPDATA": str(self.base / "User"),
                                     "PROGRAMDATA": str(self.base / "Machine"),
                                     "GAMES": str(self.library), "AGENT_KIT_STATE_DIR": str(self.state)})
        env.start()
        self.addCleanup(env.stop)
        self.reg = Registry()
        reg = patch.object(discovery, "winreg", self.reg)
        reg.start()
        self.addCleanup(reg.stop)

    def engine(self, path, minor=9, cl=123):
        version = write(path / "Engine/Build/Build.version", {
            "MajorVersion": 5, "MinorVersion": minor, "PatchVersion": 1, "Changelist": cl,
        })
        for name, folder in bootstrap.PLUGINS.items():
            write(path / f"Engine/Plugins/Experimental/{folder}/{name}.uplugin", {"EnabledByDefault": True})
        return version

    def register(self, *locations):
        self.reg.values = [(f"{{engine-{n}}}", str(root), self.reg.REG_SZ)
                           for n, root in enumerate(locations)]

    def entry(self, path, **fields):
        return dict({"installationId": "one", "complete": True, "namespace": "ue",
                     "artifactId": "UE_5.9", "dir": str(path)}, **fields)

    def log_lines(self, *rows, file=None):
        lines = [json.dumps({"version": 1}), *[json.dumps(row) for row in rows]]
        write(file or self.log, ("\ufeff" + "\r\n".join(lines) + "\r\n" + '{"torn":').encode())

    def setup(self, *args):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            result = deploy.deploy(HERE, "setup", [str(self.target), "--entry", *args])
        return result, stream.getvalue()

    def assert_untouched(self):
        self.assertEqual(list(self.target.iterdir()), [])
        self.assertFalse(self.state.exists())

    def test_override_is_authoritative_even_when_incorrect(self):
        self.engine(self.a)
        self.engine(self.b, minor=8)
        self.engine(self.default)
        with patch.object(discovery, "locations", side_effect=AssertionError("unexpected discovery")):
            self.assertEqual(bootstrap.engine_root(self.a), self.a / "Engine")
            self.assertEqual(bootstrap.engine_root(self.a / "Engine"), self.a / "Engine")
            with self.assertRaisesRegex(ValueError, "5.9"):
                self.setup("--create", "Demo", "--apply", "--engine", str(self.b))
            with self.assertRaisesRegex(ValueError, "engine"):
                self.setup("--create", "Demo", "--confirm", "--engine", str(self.base / "absent"))
        self.assert_untouched()

    def test_user_registry_precedes_default_and_deduplicates_launcher(self):
        self.engine(self.a)
        self.engine(self.default)
        self.reg.values = [("5.9", "%GAMES%/A", self.reg.REG_EXPAND_SZ),
                           ("another", str(self.a / "Engine"), self.reg.REG_SZ),
                           ("5.8", str(self.default), self.reg.REG_SZ)]
        self.log_lines(self.entry(self.a))
        with patch("builtins.input", side_effect=AssertionError("unexpected prompt")):
            _, output = self.setup("--create", "Demo")
        self.assertIn(str(self.a / "Engine"), output)
        self.assertIn("5.9.1 CL 123", output)
        self.assertIn("Windows registry", output)
        self.assert_untouched()

    def test_machine_registry_views(self):
        self.engine(self.a)
        for view in (12, 20):
            with self.subTest(view=view):
                self.reg.machine = {view: (str(self.a), self.reg.REG_SZ)}
                self.assertEqual(bootstrap.engine_root(), self.a / "Engine")

    def test_legacy_launcher_ignores_games_and_incomplete_installations(self):
        self.engine(self.a)
        self.engine(self.b)
        write(self.legacy, {"InstallationList": [
            None, {"AppName": "UE_5.9", "InstallLocation": str(self.b), "bIsIncompleteInstall": True},
            {"AppName": "Example", "InstallLocation": str(self.b)},
            {"AppName": "UE_5.9", "InstallLocation": str(self.a)}
        ]})
        with patch.object(discovery, "winreg", None):
            choice = bootstrap.find_engine()
        self.assertEqual(choice.path, self.a / "Engine")
        self.assertIn("Launcher", choice.source)

    def test_launcher_history_removals_partial_updates_and_addons(self):
        self.engine(self.a)
        self.engine(self.b)
        for last in ({"installationId": "one", "deleted": True},
                     self.entry(self.a, complete=False), self.entry(self.a, parentInstallationId="owner"),
                     self.entry(self.a, artifactId="UE_5.8"), self.entry(self.a, namespace="other"),
                     self.entry(self.a, complete=1), self.entry(self.a, artifactId="FabPlugin_5.9")):
            with self.subTest(last=last):
                self.log_lines(self.entry(self.a), last, self.entry(self.b, installationId="two"))
                self.assertEqual(bootstrap.engine_root(), self.b / "Engine")
        self.log_lines(self.entry(self.a), self.entry(self.b))
        self.assertEqual(bootstrap.engine_root(), self.b / "Engine")

    def test_launcher_previous_log_only_when_current_unavailable(self):
        self.engine(self.a)
        self.log_lines(self.entry(self.a), file=self.log.with_name(self.log.name + ".prev"))
        self.assertEqual(bootstrap.engine_root(), self.a / "Engine")
        write(self.log, b'{"version":2}\n')
        self.assertEqual(bootstrap.engine_root(), self.a / "Engine")
        self.log_lines(self.entry(self.a), {"installationId": "one", "deleted": True})
        with self.assertRaises(bootstrap.EngineChoice):
            bootstrap.engine_root()

    def test_skip_invalid_paths_without_accessing_them(self):
        paths = ["", None, "..", "relative/engine", "//server/share/engine",
                 r"\\server\share", str(self.base / ".." / "UE"), "bad\x00file"]
        self.reg.values = [(str(n), path, 1) for n, path in enumerate(paths)]
        self.assertEqual(list(discovery.locations(bootstrap.local)), [])

    def test_default_only_when_no_usable_registration(self):
        self.engine(self.a, minor=8)
        self.engine(self.b)
        (self.b / "Engine/Plugins/Experimental/ModelContextProtocol/ModelContextProtocol.uplugin").unlink()
        self.register(self.a, self.b, self.library / "Deleted")
        write(self.log, b'{"version":true}')
        write(self.legacy, b"not json")
        self.engine(self.default)
        engine = bootstrap.find_engine()
        self.assertEqual(engine.path, self.default / "Engine")
        self.assertIn("default", engine.source)
        with patch.object(discovery.winreg, "OpenKey", side_effect=PermissionError):
            self.assertEqual(bootstrap.engine_root(), self.default / "Engine")

    def test_unattended_ambiguity_lists_distinct_choices_without_writes(self):
        self.engine(self.a)
        self.engine(self.b, cl=321)
        self.register(self.a)
        self.log_lines(self.entry(self.b))
        with patch("builtins.input", side_effect=AssertionError("unexpected prompt")):
            for args in ((), ("--apply",)):
                with self.assertRaises(bootstrap.EngineChoice) as failure:
                    self.setup("--create", "Sample", *args)
                text = str(failure.exception)
                self.assertIn("--engine", text)
                self.assertIn(str(self.a), text)
                self.assertIn(str(self.b), text)
                self.assertEqual(len(failure.exception.matches), 2)
                self.assert_untouched()
            _, output = self.setup("--create", "Sample", "--engine", str(self.b), "--apply")
            self.assertIn("5.9.1 CL 321", output)

    def test_interactive_selection_is_confirmed_then_applied(self):
        self.engine(self.a)
        self.engine(self.b, cl=456)
        self.register(self.b, self.a)
        with patch("builtins.input", side_effect=["2", "y"]) as prompts:
            _, output = self.setup("--create", "Sample", "--confirm")
        self.assertEqual(prompts.call_count, 2)
        self.assertIn(f"5.9.1 CL 456 | {self.b / 'Engine'} | --engine", output)
        self.assertTrue((self.target / "Sample.uproject").is_file())
        self.assertTrue((self.target / "Agent Kit/Capabilities.json").is_file())

    def test_manual_path_when_not_registered_and_clean_cancellation(self):
        self.engine(self.a)
        with self.assertRaisesRegex(bootstrap.EngineChoice, "--engine"):
            self.setup("--create", "Sample", "--apply")
        self.assert_untouched()
        with patch("builtins.input", return_value=""), self.assertRaises(SystemExit) as exc:
            self.setup("--create", "Sample", "--confirm")
        self.assertEqual(exc.exception.code, 3)
        self.assert_untouched()
        with patch("builtins.input", side_effect=['"' + str(self.a) + '"', "yes"]):
            _, output = self.setup("--create", "Sample", "--confirm")
        self.assertIn(str(self.a), output)

    def test_distinct_engine_or_changed_build_stops_apply(self):
        self.engine(self.a)
        self.engine(self.b)
        self.register(self.a)
        args = ["--create", "Sample"]
        with contextlib.redirect_stdout(io.StringIO()):
            plan = bootstrap.preview_plan(self.target, args)
        for other in (self.b, self.a):
            self.register(other)
            if other == self.a:
                self.engine(self.a, cl=999)
            with self.assertRaisesRegex(ValueError, "changed since preview"):
                bootstrap.execute(self.target, args, plan)
            self.assertEqual(list(self.target.iterdir()), [])
            self.assertFalse((self.state / "unreal-ports.json").exists())

    def test_ordinary_kit_selection_never_probes_engine(self):
        with patch.object(discovery, "locations", side_effect=AssertionError("unexpected discovery")):
            self.setup("--unreal", "off", "--apply")
            write(self.target / "Game.uproject", {"FileVersion": 3})
            self.setup("--unreal", "auto", "--apply")
        self.assertFalse(self.state.exists())
        self.assertFalse((self.target / ".codex").exists())
