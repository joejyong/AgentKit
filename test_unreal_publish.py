"""Exercise the installed Unreal packaging commands against disposable projects."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
MODULE = ROOT / "Shared/Modules/Unreal"


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return path


class PublishTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Kit package ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "Project"
        self.project = write(self.root / "Demo.uproject", {
            "FileVersion": 3, "EngineAssociation": "5.9",
            "Plugins": [{"Name": "Other", "Enabled": False}]})
        self.ini = write(self.root / "Config/DefaultEngine.ini",
                         b"\xef\xbb\xbf[/Script/Engine.RendererSettings]\r\nr.RayTracing=True\r\n[Other]\r\nKeep=1\r\n")
        self.engine = self.base / "UE/Engine"
        self.version = write(self.engine / "Build/Build.version",
                             dict(MajorVersion=5, MinorVersion=9, PatchVersion=0, Changelist=61469031))
        for plugin in ("NNE/NNEDenoiser", "Messaging/UdpMessaging"):
            write(self.engine / "Plugins" / plugin / (Path(plugin).name + ".uplugin"),
                  {"EnabledByDefault": True})
        self.profile = ["profile", "--realtime", "--no-udp", "--engine", self.engine]
        self.stage = self.base / "Stage/Windows"
        self.pub = self.root / "Publish"
        self.rel = Path("Demo/Binaries/Win64/Demo-Win64-Shipping.exe")
        write(self.stage / self.rel, b"game")
        write(self.stage / "Demo.exe", b"launcher")
        write(self.stage / "Demo/Content/Paks/demo.pak", b"content")
        self.invoke(ROOT / "Shared/kit.py", "setup", self.root, "--entry", "--apply")

    def invoke(self, *args, code=0):
        r = subprocess.run([sys.executable, "-B", "-I", "-X", "utf8", *args], cwd=self.root,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, code, r.stdout)
        self.assertNotIn("Traceback", r.stdout)
        return r.stdout

    def call(self, *args, **kw):
        return self.invoke(self.root / "Agent Kit/Shared/kit.py", "publish", *args, **kw)

    def promote(self, build, *args, **kw):
        return self.call("promote", self.stage, "--id", build, "--changelist", "123",
                         "--configuration", "Shipping", *args, **kw)

    def test_reversible_profile(self):
        original = (self.project.read_bytes(), self.ini.read_bytes())
        self.call(*self.profile)
        self.assertEqual(original, (self.project.read_bytes(), self.ini.read_bytes()))
        self.call(*self.profile, "--apply")
        new = self.project.read_bytes(), self.ini.read_bytes()
        self.assertEqual(json.loads(new[0])["Plugins"], json.loads(original[0])["Plugins"] + [
            {"Name":"NNEDenoiser","Enabled":False}, {"Name":"UdpMessaging","Enabled":False}])
        self.assertEqual(new[1].replace(b"r.PathTracing=False\r\n", b""), original[1])
        self.assertEqual(new[1].count(b"r.PathTracing=False"), 1)
        self.call(*self.profile, "--apply")
        self.call(*self.profile, "--check")
        self.assertEqual(new, (self.project.read_bytes(), self.ini.read_bytes()))
        self.call("restore", "--apply")
        self.assertEqual(original, (self.project.read_bytes(), self.ini.read_bytes()))

    def test_respect_explicit_choices(self):
        data = json.loads(self.project.read_bytes())
        data["Plugins"].append({"Name":"UdpMessaging","Enabled":True})
        write(self.project, data)
        self.ini.write_bytes(self.ini.read_bytes().replace(b"[Other]", b"r.PathTracing=True\r\n[Other]"))
        before = self.project.read_bytes(), self.ini.read_bytes()
        self.assertIn("preserv", self.call(*self.profile, "--apply").lower())
        self.assertEqual(before, (self.project.read_bytes(), self.ini.read_bytes()))

    def test_version_and_dependencies(self):
        write(self.root/"Source/Game/Game.Build.cs", b'PublicDependencyModuleNames.Add("UdpMessaging");')
        self.assertIn("UdpMessaging", self.call(*self.profile, "--apply", code=2))
        self.assertNotIn("NNEDenoiser", self.project.read_text())
        write(self.version, dict(MajorVersion=5, MinorVersion=7))
        self.assertIn("5.9", self.call(*self.profile, "--apply", code=2))

    def test_promote_and_compare(self):
        self.promote("r1")
        self.assertFalse((self.pub/"Windows").exists())
        self.promote("r1", "--apply")
        live = self.pub/"Windows"
        write(self.stage/self.rel, b"second")
        self.promote("r2", "--apply")
        self.assertEqual((live/self.rel).read_bytes(), b"second")
        self.assertEqual((self.pub/"History/r1/Windows"/self.rel).read_bytes(), b"game")
        self.assertEqual((live/"Demo/Content/Paks/demo.pak").read_bytes(), b"content")
        manifest = json.loads((live/"Build.json").read_bytes())
        self.assertEqual((manifest["id"], manifest["configuration"], manifest["changelist"]),
                         ("r2", "Shipping", "123"))
        self.assertTrue(manifest["timestamp"])
        self.call("compare", "r1", "--apply")
        self.assertEqual((self.pub/"Compare/Windows"/self.rel).read_bytes(), b"game")
        plan = json.loads(self.call("launch", "--both"))
        self.assertEqual(len(plan), 2)
        for field in ("userDir", "log", "exe"):
            self.assertNotEqual(plan[0][field], plan[1][field])
        self.assertEqual(Path(plan[0]["exe"]), live/self.rel)
        self.assertEqual(Path(plan[1]["exe"]), self.pub/"Compare/Windows"/self.rel)
        write(live/self.rel, b"stale")
        self.assertIn("integrity", self.call("launch", code=2).lower())

    def test_refuse_unmanaged_or_incomplete(self):
        write(self.pub/"Windows/manual.txt", b"keep")
        self.assertIn("unmanaged", self.promote("r1", "--apply", code=2).lower())
        self.assertEqual((self.pub/"Windows/manual.txt").read_bytes(), b"keep")
        self.assertIn("ID", self.promote("../escape", "--apply", code=2))
        (self.stage/self.rel).unlink()
        self.assertIn("Win64", self.promote("r2", "--apply", code=2))

    def test_infrastructure_failures(self):
        self.promote("r1", "--apply")
        self.assertIn("infrastructure", self.call("preflight", "--require", "tcp:1985", code=2).lower())
        self.assertIn("infrastructure", self.call("preflight", "--pid", "0", code=2).lower())

    def test_refuse_later_edits_on_restore(self):
        self.call(*self.profile, "--apply")
        updated = self.ini.read_bytes() + b"; human change\r\n"
        self.ini.write_bytes(updated)
        self.assertIn("changed", self.call("restore", "--apply", code=2).lower())
        self.assertEqual(self.ini.read_bytes(), updated)

    def test_tampered_baseline(self):
        self.promote("r1", "--apply")
        self.promote("r2", "--apply")
        write(self.pub/"History/r1/Windows/Demo/Content/Paks/demo.pak", b"changed")
        self.assertIn("integrity", self.call("compare", "r1", "--apply", code=2).lower())
        self.assertFalse((self.pub/"Compare/Windows").exists())

    def test_late_listener_or_busy_slot(self):
        self.assertTrue((MODULE/"publish_guard.py").is_file(), "Expected the offline listener guard")
        sys.path.insert(0, str(MODULE))
        try:
            import publish_guard as guard
            exe = self.pub/"Windows"/self.rel
            snap = {"processes":[{"pid":39, "exe":str(exe)}],
                    "sockets":[{"pid":39,"protocol":"tcp","address":"0.0.0.0","port":1985}]}
            with self.assertRaisesRegex(ValueError, "running"):
                guard.idle(exe.parents[3], snap)
            with self.assertRaisesRegex(ValueError, "unexpected"):
                guard.validate(exe, [], snap, 39)
            with self.assertRaisesRegex(ValueError, "occupied"):
                guard.validate(exe, ["tcp:1985"], snap, None)
            with self.assertRaisesRegex(ValueError, "approval"):
                guard.validate(exe, ["tcp:1985"], snap, 39)
            snap["sockets"] = []
            guard.validate(exe, [], snap, 39)
        finally:
            sys.path.pop(0)
    def test_plugin_only_preserves_renderer(self):
        before = self.ini.read_bytes()
        self.call("profile", "--no-denoiser", "--engine", self.engine, "--apply")
        self.assertEqual(self.ini.read_bytes(), before)
        self.assertIn({"Name":"NNEDenoiser", "Enabled":False}, json.loads(self.project.read_bytes())["Plugins"])
        self.assertNotIn("UdpMessaging", self.project.read_text())

    def test_transport_without_stripping_shared_dependencies(self):
        write(self.engine / "Plugins/Experimental/NFORDenoise/NFORDenoise.uplugin", {"EnabledByDefault": True})
        write(self.engine / "Plugins/Default/Default.uplugin",
              {"EnabledByDefault":True, "Plugins":[{"Name":"UdpMessaging","Enabled":True}]})
        self.call("profile", "--no-denoiser", "--no-nfor", "--transport-off", "--engine", self.engine, "--apply")
        plugins = json.loads(self.project.read_bytes())["Plugins"]
        self.assertIn({"Name":"NFORDenoise", "Enabled":False}, plugins)
        self.assertNotIn("UdpMessaging", self.project.read_text())
        before = self.ini.read_bytes()
        self.assertIn(b"[/Script/UdpMessaging.UdpMessagingSettings]", before)
        for key in (b"EnabledByDefault", b"EnableTransport", b"EnableTunnel"):
            self.assertEqual(before.count(key + b"=False"), 1)
        self.call("profile", "--no-denoiser", "--no-nfor", "--transport-off", "--engine", self.engine, "--apply")
        self.assertEqual(before, self.ini.read_bytes())
        self.assertIn("udpmessaging", self.call("profile", "--no-udp", "--engine", self.engine, code=2).lower())

    def test_editor_bake_dependency_guards_optional_shader_setting(self):
        write(self.root/"Plugins/Lighting/Source/Lighting.cpp", b'Check(TEXT("r.PathTracing"));')
        before = self.ini.read_bytes()
        self.assertIn("r.pathtracing", self.call("profile", "--engine", self.engine, "--realtime",
                                               "--apply", code=2).lower())
        self.assertEqual(before, self.ini.read_bytes())
        self.call("profile", "--engine", self.engine, "--no-denoiser", "--apply")
        self.assertEqual(before, self.ini.read_bytes())

    def test_engine_trailing_comma_and_later_dependency(self):
        self.call("profile", "--no-denoiser", "--engine", self.engine, "--apply")
        write(self.engine/"Plugins/Feature/Feature.uplugin",
              b'{"EnabledByDefault":true,"Plugins":[{"Name":"NNEDenoiser","Enabled":true},],}')
        self.assertIn("feature requires nnedenoiser", self.call("profile", "--engine", self.engine,
                                                               "--no-denoiser", "--check", code=2).lower())

    def test_platform_transport_opt_in(self):
        write(self.root/"Config/Windows/WindowsEngine.ini",
              b"[/Script/UdpMessaging.UdpMessagingSettings]\nEnableTransport=True\n")
        before = self.ini.read_bytes()
        self.assertIn("preserv", self.call("profile", "--transport-off", "--engine", self.engine,
                                           "--apply").lower())
        self.assertEqual(before, self.ini.read_bytes())

    def test_missing_staged_content(self):
        (self.stage/"Demo/Content/Paks/demo.pak").unlink()
        self.assertIn("content", self.promote("empty", "--apply", code=2).lower())
        self.assertFalse((self.pub/"Windows").exists())

    def test_unmanaged_direct_local_settings(self):
        write(self.root/"Config/DefaultEngine.ini", b"[/Script/Engine.RendererSettings]\nr.PathTracing=True\n")
        self.call("profile", "--engine", self.engine, "--no-denoiser", "--apply")
        self.assertNotIn("NNEDenoiser", self.project.read_text())

    def test_engine_metadata_does_not_override_dependency_checks(self):
        write(self.engine/"Plugins/OtherTool/OtherTool.uplugin",
              b'{"IsExperimentalVersion":false,"EnabledByDefault":true,"IsExperimentalVersion":true}')
        self.call("profile", "--engine", self.engine, "--no-denoiser")
        write(self.engine/"Plugins/OtherTool/OtherTool.uplugin",
              b'{"EnabledByDefault":false,"EnabledByDefault":true}')
        self.assertIn("duplicate", self.call("profile", "--engine", self.engine,
                                             "--no-denoiser", code=2).lower())

    def test_ue_only_packaging_instructions(self):
        self.assertIn("Modules/Unreal/Publish.md", self.invoke(self.root/"Agent Kit/Shared/kit.py", "rules"))

    def test_explicit_project_dependencies(self):
        data = json.loads(self.project.read_bytes())
        data["Plugins"] += [{"Name":"LiveLink", "Enabled":True}, {"Name":"GPULightmass", "Enabled":True}]
        write(self.project, data)
        before = self.ini.read_bytes()
        self.call("profile", "--engine", self.engine, "--transport-off", "--realtime", "--apply")
        self.assertEqual(self.ini.read_bytes(), before)


class TraceTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(MODULE))
        self.addCleanup(sys.path.remove, str(MODULE))
        import publish
        self.publish = publish
        temp = tempfile.TemporaryDirectory(prefix="Kit Trace ")
        self.addCleanup(temp.cleanup)
        pub = Path(temp.name).resolve()/"Publish"
        exe = pub/"Windows/Demo/Binaries/Win64/Demo.exe"
        self.log = pub/"Runs/first/current/Game.log"
        self.item = dict(exe=str(exe), configuration="Development", requirements=[],
                         log=str(self.log), slot="current")
        self.proc = dict(pid=13, exe=str(exe), log=str(self.log))
        self.sock = dict(pid=13, protocol="tcp", address="0.0.0.0", port=1985)
        self.state = dict(processes=[self.proc], sockets=[self.sock], profile=1, enabled=[1], rules=[])

    def live(self):
        return self.publish.check(self.item, self.state, 13)["observed"]

    def test_development_can_start_without_inbound_or_free_trace_port(self):
        other = dict(self.sock, pid=99)
        self.publish.check(self.item, dict(processes=[], sockets=[other]))
        self.state["sockets"] = []
        self.assertEqual([], self.live())

    def test_default_trace_is_recorded_without_requesting_access(self):
        for config in ("Development", "DebugGame", "Test"):
            self.item["configuration"] = config
            self.assertEqual(self.live()[0]["port"], 1985)
        self.state["sockets"].append(dict(self.sock, port=9000))
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.live()

    def test_fallback_requires_the_running_games_own_trace_record(self):
        self.sock["port"] = 34821
        self.item["log"] = str(self.log.parents[1]/"another/current/Game.log")
        trace = b"[000]LogTrace: Display: Control listening on port 34821\n"
        write(Path(self.item["log"]), trace)
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.live()
        write(self.log, b"LogTrace: Display: Control listening on port 34822\n")
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.live()
        write(self.log, trace)
        self.assertEqual(self.live()[0]["port"], 34821)
        self.state["sockets"].append(dict(self.sock, port=1985))
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.live()

    def test_shipping_udp_wrong_process_and_undeclared_services_still_fail(self):
        self.item["configuration"] = "Shipping"
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.live()
        self.item["configuration"] = "Development"
        self.sock["protocol"] = "udp"
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.live()
        self.proc["exe"] = "Another.exe"
        with self.assertRaisesRegex(ValueError, "does not own"):
            self.live()

    def test_explicit_inbound_trace_still_requires_approval(self):
        self.item["requirements"] = ["tcp:1985"]
        with self.assertRaisesRegex(ValueError, "approval"):
            self.live()
        rule = dict(exe=self.item["exe"], profile=1, action=1, protocol=6, ports="1985")
        self.state["rules"].append(rule)
        self.assertIn(rule, self.live())
        self.state["sockets"] = []
        with self.assertRaisesRegex(ValueError, "missing listeners"):
            self.live()

    def test_local_mcp_can_coexist_with_trace(self):
        self.item["requirements"] = ["local-tcp:8201"]
        self.state["sockets"].append(dict(self.sock, port=8201, address="127.0.0.1"))
        self.assertEqual({s["port"] for s in self.live()}, {1985, 8201})
        self.state["sockets"][1]["address"] = "0.0.0.0"
        with self.assertRaisesRegex(ValueError, "loopback"):
            self.live()
