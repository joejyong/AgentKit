import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ProjectDependencies(unittest.TestCase):
    def test_explicit_plugin_paths_belong_to_the_project(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            descriptor = root / "Example.uproject"
            descriptor.write_text(json.dumps({"AdditionalPluginDirectories": ["Plugins"]}), encoding="utf-8")
            (root / "Plugins").mkdir()
            subprocess.run([sys.executable, "-B", "Shared/kit.py", "setup", root,
                            "--entry", "--apply"], check=True, capture_output=True)
            for path, valid in [("../Local", False), ("Missing", False), ("Plugins", True)]:
                with self.subTest(path=path):
                    descriptor.write_text(json.dumps({"AdditionalPluginDirectories": [path]}), encoding="utf-8")
                    result = subprocess.run([sys.executable, "-B", "Agent Kit/Shared/kit.py", "check"],
                                            cwd=root, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0 if valid else 1, result.stdout + result.stderr)
                    if not valid:
                        self.assertIn("AdditionalPluginDirectories", result.stdout)
