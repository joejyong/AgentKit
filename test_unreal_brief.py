"""Check what a new conversation can discover in an installed developer workflow."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote


class BriefProject(unittest.TestCase):
    def test_entry_points_and_question_scope(self):
        with tempfile.TemporaryDirectory(prefix="Kit brief ") as folder:
            root = Path(folder).resolve()
            source = Path(__file__).resolve().parent / "Shared/kit.py"
            subprocess.run([sys.executable, "-I", "-B", source, "setup", root, "--unreal", "on",
                            "--skills", "--entry", "--apply"], cwd=root, check=True,
                           stdout=subprocess.PIPE, timeout=30)
            selector = root / ".agents/skills/unreal-dev/SKILL.md"
            entry = selector.read_text(encoding="utf-8")
            self.assertIn("Brief Project", entry.split("\n---\n")[0])
            self.assertIn("Brief Project", (selector.parent / "agents/openai.yaml").read_text(encoding="utf-8"))
            link, = re.findall(r"\]\(([^)]+/SKILL\.md)\)", entry)
            skill = (selector.parent / unquote(link)).resolve()
            self.assertEqual(skill, root / "Agent Kit/Shared/Skills/unreal-dev/SKILL.md")
            body = skill.read_text(encoding="utf-8")
            brief = body.split("## Brief Project\n")[1].split("\n## ")[0]
            impact = body.split("## Update Project\n")[1].split("\n## ")[0]
            target = "(references/start.md#six-briefing-questions)"
            self.assertIn(target, brief)
            self.assertIn(target, impact)
            self.assertIn("stop", brief.lower())
            self.assertIn("impact", impact.lower())
            page = (skill.parent / "references/start.md").read_text(encoding="utf-8")
            table = page.split("## Six briefing questions\n")[1].split("\n## ")[0]
            rows = [line.split("|")[1:3] for line in table.splitlines() if line.startswith("| ")][2:]
            topics = {name.strip(): question.strip() for name, question in rows}
            self.assertEqual(len(rows), 6)
            self.assertEqual(set(topics), {"Experience", "Creative direction", "Interaction",
                                            "Content", "Engineering", "Delivery"})
            for name, question in topics.items():
                with self.subTest(area=name):
                    self.assertIn("?", question)
                    self.assertLess(len(question), 240)
            for term in ("2D", "3D", "audio", "silent"):
                self.assertIn(term, topics["Content"])
            self.assertNotIn("image plate", table.lower())
            self.assertNotIn("imageplate", table.lower())
            self.assertFalse(list(root.glob("*.uproject")))
            subprocess.run([sys.executable, "-I", "-B", root / "Agent Kit/Shared/kit.py", "check"],
                           cwd=root, check=True, stdout=subprocess.PIPE, timeout=30)

    def test_local_edits_to_either_developer_file_survive_setup(self):
        source = Path(__file__).resolve().parent / "Shared/kit.py"
        for rel in ("SKILL.md", "agents/openai.yaml"):
            with self.subTest(file=rel), tempfile.TemporaryDirectory(prefix="Local edits ") as folder:
                root = Path(folder).resolve()
                args = [sys.executable, "-I", "-B", source, "setup", root, "--entry", "--apply"]
                subprocess.check_output([*args, "--unreal", "on", "--skills"], cwd=root, timeout=30)
                selectors = root / ".agents/skills"
                target = selectors / "unreal-dev" / rel
                target.write_bytes(target.read_bytes() + b"\n# Local direction\n")

                def contents(folder):
                    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

                before = contents(root)
                result = subprocess.run([*args, "--skills"], cwd=root, capture_output=True, timeout=30)
                self.assertEqual(result.returncode, 2)
                self.assertIn(b"Preserve", result.stdout + result.stderr)
                self.assertEqual(contents(root), before)
                own = contents(selectors)
                subprocess.check_output(args, cwd=root, timeout=30)
                self.assertEqual(contents(selectors), own)
