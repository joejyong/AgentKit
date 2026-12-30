"""Exercise the testing standard through the same installer and CLI used by consumers."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parent / "Shared"


class TestingPolicy(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="Kit testing policy ")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.project = self.root / "Consumer"
        self.project.mkdir()
        self.kit = self.project / "Agent Kit"
        self.settings = self.kit / "Project.json"

    def cli(self, *args, source=False, code=0):
        folder = SOURCE if source else self.kit / "Shared"
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", folder / "kit.py", *args],
            cwd=self.project, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=30,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code, output)
        self.assertNotIn("Traceback", output)
        return output

    def install(self):
        return self.cli("setup", self.project, "--entry", "--apply", source=True)

    def assert_required(self, output):
        required = output.split("\nREQUIRED\n", 1)[1].split("\nRECOMMENDED\n", 1)[0]
        self.assertIn("Red-Green-Refactor", required)
        self.assertIn("Core/Testing.md", required)
        for action in ("fail", "reproduce", "baseline", "approval"):
            self.assertIn(action, required.lower())

    def test_all_profiles_route_an_agent_to_the_required_rule(self):
        for profile in sorted((SOURCE / "Installer/Profiles").glob("*.json")):
            with self.subTest(profile=profile.stem):
                p = self.root / profile.stem
                p.mkdir()
                self.cli("setup", p, "--profile", profile.stem, "--entry", "--apply", source=True)
                self.kit = p / "Agent Kit"
                self.assert_required(self.cli("rules"))
                self.assertEqual(json.loads((self.kit / "Project.json").read_bytes())["rules"]["testFirst"],
                                 "required")
                self.assertIn("Core/Testing.md", (self.kit / "Shared/Start Here.md").read_text(encoding="utf-8"))
                self.assertTrue((self.kit / "Shared/Core/Testing.md").is_file())
                self.cli("rules", "--verify")
                self.cli("check")

    def test_existing_projects_gain_the_rule_without_rewriting_local_settings(self):
        self.install()
        legacy = json.loads(self.settings.read_bytes())
        legacy["rules"].pop("testFirst", None)
        legacy["localRules"].append(dict(id="testing", when="Local tests", level="required",
                                         instruction="Retain the project fixture."))
        before = json.dumps(legacy, indent=4).encode()
        self.settings.write_bytes(before)
        self.install()
        output = self.cli("rules")
        self.assert_required(output)
        self.assertIn("Retain the project fixture.", output)
        self.cli("check")
        self.assertEqual(self.settings.read_bytes(), before)

    def test_weaker_setting_is_rejected_without_writes(self):
        self.install()
        config = json.loads(self.settings.read_bytes())
        for weaker in ("off", "recommended"):
            with self.subTest(weaker=weaker):
                config["rules"]["testFirst"] = weaker
                before = json.dumps(config).encode()
                self.settings.write_bytes(before)
                result = self.cli("rules", "--verify", code=2)
                self.assertIn("requires testFirst", result)
                self.assertEqual(self.settings.read_bytes(), before)

    def test_missing_guide_fails_startup(self):
        self.install()
        guide = self.kit / "Shared/Core/Testing.md"
        self.assertTrue(guide.is_file(), "The installed Kit has no testing guide.")
        guide.unlink()
        self.assertIn("Core/Testing.md", self.cli("rules", "--verify", code=2))
        self.assertIn("Core/Testing.md", self.cli("check", code=1))

    def test_submission_names_the_review_that_still_needs_a_person(self):
        self.install()
        (self.project / "test_example.py").write_text("# Example\n", encoding="utf-8")
        output = self.cli("check", "--submit", "--files", "test_example.py")
        self.assertIn("Test evidence", output)
        self.assertIn("approval", output)
        self.assertIn("does not verify test order", output)

    def test_review_and_handoff_preserve_the_original_failure(self):
        self.install()
        shared = self.kit / "Shared"
        review = (shared / "Core/Review.md").read_text(encoding="utf-8")
        correction = review.split("### When a test measures the wrong thing")[1].split("## Before publication")[0]
        self.assertNotIn("the owner can fix the check", correction)
        self.assertIn("user approval", correction.lower())
        self.assertIn("Testing.md#protect-the-test", correction)
        for path in ("Core/Work.md", "Core/Templates/Task.md", "Rules.md", "README.md"):
            with self.subTest(path=path):
                text = (shared / path).read_text(encoding="utf-8")
                self.assertIn("Testing.md", text)
        task = (shared / "Core/Templates/Task.md").read_text(encoding="utf-8")
        evidence = task.split("## Evidence")[1].split("## Closure")[0].lower()
        for step in ("failure", "baseline", "rerun", "approval"):
            self.assertIn(step, evidence)


if __name__ == "__main__":
    unittest.main()
