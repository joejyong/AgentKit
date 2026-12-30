"""Exercise the release ZIP through cmd.exe in disposable projects."""
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
import zipfile

import build


@unittest.skipUnless(os.name == "nt", "Windows command launcher")
class WindowsSetup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, cls.payload = build.build()
        cls.name, cls.package = build.windows_package(cls.manifest, cls.payload)

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="Kit & setup! ")))
        self.source = self.root / "Extract here"
        with zipfile.ZipFile(io.BytesIO(self.package)) as archive:
            self.assertEqual(archive.namelist(), [build.LAUNCHER, self.manifest["asset"]])
            self.assertEqual(archive.read(self.manifest["asset"]), self.payload)
            archive.extractall(self.source)
        self.target = self.root / "Project with spaces"
        self.target.mkdir()

    def launch(self, args="", answer="", success=True, **environment):
        launcher = self.source / build.LAUNCHER
        result = subprocess.run(
            f'cmd.exe /d /s /c ""{launcher}" {args}"',
            cwd=self.root, input=answer, capture_output=True, text=True,
            env=dict(os.environ, AGENT_KIT_STATE_DIR=str(self.root / "state"), **environment),
            encoding="utf-8", errors="replace", timeout=45,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode == 0, success, output)
        return output

    def test_double_click(self):
        choice = "\n" if (build.ROOT / "Shared/Tools/edition.py").exists() else ""
        self.launch(answer=choice + "n\n\n")
        self.assertEqual(len(list(self.source.iterdir())), 2)
        self.assertIn("installed and verified", self.launch(answer=choice + "y\n\n"))
        self.assertIn("Agent Kit begin", (self.source / "AGENTS.md").read_text())
        config = json.loads((self.source / "Agent Kit/Project.json").read_bytes())
        self.assertEqual(config["sourceControl"], "none")
        files = [p for p in self.source.rglob("*") if p.is_file()]
        before = {p: p.read_bytes() for p in files}
        self.assertIn("Applied 0 Kit file(s)", self.launch("--apply"))
        self.assertEqual(before, {p: p.read_bytes() for p in self.source.rglob("*") if p.is_file()})

    def test_agent_profiles_and_existing_instructions(self):
        for profile, provider in (("git", "git"), ("perforce", "perforce")):
            with self.subTest(profile=profile):
                project = self.target / profile
                project.mkdir()
                entry = project / "AGENTS.md"
                original = b"\xef\xbb\xbf# Local rules\r\nKeep this.\r\n"
                if profile == "git":
                    original += b"Read Agent Kit/Shared/Start Here.md\r\n"
                entry.write_bytes(original)
                args = f'--target "{project}" --profile {profile}'
                self.launch(args + " --preview")
                self.assertEqual(list(project.iterdir()), [entry])
                self.assertEqual(entry.read_bytes(), original)
                self.assertIn("installed and verified", self.launch(args + " --apply"))
                self.assertTrue(entry.read_bytes().startswith(original))
                if profile == "git":
                    self.assertEqual(entry.read_bytes(), original)
                else:
                    self.assertEqual(entry.read_bytes().count(b"<!-- Agent Kit begin -->"), 1)
                config = json.loads((project / "Agent Kit/Project.json").read_bytes())
                self.assertEqual(config["sourceControl"], provider)
                self.assertFalse((self.source / "Agent Kit").exists())

    def test_conflict_and_archive_failures(self):
        entry = self.target / "AGENTS.md"
        original = b"<!-- Agent Kit begin -->"
        entry.write_bytes(original)
        args = f'--target "{self.target}" --apply'
        self.assertIn("Ambiguous Agent Kit", self.launch(args, success=False))
        archive = self.source / self.manifest["asset"]
        archive.write_bytes(self.payload + b"x")
        self.assertIn("Checksum mismatch", self.launch(args, success=False))
        archive.unlink()
        self.assertIn("Extract both files", self.launch(args, success=False))
        self.assertEqual(list(self.target.iterdir()), [entry])
        self.assertEqual(entry.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
