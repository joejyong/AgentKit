"""Check what a project can find through its installed rules and checkpoint."""
from pathlib import Path
import os
import shutil
from unittest.mock import patch
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parent / "Shared"


class Delivery(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="Kit delivery ")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.kit = self.root / "Agent Kit"
        self.shared = self.kit / "Shared"
        self.install()

    def cli(self, script, *args):
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", script, *args],
            cwd=self.root, capture_output=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def install(self):
        self.cli(SOURCE / "kit.py", "setup", self.root, "--entry", "--apply")

    def guide(self, path):
        return (self.shared / path).read_text(encoding="utf-8")

    def test_resume_check_upgrades_only_the_standard_entry(self):
        entry = self.root / "AGENTS.md"
        current = entry.read_bytes()
        self.assertEqual(current.count(b"24 hours"), 1)
        self.assertIn(b"#check-for-agent-kit-updates", current)
        old = b"\r\n".join(line for line in current.splitlines() if b"24 hours" not in line)
        old = old.replace(b"\r\n\r\n<!-- Agent Kit end -->", b"\r\n<!-- Agent Kit end -->")
        prefix = b"\xef\xbb\xbf# Local policy\r\n"
        suffix = b"\r\nKeep this instruction.\r\n"
        entry.write_bytes(prefix + old + suffix)
        self.install()
        migrated = entry.read_bytes()
        self.assertTrue(migrated.startswith(prefix) and migrated.endswith(suffix))
        self.assertEqual(migrated.count(b"24 hours"), 1)
        self.install()
        self.assertEqual(entry.read_bytes(), migrated)
        custom = prefix + old.replace(b"## Agent Kit", b"## Custom policy") + suffix
        entry.write_bytes(custom)
        self.install()
        self.assertEqual(entry.read_bytes(), custom)
        self.assertIn("## Check for Agent Kit updates", self.guide("Start Here.md"))

    def test_newer_matching_source_recommends_upgrade_without_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            newer = Path(folder) / "Shared"
            shutil.copytree(SOURCE, newer)
            installed = self.guide("VERSION").strip()
            major, minor, _ = map(int, installed.split("."))
            available = f"{major}.{minor + 1}.0"
            (newer / "VERSION").write_text(available + "\n", encoding="utf-8")
            with patch.dict(os.environ, AGENT_KIT_SOURCE=folder):
                rules = self.cli(self.shared / "kit.py", "rules")
                self.assertIn(f"Upgrade recommended: {installed} -> {available}", rules)
                preview = self.cli(newer / "kit.py", "setup", self.root)
                self.assertIn(f"Upgrade recommended: {installed} -> {available}", preview)
                self.assertEqual(self.guide("VERSION").strip(), installed)
                self.cli(newer / "kit.py", "update", self.root, "--apply")
                self.assertNotIn("Upgrade recommended", self.cli(self.shared / "kit.py", "rules"))
                self.cli(self.shared / "kit.py", "check")

    def test_visual_review_distinguishes_evidence_and_requested_outputs(self):
        required = self.cli(self.shared / "kit.py", "rules").split("\nREQUIRED\n")[1].split("\nRECOMMENDED")[0]
        self.assertIn("Core/Testing.md", required)
        self.assertIn("inspect visible changes", required.lower())
        testing = self.guide("Core/Testing.md").lower()
        self.assertNotIn("present comparable captures to the user", testing)
        for term in ("runnable", "failure evidence", "diagnostic", "presentation", "requested",
                     "review agreement", "independent", "approval pending"):
            with self.subTest(term=term):
                self.assertIn(term, testing)
        self.assertIn("Testing.md#visual-verification-and-presentation", self.guide("Core/Review.md"))

    def test_checkpoint_survives_setup_and_routes_to_the_active_task(self):
        docs = self.kit / "Documentation"
        checkpoint = docs / "AgentHandover.md"
        task = docs / "Tasks/Export.md"
        task.write_text("# Export\n\n## State\n\nParent v7. Retest Save with python check_save.py.\n",
                        encoding="utf-8")
        with checkpoint.open("a", encoding="utf-8") as page:
            page.write("\n[Resume export](Tasks/Export.md#state)\n")
        records = (self.kit / "Project.json", checkpoint, task)
        before = {path: path.read_bytes() for path in records}
        self.install()
        self.assertEqual(before, {path: path.read_bytes() for path in records})
        self.cli(self.shared / "kit.py", "rules", "--verify")
        self.cli(self.shared / "kit.py", "check")
        rules = self.cli(self.shared / "kit.py", "rules")
        self.assertIn("phase boundary", rules.lower())
        self.assertIn("Core/Work.md", rules)
        self.assertIn("Work.md#phase-boundaries", self.guide("Core/Context.md"))
        state = self.guide("Core/Templates/Task.md").split("## State")[1].split("## Decisions")[0].lower()
        for term in ("brief", "baseline", "scope", "files", "tests", "authorised"):
            with self.subTest(term=term):
                self.assertIn(term, state)

    def test_team_size_applies_before_assigning_work(self):
        self.assertIn("Core/Delegation.md", self.guide("Start Here.md"))
        self.assertIn("solo", self.guide("Start Here.md").lower())
        delegation = self.guide("Core/Delegation.md").lower()
        for term in ("solo", "spawn", "test runners", "parallel", "file", "lead", "integration", "blockers"):
            with self.subTest(term=term):
                self.assertIn(term, delegation)


if __name__ == "__main__":
    unittest.main()
