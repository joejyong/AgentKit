"""Check the workflow on a clean installed project without launching a real application."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent


class DesktopTesting(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Kit desktop ")
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()
        self.shared = self.project / "Agent Kit/Shared"

    def cli(self, *args, source=False):
        toolkit = ROOT / "Shared" if source else self.shared
        return subprocess.check_output([sys.executable, "-I", "-B", "-X", "utf8", toolkit / "kit.py", *args],
                                       cwd=self.project, encoding="utf-8", timeout=30)

    def test_installed_guidance_before_an_unattended_run(self):
        self.cli("setup", self.project, "--entry", "--apply", source=True)
        before = (self.shared.parent / "Project.json").read_bytes()
        required = self.cli("rules").split("\nREQUIRED\n", 1)[1].split("\nRECOMMENDED\n", 1)[0].lower()
        for concept in ("deterministic replay", "offscreen", "present", "away"):
            with self.subTest(concept=concept):
                self.assertIn(concept, required)
        guide = (self.shared / "Core/Testing.md").read_text(encoding="utf-8").lower()
        for concept in ("present (default)", "away", "one run", "human input", "physical touchscreen",
                        "foreground", "defer", "continue", "offscreen", "deterministic replay"):
            with self.subTest(concept=concept):
                self.assertIn(concept, guide)
        self.assertNotIn('"away"', before.decode().lower())
        self.cli("rules", "--verify")
        self.cli("check")
        self.assertEqual((self.shared.parent / "Project.json").read_bytes(), before)
