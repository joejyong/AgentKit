"""Delivery checks consume the exact intended snapshot."""
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing

from test_context import SOURCE, write, digest

sys.path[:0]=[str(SOURCE.parent/f) for f in ("Tools","Installer","Validation")]


class Delivery(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(prefix="Knowledge delivery ")
        self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve()
        self.kit=self.root/"Agent Kit"
        self.note=self.kit/"Documentation/Tasks/Case.md"
        self.cli("setup",self.root,"--purpose","shared","--project-id","Tools","--entry","--apply")
        write(self.note,"# Approved procedure\n")

    def cli(self,*args,ok=True):
        script=SOURCE if args[0]=="setup" else self.kit/"Shared/kit.py"
        p=subprocess.run([sys.executable,"-I","-B",script,*args],cwd=self.root,capture_output=True,
                         text=True,timeout=60)
        self.assertEqual(p.returncode==0,ok,p.stdout+p.stderr)
        return p.stdout+p.stderr

    def git(self,*args):
        return subprocess.check_output(["git",*args],cwd=self.root,stderr=subprocess.PIPE)

    def test_prepare_index_only_uses_staged_notes(self):
        self.git("init","-q")
        self.git("add","--all")
        write(self.note,"# Private draft\n")
        self.cli("context","prepare","--staged")
        self.assertFalse((self.kit/"Context.sqlite").exists())
        self.cli("context","prepare","--staged","--apply")
        self.cli("check","--staged")
        self.assertEqual(self.note.read_text(),"# Private draft\n")
        payload=self.git("show",":Agent Kit/Context.sqlite")
        self.assertNotIn(b"Private draft",payload)
        self.assertIn(b"Approved procedure",payload)

    def test_server_view_rejects_missing_stale_tampered_and_dropped_database(self):
        from delivery_context import verify_tree
        self.cli("context","prepare","--apply")
        paths=["Agent Kit/Documentation/Tasks/Case.md"]
        verify_tree(self.kit,paths)
        db=self.kit/"Context.sqlite"
        pristine=db.read_bytes()
        with closing(sqlite3.connect(db)) as con,con:
            con.execute("UPDATE headings SET title='fabricated'")
        with self.assertRaisesRegex(ValueError,"Context.sqlite"):
            verify_tree(self.kit,paths)
        db.write_bytes(pristine)
        write(self.note,"# Different\n")
        with self.assertRaisesRegex(ValueError,"Context.sqlite"):
            verify_tree(self.kit,paths)
        db.unlink()
        with self.assertRaisesRegex(ValueError,"Context.sqlite"):
            verify_tree(self.kit,paths)

    def test_unrelated_legacy_format_is_not_a_submission_reminder(self):
        from delivery_context import verify_tree
        folder=self.root/"Libraries/Example/AgentContext"
        write(folder/"Look.md","# Guide")
        self.cli("context","register","--path","Libraries/Example/AgentContext","--name","Example","--apply")
        self.cli("context","prepare","--apply")
        db=folder/"Context.sqlite"
        with closing(sqlite3.connect(db)) as con,con:
            con.execute("PRAGMA user_version=1")
        verify_tree(self.kit,["Another.cpp"])
        with self.assertRaisesRegex(ValueError,"Context.sqlite"):
            verify_tree(self.kit,["Libraries/Example/Source/Example.cpp"])
        self.assertIn("Guide",self.cli("search","Guide","--component","Example"))

    def test_receiving_component_is_read_only(self):
        from delivery_context import verify_tree
        folder=self.root/"Libraries/External/AgentContext"
        write(folder/"Component.json",json.dumps(dict(schema=1,name="External",owner="Vendor")))
        self.cli("context","register","--path","Libraries/External/AgentContext","--name","External","--apply")
        self.cli("context","prepare","--apply")
        verify_tree(self.kit,["Other.md"])
        with self.assertRaisesRegex(ValueError,"read-only"):
            verify_tree(self.kit,["Libraries/External/Source/Control.cpp"])

    def test_transfer_requires_sanitised_body(self):
        path=self.root/"packet.json"
        msg=self.cli("handover","prepare","--id","Move","--to","Next","--title","Note",
                     "--body","[private](file:///C:/Secret/path)","--output",path,"--apply",ok=False)
        self.assertIn("private",msg)
        self.assertFalse(path.exists())
