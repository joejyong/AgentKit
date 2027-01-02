"""Opt-in guidance belongs to the project, independently of global preferences."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest


class WritingDefault(unittest.TestCase):
    def test_bundled_profiles_and_explicit_override(self):
        shared=Path(__file__).parent.resolve()/"Shared"
        for file in (shared/"Installer/Profiles").glob("*.json"):
            with self.subTest(profile=file.name):
                self.assertEqual(json.loads(file.read_bytes())["rules"]["writing"],"off")
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory)
            for enabled in (False,True):
                root=base/str(enabled)
                root.mkdir()
                config=json.loads((shared/"Installer/Profiles/minimal.json").read_bytes())
                config["rules"]["writing"]="required" if enabled else "off"
                path=base/"settings.json"
                path.write_text(json.dumps(config))
                for command in (["setup",root,"--entry","--config",path,"--apply"],["update",root,"--apply"]):
                    subprocess.run([sys.executable,"-B",shared/"kit.py",*command],capture_output=True,check=True)
                self.assertEqual((root/"Agent Kit/Shared/Modules/Writing/README.md").exists(),enabled)
                self.assertEqual(json.loads((root/"Agent Kit/Project.json").read_bytes())["rules"]["writing"],config["rules"]["writing"])
