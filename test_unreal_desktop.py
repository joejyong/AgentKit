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

    def test_replay_routes_for_both_roles(self):
        self.cli("setup", self.project, "--entry", "--profile", "unreal-perforce",
                 "--skills", "--apply", source=True)
        required = self.cli("rules").split("\nREQUIRED\n", 1)[1].split("\nRECOMMENDED\n", 1)[0]
        self.assertIn("Modules/Unreal/Testing.md#unattended-replay", required)
        for role in ("unreal-dev", "unreal-qa"):
            text = (self.shared / "Skills" / role / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("Testing.md#unattended-replay", text)
        text = (self.shared / "Modules/Unreal/Testing.md").read_text(encoding="utf-8").lower()
        for word in ("## unattended replay", "journeyreplay", "-renderoffscreen", "virtual", "foreground",
                     "physical touchscreen", "zero", "timeout", "human", "core/testing.md#desktop-access"):
            self.assertIn(word, text)
        self.cli("check")
