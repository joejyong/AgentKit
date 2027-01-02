"""Use a fake depot graph to exercise trigger, direct reads and isolation."""
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch

from test_context import SOURCE, write
sys.path[:0]=[str(SOURCE.parent/f) for f in ("Tools","Installer","Validation")]


class SubmitContext(unittest.TestCase):
    def test_exact_candidate_is_not_the_current_workspace(self):
        from contexts import prepare
        from context_trigger import validate
        import delivery_context as delivery
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            prefix="//Depot/Team/"
            kit=root/"Agent Kit"
            write(kit/"Ownership.json",json.dumps(dict(schema=1,root=".",purpose="shared",id="Team")))
            note=write(kit/"Documentation/Tasks/Build.md","# Current")
            prepare(kit,True)
            initial={prefix+p.relative_to(root).as_posix():p.read_bytes() for p in kit.rglob("*") if p.is_file()}
            note.write_text("# Incoming")
            prepare(kit,True)
            doc=prefix+"Agent Kit/Documentation/Tasks/Build.md"
            db=prefix+"Agent Kit/Context.sqlite"
            delta={doc:note.read_bytes(),db:(kit/"Context.sqlite").read_bytes()}
            note.write_text("# Other pending work")
            def listing(cwd,cmd,*args):
                if args[-1].endswith("@=123"):
                    return [dict(depotFile=k,action="edit",rev="2") for k in delta]
                return [dict(depotFile=k,action="add",rev="1") for k in initial]
            def versions(root,specs):
                for spec in specs:
                    if spec.endswith("@=123"):
                        yield spec[:-5],delta[spec[:-5]]
                    else:
                        yield spec[:-2],initial[spec[:-2]]
            with patch.object(delivery,"p4",side_effect=listing),patch.object(delivery,"prints",side_effect=versions):
                validate(root,prefix.rstrip("/"),123)
                delta.pop(db)
                with self.assertRaisesRegex(ValueError,"Context.sqlite"):
                    validate(root,prefix.rstrip("/"),123)
                with self.assertRaisesRegex(ValueError,"Context.sqlite"):
                    with patch.object(delivery,"depot",return_value=prefix.rstrip("/")), delivery.pending_view(kit,dict(depot=prefix.rstrip("/")),[("Agent Kit/Documentation/Tasks/Build.md","edit")]) as view:
                        delivery.verify_tree(view,[])
    def test_component_direct_reader_rejects_false_content(self):
        from contexts import Scope,prepare,lookup
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            kit=root/"Agent Kit"
            write(kit/"Ownership.json",json.dumps(dict(schema=1,root=".",purpose="shared",id="Team")))
            write(kit/"Documentation/Tasks/Task.md","# Real decision")
            prepare(kit,True)
            with closing(sqlite3.connect(kit/"Context.sqlite")) as db,db:
                db.execute("UPDATE headings SET title='tampered'")
            scope=Scope(kit,"project","Team",False)
            self.assertEqual(lookup(scope,None,{"real"},lambda rows:list(rows))[0][2],"Real decision")
