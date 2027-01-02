"""Regression coverage for engine failures and source declaration boundaries."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from test_unreal_publish import MODULE, write

sys.path.insert(0, str(MODULE))
import package_process
import package_inputs


class Guards(unittest.TestCase):
    def test_first_engine_failure_precedes_misleading_exit_label(self):
        with tempfile.TemporaryDirectory(prefix="Engine log ") as temp:
            root = Path(temp)
            script = ("print('A conflicting instance of UnrealBuildTool is already running.');"
                      "print('AutomationTool exiting with ExitCode=10 (Error_SDKNotFound)');"
                      "raise SystemExit(10)")
            with self.assertRaisesRegex(ValueError, "conflicting instance"):
                package_process.execute([sys.executable, "-c", script], root, root/"log", 15)
            self.assertIn("Error_SDKNotFound", (root/"log").read_text())

    def test_private_file_and_generated_directory_cannot_be_declared(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("Source/Bad/.env", "Source/Keys/credentials.json", "Config/Auth.ini",
                         "Config/Provider.yaml", "Plugins/Foo/Secrets/token.txt"):
                path = write(root/name, b'{"api_key":"example"}')
                with self.assertRaisesRegex(ValueError, "credential"):
                    package_inputs.safe_input(path)
            with self.assertRaises(ValueError):
                package_inputs.relative(root, "Content/../Publish/Windows")
            with self.assertRaises(ValueError):
                package_inputs.relative(root, "Plugins/Test/Intermediate/obj")

    def test_safe_batch_arguments(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            script = write(root/"build.bat", b"@echo off\nexit /b 0\n")
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                package_process.execute([str(script), "-Project=App&copy"], root, root/"build.log", 10)
