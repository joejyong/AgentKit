"""Generated UE cook order logs are outputs, unlike custom project order lists."""
import argparse
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_unreal_publish import MODULE, write

sys.path.insert(0, str(MODULE))
import package_inputs as inputs


class CookInputs(unittest.TestCase):
    def test_separate_generated_order_files_from_reviewed_lists(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(inputs, "toolchain", return_value={}):
            root = Path(folder).resolve()
            project = write(root/"Sample.uproject", dict(FileVersion=3, EngineAssociation="5.9"))
            for suffix, kind in (("", "Game"), ("Editor", "Editor")):
                write(root/f"Source/Sample{suffix}.Target.cs", f"Type = TargetType.{kind};".encode())
            write(root/"Content/Start.umap", b"map")
            engine = root/"Mock/Engine"
            for rel in inputs.TOOLS.values():
                write(engine/rel, b"stub")
            write(engine/"Build/Build.version", dict(MajorVersion=5, MinorVersion=9))
            args = argparse.Namespace(map=["/Game/Start"], revision=None, dependency=[], cooked=[],
                                      loose=[], configuration="Development")
            orders = root/"Build/Windows/FileOpenOrder"
            custom = write(orders/"GameOpenOrder.log", b"project")
            before = inputs.collect(project, engine, args, "none")
            for name in ("CookerOpenOrder.log", "EditorOpenOrder.log"):
                write(orders/name, b"generated")
            self.assertEqual(inputs.collect(project, engine, args, "none"), before)
            self.assertEqual(len(inputs.generated_orders(root)), 2)
            custom.write_bytes(b"changed")
            self.assertNotEqual(inputs.collect(project, engine, args, "none"), before)
