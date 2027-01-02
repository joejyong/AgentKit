"""In-place packaging through the public parser and the existing publisher."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

from test_unreal_publish import MODULE, ROOT, write

sys.path.insert(0, str(MODULE))
import publish
import qa


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Build(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="Kit native project ")
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve()
        self.root = self.base/"Example App"
        self.project = write(self.root/"Demo.uproject", dict(FileVersion=3, EngineAssociation="5.9",
                             Modules=[dict(Name="Demo", Type="Runtime")]))
        for suffix, kind in (("", "Game"), ("Editor", "Editor")):
            write(self.root/f"Source/Demo{suffix}.Target.cs", f"Type = TargetType.{kind};".encode())
        write(self.root/"Source/Demo/Demo.Build.cs", b"module")
        self.map = write(self.root/"Content/Rooms/Start.umap", b"map")
        self.data = write(self.root/"Content/Data/a.txt", b"copy")
        self.dep = write(self.root/"Vendor/required.lib", b"library")
        self.engine = self.base/"Unreal Engine"/"Engine"
        write(self.engine/"Build/Build.version", dict(MajorVersion=5, MinorVersion=9, PatchVersion=0, Changelist=123))
        for tool in ("Build/BatchFiles/Build.bat", "Build/BatchFiles/RunUAT.bat",
                     "Binaries/Win64/UnrealPak.exe", "Binaries/Win64/UnrealEditor-Cmd.exe"):
            write(self.engine/tool, b"tool")
        self.calls = []
        self.state = {"processes": []}
        self.options = ["--configuration", "Development", "--engine", str(self.engine),
                        "--map", "/Game/Rooms/Start", "--dependency", "Vendor/required.lib",
                        "--loose", "Content/Data/a.txt", "--snapshot"]
        self.work = self.root/"Saved/PackageWork"
        self.pub = self.root/"Publish"
        self.slot = self.pub/"Windows"
        self.fail = None

    def invoke(self, key="One", *extra, apply=True, ok=True, provider="none"):
        out = io.StringIO()
        with (patch("package_inputs.toolchain", return_value={"msvc": "14", "sdk": "10"}),
              patch("package_process.execute", side_effect=self.simulate),
              patch.object(publish.guard, "snapshot", return_value=self.state),
              contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO())):
            result = publish.run(self.root, self.project, ["build", "--id", key, *self.options,
                                 *extra, *(["--apply"] if apply else [])], provider=provider)
        self.assertEqual(result, 0 if ok else 2, out.getvalue())
        doc = json.loads(out.getvalue())
        self.assertEqual(doc["status"], ("complete" if apply else "preview") if ok else "failed")
        if doc.get("receipt"):
            self.assertEqual(json.loads(Path(doc["receipt"]).read_bytes()), doc)
        return doc

    def simulate(self, command, cwd, log, timeout):
        self.assertEqual(cwd, self.root)
        self.assertGreater(timeout, 0)
        args = list(map(str, command))
        self.calls.append(args)
        write(log, b"ok\n")
        if "BuildCookRun" in args:
            def folder(flag):
                return Path(next(s.split("=", 1)[1] for s in args if s.startswith(flag+"=")))
            stage, archive = folder("-stagingdirectory"), folder("-archivedirectory")
            self.assertFalse(archive.exists())
            self.assertFalse(stage.exists())
            self.assertFalse(stage.is_relative_to(archive) or archive.is_relative_to(stage))
            self.assertIn("-clientconfig=Development", args)
            self.assertIn("-build", args)
            self.assertIn("-noP4", args)
            self.assertIn("-project="+str(self.project), args)
            self.assertFalse(any(s.lower() in ("-clean", "-rebuild") for s in args))
            if self.fail == "cook":
                raise ValueError("cook exit 7")
            if self.fail == "drift":
                self.map.write_bytes(b"updated")
            write(self.root/"Binaries/Win64/Demo.exe", b"binary")
            for dest in (stage, archive):
                write(dest/"Windows/Demo.exe", b"launcher")
                write(dest/"Windows/Demo/Binaries/Win64/Demo.exe",
                      b"other" if self.fail == "binary" else b"binary")
                write(dest/"Windows/Demo/Content/Paks/demo.pak", b"pak")
                write(dest/"Windows/Demo/Content/Data/a.txt", b"wrong" if self.fail == "loose" else b"copy")
        elif "-List" in args:
            name = "Start.umap.old" if self.fail == "pak" else "Start.umap"
            write(log, f'LogPakFile: Display: "Demo/Content/Rooms/{name}" offset: 0, size: 10\n'.encode())
        else:
            self.assertIn("DemoEditor", args)

    def test_preview_side_effects_and_review_pin(self):
        before = list(self.base.rglob("*"))
        plan = self.invoke(apply=False)
        self.assertEqual(before, list(self.base.rglob("*")))
        self.assertFalse(self.calls)
        self.assertIn("BuildCookRun", str(plan["commands"]))
        self.map.write_bytes(b"changed")
        self.assertIn("changed", self.invoke("One", "--expect", plan["planSha256"], ok=False)["error"])
        self.assertFalse(self.calls)

    def test_in_place_freeze_history_and_no_qa(self):
        write(self.root/"Saved/private.txt", b"omit")
        write(self.root/"Plugins/Optional/Intermediate/a", b"omit")
        first = self.invoke()
        self.assertEqual(first["cleanWorkstation"], "pending")
        self.assertEqual(first["qa"], "not run")
        self.assertTrue(all(s["seconds"] >= 0 and s["status"] == "passed" for s in first["stages"]))
        self.assertEqual(len(self.calls), 3)
        build = publish.verified(self.slot, "Demo")
        src = self.work/"One/Source.json"
        self.assertEqual(build["changelist"], "sha256-"+sha(src))
        self.assertEqual(build["files"], publish.inventory(self.work/"One/Archive/Windows"))
        self.assertEqual(first["package"]["binarySha256"], sha(self.root/"Binaries/Win64/Demo.exe"))
        with zipfile.ZipFile(src.with_suffix(".zip")) as z:
            self.assertEqual(z.read("Source.json"), src.read_bytes())
            self.assertEqual(z.read("Project/Vendor/required.lib"), b"library")
            self.assertFalse(any("private" in k or "Intermediate" in k for k in z.namelist()))
        self.invoke(ok=False)
        self.invoke("Two")
        self.assertEqual(build, publish.verified(self.pub/"History/One/Windows", "Demo"))
        self.assertEqual(publish.verified(self.slot, "Demo")["id"], "Two")
        self.assertEqual(list(self.base.rglob("*.uproject")), [self.project])
        self.assertEqual(len(self.calls), 6)

    def test_preflight_blocks_before_engine(self):
        for key in ("../unsafe", "bad.", "CON"):
            self.invoke(key, ok=False)
        self.invoke("Unsafe", "--dependency", "Saved/PackageWork", ok=False)
        self.invoke("Map", "--map", "/Game/Missing", ok=False)
        extra = write(self.root/"Source/Extra.Target.cs", b"Type = TargetType.Game;")
        self.assertIn("target", self.invoke("Ambiguous", ok=False)["error"].lower())
        extra.unlink()
        self.state["processes"] = [dict(pid=42, name="UnrealEditor-Cmd.exe", exe="X:/UnrealEditor-Cmd.exe")]
        self.assertIn("42", self.invoke("Busy", ok=False)["error"])
        self.state["processes"] = []
        with patch("shutil.disk_usage", return_value=type("Space", (), {"free": 1})):
            self.assertIn("space", self.invoke("Full", ok=False)["error"].lower())
        self.dep.unlink()
        self.assertIn("required.lib", self.invoke("Missing", ok=False)["error"])
        self.assertFalse(self.calls)

    def test_cook_drift_and_content_failures_keep_prior(self):
        self.invoke()
        before = publish.verified(self.slot, "Demo")
        for reason, cause in (("cook", "exit 7"), ("drift", "changed"), ("binary", "binary"),
                              ("loose", "a.txt"), ("pak", "Start.umap")):
            self.fail = reason
            doc = self.invoke(reason, ok=False)
            self.assertIn(cause, doc["error"])
            self.assertEqual(doc["stages"][-1]["status"], "failed")
            self.assertEqual(before, publish.verified(self.slot, "Demo"))
            self.assertFalse((self.pub/"History/One").exists())

    def test_extra_files_and_corruption(self):
        self.invoke()
        extra = write(self.slot/"Demo/Saved/extra.log", b"keep")
        report = self.invoke("Next", ok=False)
        self.assertIn("extra.log", report["error"])
        self.assertIn("preserve", report["error"].lower())
        self.assertTrue(extra.exists())
        extra.unlink()
        write(self.slot/"Demo.exe", b"corrupt")
        self.assertIn("integrity", self.invoke("Bad", ok=False)["error"])
        self.assertEqual(len(self.calls), 3)

    def test_failed_swap_rollback_and_promotion_only_retry(self):
        self.invoke()
        rename = Path.rename
        def interrupt(path, dest):
            if dest == self.slot and path.parent.name.startswith(".prepare-"):
                raise PermissionError("swap denied")
            return rename(path, dest)
        with patch.object(Path, "rename", interrupt):
            failed = self.invoke("Next", ok=False)
        self.assertIn("swap denied", failed["error"])
        self.assertEqual(publish.verified(self.slot, "Demo")["id"], "One")
        self.assertFalse((self.pub/"History/One").exists())
        token = sha(Path(failed["receipt"]))
        self.map.write_bytes(b"unexpected")
        self.invoke("Next", "--retry-promote", token, ok=False)
        self.map.write_bytes(b"map")
        self.invoke("Next", "--retry-promote", token)
        self.assertEqual(len(self.calls), 6)
        self.assertEqual(publish.verified(self.pub/"History/One/Windows", "Demo")["id"], "One")

    def test_approved_source_state_and_credentials(self):
        self.invoke("NoRevision", provider="perforce", ok=False)
        self.invoke("Bound", "--revision", "123", provider="perforce")
        src = json.loads((self.work/"Bound/Source.json").read_bytes())
        self.assertEqual(src["provider"]["revision"], "123")
        write(self.root/"Config/DefaultEngine.ini", b'[Keys]\nPassword=secret\n')
        self.assertIn("credential", self.invoke("Secret", ok=False)["error"].lower())
        self.assertFalse((self.work/"Secret/Source.zip").exists())

    def test_process_timeout_stops_owned_tree(self):
        import package_process
        flag = self.base/"late"
        child = "import time,pathlib;time.sleep(2);pathlib.Path('late').touch()"
        script = f"import subprocess,sys,time;subprocess.Popen([sys.executable,'-c',{child!r}]);time.sleep(30)"
        with self.assertRaisesRegex(ValueError, "timeout"):
            package_process.execute([sys.executable, "-c", script], self.base, self.base/"log", 1)
        time.sleep(2.2)
        self.assertFalse(flag.exists())

    def test_installed_build_and_update(self):
        def call(script, *args):
            result = subprocess.run([sys.executable, "-B", script, *args], cwd=self.root, timeout=45,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            return result.stdout
        script = ROOT/"Shared/kit.py"
        installed = self.root/"Agent Kit/Shared"
        call(script, "setup", self.root, "--entry", "--skills", "--apply")
        for mode in ("preview", "apply"):
            call(script, "update", self.root, *(["--apply"] if mode == "apply" else []))
        self.assertIn("--configuration", call(installed/"kit.py", "publish", "build", "--help"))
        self.assertIn("publish build", (installed/"Skills/unreal-dev/SKILL.md").read_text(encoding="utf8"))
        for module in ("package_inputs", "package_build", "package_process"):
            self.assertEqual(sha(MODULE/(module+".py")), sha(installed/f"Modules/Unreal/{module}.py"))
        self.assertIn("--resolution", call(installed/"kit.py", "qa", "--help"))

    def test_review_resolution_is_observed_separately(self):
        self.assertEqual(qa.resolution("1920x1080"), (1920, 1080))
        for bad in ("0x720", "1920x-1", "90000x500", "1280x720 -foo"):
            with self.assertRaises(ValueError):
                qa.resolution(bad)
        result = qa.dimensions((1920, 1080), dict(identity={"size": "X=1920 Y=1080"},
                              paths=[dict(recording=dict(width=1280, height=720))]))
        self.assertEqual(result["viewport"], "1920x1080")
        self.assertEqual(result["recordings"], ["1280x720"])
        self.assertTrue(result["mismatch"])
        self.assertIsNone(qa.dimensions((1280, 720), {})["viewport"])
