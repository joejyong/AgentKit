"""The review index belongs to each project. Upgrades never take over its notes."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SOURCE=Path(__file__).resolve().parent/"Shared/kit.py"


class QAHome(unittest.TestCase):
    def test_workspace_rule_and_review_route(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name).resolve()
            kit=root/"Agent Kit"
            shared=kit/"Shared"
            doc=kit/"Documentation"
            def call(tool,*args):
                p=subprocess.run([sys.executable,"-B",tool,*args],cwd=root,capture_output=True,text=True,timeout=60)
                self.assertEqual(p.returncode,0,p.stdout+p.stderr)
                return p.stdout
            call(SOURCE,"setup",root,"--entry","--unreal","on","--skills","--apply")
            index=doc/"QA/README.md"
            self.assertTrue(index.is_file())
            self.assertIn("QA/README.md",(doc/"AgentHandover.md").read_text())
            text=index.read_text(encoding="utf8").lower()
            for phrase in ("acceptance.md","lead-review.md","test inventory","latest review","outstanding",
                           "qa/paths.json","tests/","saved/agentqa/","decision","evidence"):
                self.assertIn(phrase,text)
            for name in ("unreal-dev","unreal-qa"):
                skill=(shared/"Skills"/name/"SKILL.md").read_text(encoding="utf8")
                self.assertIn("Documentation/QA/README.md",skill)
                self.assertIn("in place",skill.lower())
            guide=(shared/"Modules/Unreal/Testing.md").read_text(encoding="utf8").lower()
            for phrase in ("present","away","in place","explicit permission","duplicate","blocked","cleanup","worktree"):
                self.assertIn(phrase,guide)
            self.assertIn("in place",call(shared/"kit.py","rules").lower())
            index.write_text("# Custom QA\n\nReviewer note.\n")
            review=index.with_name("Lead-review.md")
            review.write_text("---\nsensitivity: private\n---\n\n# Review\n\nRestricted.")
            before={p:p.read_bytes() for p in (index,review,doc/"AgentHandover.md")}
            call(SOURCE,"update",root,"--apply")
            self.assertEqual(before,{p:p.read_bytes() for p in before})
            call(shared/"kit.py","check")
            self.assertFalse((root/"QA").exists())

    def test_upgrade_keeps_existing_locations_until_owner_moves_review(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name).resolve()
            (root/"QA").mkdir()
            legacy=root/"QA/Acceptance.md"
            legacy.write_text("Prior acceptance")
            def run(*args):
                return subprocess.run([sys.executable,"-B",SOURCE,*args],capture_output=True,check=True,text=True).stdout
            run("setup",root,"--entry","--unreal","off","--apply")
            doc=root/"Agent Kit/Documentation"
            self.assertFalse((doc/"QA/README.md").exists())
            checkpoint=doc/"AgentHandover.md"
            checkpoint.write_text("# Custom\n\nKeep this checkpoint.\n")
            before=checkpoint.read_bytes()
            args=["update",root,"--unreal","on"]
            self.assertIn("Acceptance.md",run(*args))
            self.assertEqual(before,checkpoint.read_bytes())
            run(*args,"--apply")
            self.assertTrue(checkpoint.read_bytes().startswith(before))
            self.assertIn("QA/README.md",checkpoint.read_text())
            self.assertEqual(legacy.read_text(),"Prior acceptance")
            self.assertFalse((doc/"QA/Acceptance.md").exists())
