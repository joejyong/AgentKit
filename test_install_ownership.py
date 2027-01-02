"""Confirm once on a human terminal and keep redirected installers noninteractive."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

from test_context import SOURCE
sys.path[:0]=[str(SOURCE.parent/f) for f in ("Tools","Installer")]
from deploy import deploy
from ownership import read_owner


class InteractiveOwner(unittest.TestCase):
    def test_one_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name).resolve()
            args=[name,"--entry","--confirm"]
            with (patch.object(sys.stdin,"isatty",return_value=True),
                  patch.object(sys.stdout,"isatty",return_value=True),
                  patch("builtins.input",side_effect=["local","Example","yes","yes"]) as prompt):
                deploy(SOURCE.parent,"install",args)
                self.assertEqual(read_owner(root/"Agent Kit")["id"],"Example")
                deploy(SOURCE.parent,"update",args)
                self.assertEqual(prompt.call_count,4)
