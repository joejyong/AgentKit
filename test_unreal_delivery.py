"""Resolve installed discovery entries and inspect the guidance they actually expose."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote


SOURCE = Path(__file__).resolve().parent / "Shared"


class UnrealDelivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory(prefix="Kit visual review ")
        cls.addClassCleanup(scratch.cleanup)
        cls.root = Path(scratch.name).resolve()
        cls.shared = cls.root / "Agent Kit/Shared"
        subprocess.run(
            [sys.executable, "-I", "-B", SOURCE / "kit.py", "setup", cls.root,
             "--profile", "unreal-perforce", "--entry", "--skills", "--apply"],
            cwd=cls.root, check=True, stdout=subprocess.PIPE, timeout=30,
        )

    def follow(self, page, link):
        self.assertIn(f"({link})", page.read_text(encoding="utf-8"))
        target = (page.parent / unquote(link.split("#")[0])).resolve()
        self.assertTrue(target.is_relative_to(self.shared) and target.is_file(), target)
        return target

    def workflow(self, role):
        selector = self.root / ".agents/skills" / role / "SKILL.md"
        return self.follow(selector, f"../../../Agent%20Kit/Shared/Skills/{role}/SKILL.md")

    def test_first_build_has_visible_outcomes_in_the_brief(self):
        start = self.follow(self.workflow("unreal-dev"), "references/start.md")
        paths = self.follow(start, "../../../Modules/Unreal/Paths.md#visual-direction")
        brief = paths.read_text(encoding="utf-8").lower().split("## choose paths")[0]
        for term in ("## visual direction", "safe areas", "camera", "motion", "lighting", "exposure",
                     "focus", "background", "contrast", "control states", "entry", "main view", "detail"):
            with self.subTest(term=term):
                self.assertIn(term, brief)
        self.assertIn("Figma is optional", start.read_text(encoding="utf-8"))

    def test_revision_uses_the_exact_parent_and_existing_approvals(self):
        dev = self.workflow("unreal-dev")
        self.follow(dev, "../../Core/Work.md#phase-boundaries")
        update = dev.read_text(encoding="utf-8").lower().split("## update project")[1].split("## refactor")[0]
        for term in ("exact parent", "approved feedback", "reproduce", "preserve"):
            with self.subTest(term=term):
                self.assertIn(term, update)

    def test_package_checks_keep_visual_verification_and_human_approval(self):
        for role in ("unreal-dev", "unreal-qa"):
            with self.subTest(role=role):
                guide = self.follow(self.workflow(role), "../../Modules/Unreal/Testing.md")
                text = guide.read_text(encoding="utf-8").lower()
                self.assertNotIn("show comparable captures", text)
                self.assertIn("target resolution", text)
                self.assertIn("matching source", text)
                self.follow(guide, "../../Core/Testing.md#visual-verification-and-presentation")

    def test_installed_handoff_and_review_reach_the_same_evidence_guide(self):
        paths = self.follow(self.workflow("unreal-dev"), "../../Modules/Unreal/Paths.md#handoff")
        qa = self.workflow("unreal-qa")
        build = self.follow(qa, "references/build.md")
        route = "Testing.md#review-developer-evidence"
        guide = self.follow(paths, route)
        self.assertEqual(guide, self.follow(qa, "../../Modules/Unreal/" + route))
        self.assertEqual(guide, self.follow(build, "../../../Modules/Unreal/" + route))
        sections = guide.read_text(encoding="utf-8").split("\n## ")
        anchors = {s.partition("\n")[0].lower().replace(" ", "-"): s.partition("\n")[2]
                   for s in sections[1:]}
        self.assertTrue(anchors.get(route.partition("#")[2], "").strip(), "Empty or missing section")

    def test_brief_development_and_review_link_to_one_control_check(self):
        dev = self.workflow("unreal-dev")
        pages = [self.follow(dev, "references/start.md"),
                 self.follow(dev, "references/interaction.md"),
                 self.follow(self.workflow("unreal-qa"), "references/build.md")]
        path = "../../../Modules/Unreal/Testing.md#check-review-controls"
        for page in pages:
            with self.subTest(page=page.name):
                guide = self.follow(page, path)
                text = guide.read_text(encoding="utf-8")
                body = text.partition("\n## Check review controls\n")[2].split("\n## ")[0]
                self.assertTrue(body.strip(), "Control check is missing or empty")

    def test_qa_preserves_required_evidence_and_respects_team_size(self):
        qa = self.workflow("unreal-qa")
        selector = self.root / ".agents/skills/unreal-qa/SKILL.md"
        self.assertNotIn("with specialist agents", selector.read_text(encoding="utf-8"))
        self.follow(qa, "../../Core/Delegation.md#team-size-and-ownership")
        team = self.follow(qa, "references/team.md")
        self.assertIn("solo", team.read_text(encoding="utf-8").lower())
        build = self.follow(qa, "references/build.md")
        text = build.read_text(encoding="utf-8").lower()
        for term in ("key frames", "failures", "review agreement", "side-by-side", "target resolution"):
            with self.subTest(term=term):
                self.assertIn(term, text)
        self.assertNotIn("for a new prototype, show a timed walkthrough", text)


if __name__ == "__main__":
    unittest.main()
