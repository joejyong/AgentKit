"""The launcher requests the viewport. Only the verified adapter supplies observations."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from test_unreal_publish import MODULE, write

sys.path.insert(0, str(MODULE))
import publish
import qa


class Viewport(unittest.TestCase):
    def test_default_and_override_through_existing_launcher(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            project = write(root/"App.uproject", dict(FileVersion=3, EngineAssociation="5.9"))
            write(root/"QA/Paths.json", {})
            write(root/"Publish/Windows/Build.json", {"configuration": "Development"})
            adapter = root/"agentqa.py"
            child = Mock(pid=523)
            def launch(actual, selected, args, *, owned):
                self.assertEqual((actual, selected), (root, project))
                self.assertIn("--test", args)
                self.assertNotIn("--foreground", args)
                self.assertIn("--arg=-RenderOffscreen", args)
                self.assertIn("--arg=-ExecCmds=r.SetRes "+wanted+"w", args)
                owned.append(child)
            def invoke(command, **kwargs):
                self.assertNotIn("--resolution", command)
                result = dict(pid=523, identity=dict(size="X=1280 Y=720"))
                return subprocess.CompletedProcess(command, 0, json.dumps(result).encode())
            with (patch.object(qa, "provider", return_value=adapter),
                  patch.object(qa, "active_session", return_value=root),
                  patch.object(publish, "run", side_effect=launch) as launcher,
                  patch.object(qa.subprocess, "run", side_effect=invoke),
                  patch.object(sys, "platform", "win32")):
                for wanted, params in (("1280x720", []), ("1920x1080", ["--resolution", "1920x1080"])):
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        code = qa.run(root, project, ["first-playable", "--apply", *params])
                    self.assertEqual(code, 0)
                    result = json.loads(output.getvalue())
                    self.assertEqual(result["kitReview"]["requested"], wanted)
                    self.assertEqual(result["kitReview"]["viewport"], "1280x720")
                    self.assertEqual(result["kitReview"]["mismatch"], bool(params))
                self.assertEqual(launcher.call_count, 2)
                with self.assertRaises(ValueError):
                    qa.run(root, project, ["first-playable", "--pid", "1", "--resolution", "1920x1080"])
                self.assertEqual(launcher.call_count, 2)
