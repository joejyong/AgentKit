"""Distinguish source snippets from real portable component links."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from test_context import SOURCE, write
sys.path[:0]=[str(SOURCE.parent/f) for f in ("Tools","Installer","Validation")]


class PortableLinks(unittest.TestCase):
    def test_examples_peer_notes_and_nonportable_paths(self):
        from contexts import Scope,validate_links
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            context=root/"Packages/First/AgentContext"
            scope=Scope(context,"First","Team",True)
            doc=write(context/"Guide.md","# Example\n```cpp\n[this](int x) {};\n```\n")
            validate_links(scope,scope.documents())
            write(context/"Component.json",json.dumps(dict(name="First",owner="Team",schema=1,related=["Second"])))
            write(doc,"[also see](../../Second/AgentContext/Guide.md)")
            validate_links(scope,scope.documents())
            for bad in ("../../Third/AgentContext/Guide.md","../../Second/Source/Example.cpp","unknown.md",
                        "file:///private/work.md","../../Second/AgentContext/../Secret.md"):
                write(doc,"[required]("+bad+")")
                with self.assertRaises(ValueError):
                    validate_links(scope,scope.documents())
