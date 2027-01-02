"""Check the installed Unreal Dev route in a plain project."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class VisualReview(unittest.TestCase):
    def test_before_reuse_in_plain_consumer(self):
        with tempfile.TemporaryDirectory(prefix="Plain Unreal ") as folder:
            root = Path(folder)
            (root/"Sample.uproject").write_text(json.dumps(dict(FileVersion=3, EngineAssociation="5.9")))
            installer = Path(__file__).parent/"Shared/kit.py"
            subprocess.run([sys.executable, "-B", installer, "setup", root, "--entry", "--skills", "--apply"],
                           check=True, capture_output=True, timeout=45)
            shared = root/"Agent Kit/Shared"
            skill = shared/"Skills/unreal-dev/SKILL.md"
            guide = shared/"Modules/Unreal/Testing.md"
            link = "../../Modules/Unreal/Testing.md#visual-review-before-reuse"
            self.assertIn(link, skill.read_text(encoding="utf8"))
            self.assertEqual((skill.parent/link.split("#")[0]).resolve(), guide.resolve())
            section = guide.read_text(encoding="utf8").split("## Visual review before reuse\n", 1)[1]
            section = section.split("\n## ", 1)[0].lower()
            for phrase in ("working path", "approved design", "intended viewport", "awkward",
                           "first interaction", "in motion", "settled", "cancellation", "endpoint",
                           "hold", "recheck", "revision", "expected", "observed", "evidence",
                           "exact candidate", "agent qa", "dt core", "rendered", "owner"):
                self.assertIn(phrase, section)
            self.assertFalse((root/"Plugins").exists())
