"""Check the test routes an installed Unreal developer and reviewer actually receive."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parent / "Shared"
GUIDE = "Modules/Unreal/Testing.md"


class UnrealTesting(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="Kit test routes ")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.shared = self.root / "Agent Kit/Shared"

    def run_kit(self, *args, source=False, code=0):
        folder = SOURCE if source else self.shared
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", folder / "kit.py", *args],
            cwd=self.root, capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=30,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code, output)
        self.assertNotIn("Traceback", output)
        return output

    def install_unreal(self):
        self.run_kit("setup", self.root, "--profile", "unreal-perforce", "--entry", "--skills",
                     "--apply", source=True)

    def test_engine_profile_sets_and_explains_the_required_rule(self):
        self.install_unreal()
        required = self.run_kit("rules").split("\nREQUIRED\n", 1)[1].split("\nRECOMMENDED\n", 1)[0]
        self.assertIn("Core/Testing.md", required)
        self.assertIn(GUIDE, required)
        self.assertIn("focused", required.lower())
        profile = json.loads((SOURCE / "Installer/Profiles/unreal-perforce.json").read_bytes())
        self.assertEqual(profile["rules"].get("testFirst"), "required")
        self.run_kit("rules", "--verify")
        self.run_kit("check")

    def test_both_installed_workflows_lead_to_the_same_testing_guides(self):
        self.install_unreal()
        for role in ("unreal-dev", "unreal-qa"):
            with self.subTest(role=role):
                entry = self.root / ".agents/skills" / role / "SKILL.md"
                workflow = self.shared / "Skills" / role / "SKILL.md"
                self.assertIn(f"Shared/Skills/{role}/SKILL.md", entry.read_text(encoding="utf-8"))
                text = workflow.read_text(encoding="utf-8")
                for target in ("Core/Testing.md", GUIDE):
                    self.assertIn(f"(../../{target})", text)
                    self.assertTrue((workflow.parent / "../.." / target).is_file())
        guide = self.shared / GUIDE
        self.assertTrue(guide.is_file(), "Missing installed Unreal testing guidance")
        contents = guide.read_text(encoding="utf-8").lower()
        for term in ("focused", "milestone", "full automation", "package", "user approval", "baseline"):
            self.assertIn(term, contents)

    def test_missing_engine_guidance_is_reported_before_work(self):
        self.install_unreal()
        path = self.shared / GUIDE
        self.assertTrue(path.is_file(), "The active module must ship the testing guide")
        path.unlink()
        self.assertIn(GUIDE, self.run_kit("rules", "--verify", code=2))
        self.assertIn(GUIDE, self.run_kit("check", code=1))

    def test_engine_disabled_keeps_only_the_shared_standard(self):
        self.run_kit("setup", self.root, "--unreal", "off", "--entry", "--apply", source=True)
        rules = self.run_kit("rules")
        self.assertIn("Core/Testing.md", rules)
        self.assertNotIn(GUIDE, rules)
        self.assertFalse((self.shared / GUIDE).exists())
        self.run_kit("rules", "--verify")
        self.run_kit("check")


if __name__ == "__main__":
    unittest.main()
