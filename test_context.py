"""Public CLI contracts for project identity, portable indexes and reviewed transfers."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).parent.resolve() / "Shared/kit.py"


def write(path, text):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(text, encoding="utf8")
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Context(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="Kit knowledge ")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base/"Team"
        self.root.mkdir()
        self.kit = self.root/"Agent Kit"
        self.setup(self.root, "Team", "shared")

    def cli(self, *args, root=None, source=False, ok=True):
        root = root or self.root
        script = SOURCE if source else root/"Agent Kit/Shared/kit.py"
        r = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", script, *args],
                           capture_output=True, text=True, encoding="utf8", cwd=root, timeout=60)
        self.assertEqual(r.returncode == 0, ok, (r.stdout, r.stderr))
        return r.stdout+r.stderr

    def setup(self, root, ident, purpose):
        self.cli("setup", root, "--entry", "--purpose", purpose, "--project-id", ident,
                 "--apply", root=root, source=True)

    def component(self, name="Core"):
        folder = self.root/"Libraries"/name/"AgentContext"
        write(folder/"Decisions/ADR-ABC-0001-test.md", "# ADR-ABC-0001. First choice\n\nBody.\n")
        self.cli("context", "register", "--path", f"Libraries/{name}/AgentContext",
                 "--name", name, "--apply")
        return folder

    def test_identity_and_ambiguous_routes(self):
        self.assertTrue((self.root/".agents/skills/agent-kit-handover/SKILL.md").is_file())
        self.assertIn("Team", self.cli("context", "owner"))
        self.assertIn("0 file(s)", self.cli("update", self.root, "--entry", source=True))
        self.cli("update", self.root, "--project-id", "New", "--purpose", "local", "--apply",
                 source=True, ok=False)
        second = self.base/"Other"
        second.mkdir()
        self.setup(second, "Other", "research")
        self.assertIn("ambiguous", self.cli("context","owner","--workspace",second,ok=False).lower())
        self.assertIn("Other",self.cli("context","owner","--workspace",second,"--target",second/"Source"))
        self.assertIn("Team",self.cli("context","owner","--workspace",self.root))
        self.cli("context","register","--path","../Other","--name","No","--apply",ok=False)

    def test_independent_silent_readonly_and_stale(self):
        a,b = self.component(),self.component("Effects")
        self.cli("context","prepare")
        self.assertFalse((a/"Context.sqlite").exists())
        self.cli("context","prepare","--apply")
        self.cli("context","verify")
        db=a/"Context.sqlite"
        other=b/"Context.sqlite"
        before=digest(other)
        self.assertTrue((self.kit/"Context.sqlite").is_file())
        self.assertIn("First choice",self.cli("search","ADR-ABC-0001","--component","Core"))
        with closing(sqlite3.connect(db)) as con:
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0],2)
        host=self.base/"Host"
        host.mkdir()
        self.setup(host,"Host","local")
        imported=host/"Copy/AgentContext"
        shutil.copytree(a,imported)
        self.cli("context","register","--path","Copy/AgentContext","--name","Core","--apply",root=host)
        (imported/"Context.sqlite").write_bytes(b"unknown old schema")
        legacy=digest(imported/"Context.sqlite")
        found=self.cli("search","ADR-ABC-0001","--component","Core",root=host)
        self.assertIn("First choice",found)
        self.assertNotIn("upgrade",found.lower())
        self.cli("context","prepare","--apply",root=host)
        self.assertEqual(legacy,digest(imported/"Context.sqlite"))
        write(a/"Decisions/ADR-ABC-0001-test.md","# ADR-ABC-0001. Updated choice\n")
        self.cli("context","verify",ok=False)
        self.assertIn("Updated choice",self.cli("search","ADR-ABC-0001","--component","Core"))
        self.cli("context","prepare","--apply")
        self.cli("context","verify")
        self.assertEqual(before,digest(other))
        db.write_bytes(b"invalid")
        self.cli("context","verify",ok=False)
        self.cli("context","prepare","--apply")
        self.cli("context","verify")

    def test_handover_identity_review_and_immutable_receipt(self):
        second=self.base/"Destination"
        second.mkdir()
        self.setup(second,"Dest","shared")
        packet=self.base/"transfer.json"
        args=["handover","prepare","--to","Dest","--id","Fix01","--title","Fix loading",
              "--body","Reproduce a missed load. Replay case 1.","--output",packet]
        self.cli(*args)
        self.assertFalse(packet.exists())
        self.cli(*args,"--apply")
        review=["handover","receive",packet]
        self.cli(*review,ok=False)
        self.assertIn("Fix loading",self.cli(*review,root=second))
        self.cli(*review,"--apply",root=second,ok=False)
        self.cli(*review,"--expect",digest(packet),"--apply",root=second)
        self.cli(*review,"--expect",digest(packet),"--apply",root=second,ok=False)
        self.cli("handover","resolve","Fix01","--status","accepted","--reason","Adopted in Example",
                 "--apply",root=second)
        self.assertIn("accepted",self.cli("handover","list",root=second))
        self.cli(*args[:-2],"--output",self.base/"bad.json","--body","file:///C:/private.txt",ok=False)

    def test_shared_delivery_rejects_stale_staged_database(self):
        def git(*args):
            subprocess.run(["git",*args],cwd=self.root,check=True,capture_output=True)
        git("init","-q")
        self.cli("context","prepare","--apply")
        git("add","--all")
        self.cli("check","--staged")
        write(self.kit/"Documentation/Tasks/Note.md","# New task\n")
        git("add","--all")
        self.assertIn("Context.sqlite",self.cli("check","--staged",ok=False))
        self.cli("context","prepare","--apply")
        self.cli("check","--staged",ok=False)
        git("add","Agent Kit/Context.sqlite")
        self.cli("check","--staged")
        self.cli("context","verify")

    def test_private_references_stay_local(self):
        path=self.kit/"Documentation/Tasks/Ref.md"
        write(path,"[private](file:///C:/old/archive.md)")
        self.cli("check",ok=False)
        host=self.base/"Local"
        host.mkdir()
        self.setup(host,"Local","coordination")
        write(host/path.relative_to(self.root),path.read_text())
        self.assertIn("WARN",self.cli("check",root=host))
        self.cli("check","--submit","--files",path.relative_to(self.root),root=host,ok=False)
