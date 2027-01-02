"""Refresh only the needed project or component. Ignore unrelated broken imports."""
import subprocess
import sys
from unittest.mock import patch
import unittest
import tempfile
import json
from pathlib import Path

from test_context import SOURCE, write
sys.path[:0]=[str(SOURCE.parent/f) for f in ("Tools","Installer","Validation")]


class ScopeTests(unittest.TestCase):
    def test_verified_warm_lookup_avoids_rereading_all_markdown(self):
        import contexts
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            kit=root/"Agent Kit"
            write(kit/"Ownership.json",json.dumps(dict(schema=1,root=".",purpose="local",id="Team")))
            write(kit/"Installed.json","{}")
            write(kit/"Documentation/Current.md","# Current")
            folder=root/"Components/Core/AgentContext"
            write(kit/"Components.json",'["Components/Core/AgentContext"]')
            write(folder/"Component.json",'{"schema":1,"name":"Core","owner":"Team"}')
            file=write(folder/"Guide.md","# Current guide")
            contexts.prepare(kit,True)
            scope=contexts.scopes(kit)["core"]
            def search():
                return contexts.lookup(scope,None,{"guide"},lambda rows:list(rows))[0][2]
            self.assertEqual(search(),"Current guide")
            with patch.object(Path,"read_bytes",autospec=True,side_effect=Path.read_bytes) as reader:
                self.assertEqual(search(),"Current guide")
                self.assertFalse(any(c.args[0]==file for c in reader.call_args_list))
            write(file,"# Revised guide and new evidence")
            self.assertIn("Revised",search())

    def test_interactive_confirmation_and_deliberate_switch(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            def setup(*args):
                return subprocess.run([sys.executable,"-B",SOURCE,"setup",root,"--entry",*args],
                                      cwd=root,text=True,capture_output=True,timeout=20)
            self.assertIn("Unconfirmed",setup().stdout)
            self.assertFalse((root/"Agent Kit").exists())
            result=setup("--purpose","research","--project-id","Explore","--apply")
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertNotEqual(setup("--purpose","shared","--project-id","Team","--apply").returncode,0)
            self.assertEqual(json.loads((root/"Agent Kit/Ownership.json").read_bytes())["id"],"Explore")
