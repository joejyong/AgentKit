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
