"""Independent controls for dependency and adapter identities in installed projects."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_unreal_publish import MODULE, ROOT, write

sys.path.insert(0, str(MODULE))
import package_inputs as inputs
import qa


class Identity(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="Plain project ")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()

    def test_installed_pinned_adapter_separates_review_sizes(self):
        project = write(self.root/"Example.uproject", dict(FileVersion=3, EngineAssociation="5.9",
                        Plugins=[dict(Name="AgentQA", Enabled=True)]))
        plugin = self.root/"Plugins/AgentQA"
        descriptor = write(plugin/"AgentQA.uplugin", dict(FileVersion=3, VersionName="1.1.0"))
        write(self.root/"QA/Paths.json", {})
        helpers = {}
        for rel in qa.TOOLS:
            data = b'{}' if rel.endswith(".json") else b"# synthetic\n"
            if rel == "Tools/agentqa.py":
                data = b"""from pathlib import Path
import json,sys
if '--check' in sys.argv:
    raise SystemExit(0)
assert sys.argv[1:]==['42','Example','Game','--suite','first-playable','--role','developer']
p=Path.cwd()/'Saved/AgentQA/synthetic/report.json'
p.parent.mkdir(parents=True)
item=dict(pid=42,id='run1',status='pass',report=str(p),identity=dict(size='X=1920 Y=1080'))
p.write_text(json.dumps(dict(item,paths=[dict(recording=dict(width=1280,height=720))])))
print(json.dumps(item))
"""
            write(plugin/rel, data)
            helpers[rel] = hashlib.sha256(data).hexdigest()
        write(plugin/"AgentContext/Install.json", dict(schema=1, plugin="AgentQA", files=helpers))
        subprocess.run([sys.executable, "-B", ROOT/"Shared/kit.py", "setup", self.root, "--entry", "--apply"],
                       check=True, capture_output=True, cwd=self.root, timeout=45)
        tool = self.root/"Agent Kit/Shared/kit.py"
        result = subprocess.run([sys.executable, "-B", tool, "qa", "first-playable", "--pid", "42", "--apply"],
                                capture_output=True, cwd=self.root, timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)
        review = json.loads(result.stdout)["kitReview"]
        self.assertIsNone(review["requested"])
        self.assertEqual(review["viewport"], "1920x1080")
        self.assertEqual(review["recordings"], ["1280x720"])
        self.assertTrue(review["mismatch"])
        write(descriptor, dict(FileVersion=3, VersionName="9.9.9"))
        self.assertIsNone(qa.provider(self.root, project))
        write(descriptor, dict(FileVersion=3, VersionName="1.1.0"))
        write(plugin/"Tools/qa_suite.py", b"changed")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            qa.provider(self.root, project)

    def test_git_revision_is_local_and_exact(self):
        commit = "c"*40
        with patch("subprocess.check_output", side_effect=[commit.encode(), b" M Source/F.cpp\0"]) as git:
            state = inputs.provider_state(self.root, "git", commit, ["Source"])
        self.assertTrue(state["dirty"])
        self.assertEqual(state["revision"], commit)
        self.assertEqual([item.args[0][4] for item in git.call_args_list], ["rev-parse", "status"])
        with patch("subprocess.check_output", return_value=commit.encode()):
            with self.assertRaisesRegex(ValueError, "HEAD"):
                inputs.provider_state(self.root, "git", "d"*40, [])

    def test_declared_engine_plugin_and_transitive_dependency(self):
        engine = self.root/"UE/Engine"
        spec = dict(Plugins=[dict(Name="Example", Enabled=True)])
        write(engine/"Plugins/Example/Example.uplugin", dict(Plugins=[dict(Name="Required", Enabled=True)]))
        with self.assertRaisesRegex(ValueError, "Required"):
            inputs.plugin_inputs(self.root, engine, spec, [])
        write(engine/"Plugins/Required/Required.uplugin", {})
        self.assertEqual(set(inputs.plugin_inputs(self.root, engine, spec, [])), {"example", "required"})

    def test_reject_mismatched_report_identity(self):
        path = write(self.root/"Saved/AgentQA/Example/report.json", dict(id="old", pid=12, identity={}))
        result = dict(id="new", pid=12, identity={}, report=str(path))
        with self.assertRaisesRegex(ValueError, "identity"):
            qa.review_result(self.root, 12, (1920,1080), json.dumps(result))
