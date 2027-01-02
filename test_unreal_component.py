"""Check discovery from metadata only. No editor project or game build."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_context import SOURCE, write


class ComponentDiscovery(unittest.TestCase):
    def test_standalone_plugin_discovery(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            plug=root/"Plugins/Example"
            write(plug/"Example.uplugin",'{"FileVersion":3}')
            folder=plug/"Docs/AgentContext"
            write(folder/"Component.json",'{"schema":1,"name":"Example","owner":"Library"}')
            write(folder/"Decisions/ADR-EX-0010-why.md","# ADR-EX-0010. Why reuse this?")
            tool=root/"Agent Kit/Shared/kit.py"
            subprocess.run([sys.executable,"-B",SOURCE,"setup",root,"--entry","--purpose","local",
                            "--project-id","Host","--unreal","on","--apply"],check=True,capture_output=True)
            result=subprocess.run([sys.executable,"-B",tool,"search","--component","Example","ADR-EX-0010"],
                                   cwd=root,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn("Why reuse",result.stdout)
            self.assertFalse((folder/"Context.sqlite").exists())

    def test_distribution_selects_verified_index_and_records(self):
        sys.path.insert(0,str(SOURCE.parent/"Modules/Unreal"))
        sys.path.insert(0,str(SOURCE.parent/"Tools"))
        sys.path.insert(0,str(SOURCE.parent/"Installer"))
        import bootstrap
        from contexts import Scope, build
        with tempfile.TemporaryDirectory() as temp:
            plug=Path(temp).resolve()/"Example"
            write(plug/"Example.uplugin",'{"FileVersion":3}')
            folder=plug/"AgentContext"
            write(folder/"Component.json",'{"schema":1,"name":"Example","owner":"Library"}')
            path=write(folder/"Decisions/ADR-EX-0010-why.md","# ADR-EX-0010. Why reuse this?")
            scope=Scope(folder,"Example","Library",True)
            (folder/"Context.sqlite").write_bytes(build(scope,scope.documents()))
            _,payload,_=bootstrap.selected_files(plug,None)
            for key in ("Component.json","Context.sqlite","Decisions/ADR-EX-0010-why.md"):
                self.assertIn("AgentContext/"+key,payload)
            path.write_text("# Revised knowledge")
            with self.assertRaisesRegex(ValueError,"stale"):
                bootstrap.selected_files(plug,None)
