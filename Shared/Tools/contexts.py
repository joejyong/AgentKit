"""Independent portable decision indexes for confirmed projects and components."""
import argparse
from contextlib import closing
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

from deploy import apply_files, blob, safe, write
from notes import ID, decision_roots, inventory, linked, read
from policy import support
from ownership import identifier, read_owner, select

DB = "Context.sqlite"
REGISTRY = "Components.json"
MANIFEST = "Component.json"
VERSION = 2


def load_file(path):
    if linked(path) or not path.is_file() or path.stat().st_size > 1024**2:
        raise ValueError(f"Missing or unsafe context manifest: {path}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def fingerprint(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def registry(kit):
    path = safe(kit, REGISTRY)
    rows = load_file(path) if path.exists() else []
    if (not isinstance(rows, list) or not all(isinstance(r,str) for r in rows)
            or len(set(rows))!=len(rows)):
        raise ValueError("Components.json must list relative AgentContext folders.")
    return rows


def registered(kit):
    paths = registry(kit)
    if support and hasattr(support,"context_folders"):
        paths = sorted(set(paths).union(support.context_folders(kit.parent)))
    return paths


def folder_for(root, rel):
    path = safe(root, rel)
    if (not path.is_dir() or path.name != "AgentContext" or path.parent == root
            or path.is_relative_to(root/"Agent Kit") or any(p.startswith(".") for p in Path(rel).parts)):
        raise ValueError(f"Expected an existing component AgentContext folder: {rel}")
    return path


def manifest(folder):
    data = load_file(safe(folder, MANIFEST))
    if not isinstance(data,dict) or set(data)-{"related"} != {"schema","name","owner"} or data["schema"] != 1:
        raise ValueError(f"Invalid component manifest: {folder}")
    peers=data.get("related",[])
    if not isinstance(peers,list):
        raise ValueError("Use stable names in related.")
    for peer in peers:
        identifier(peer)
    identifier(data["name"])
    identifier(data["owner"])
    if data["name"].casefold() == "project":
        raise ValueError("Reserved component name: project")
    return data


@dataclass(frozen=True)
class Scope:
    folder: Path
    name: str
    owner: str
    writable: bool
    roots: tuple = ()

    @property
    def base(self):
        return self.folder/"Documentation" if self.name == "project" else self.folder

    @property
    def output(self):
        return safe(self.folder, DB)

    def documents(self):
        records = {}
        ids = {}
        for directory in (self.base, *self.roots):
            if linked(directory) or not directory.is_dir():
                raise ValueError(f"Missing or linked documentation root: {directory}")
            for filename, _ in inventory(directory):
                path = Path(filename)
                key = path.relative_to(directory).as_posix()
                if directory != self.base:
                    key = directory.relative_to(self.folder.parent).as_posix()+"/"+key
                raw = path.read_bytes()
                if raw.startswith(b"---") or raw.startswith(b"\xef\xbb\xbf---"):
                    if read(path) is None:
                        continue
                if key in records:
                    raise ValueError("Duplicate context path: "+key)
                if match := ID.match(path.stem):
                    decision = match[0].lower()
                    if decision in ids:
                        raise ValueError(f"Duplicate decision ID in {self.name}: {decision}")
                    ids[decision] = path
                records[key] = (path, fingerprint(raw))
        return dict(sorted(records.items()))


def scopes(kit):
    owner = read_owner(kit)["id"]
    result = {"project": Scope(kit,"project",owner,True,tuple(decision_roots(kit, kit.parent)))}
    roots = []
    for rel in registered(kit):
        folder = folder_for(kit.parent,rel)
        data = manifest(folder)
        name = data["name"].casefold()
        if name in result or any(folder.is_relative_to(p) or p.is_relative_to(folder)
                                 for p in [*roots, *result["project"].roots]):
            raise ValueError(f"Ambiguous component or overlapping decision roots: {rel}")
        roots.append(folder)
        result[name] = Scope(folder,data["name"],data["owner"],data["owner"]==owner)
    return result


def register(kit, args):
    root = kit.parent
    folder = folder_for(root,args.path)
    name = identifier(args.name)
    owner = read_owner(kit)["id"]
    if name.casefold() == "project":
        raise ValueError("Reserved component name.")
    path = safe(folder, MANIFEST)
    changes = {}
    if path.exists():
        data = manifest(folder)
        if data["name"] != name:
            raise ValueError("The installed component has a different identity.")
    else:
        if not args.apply:
            print("Will declare this project as the maintainer. Use an existing manifest for an import.")
        data = dict(schema=1,name=name,owner=owner)
        changes[path] = (None,blob(data))
    current = scopes(kit)
    for key, scope in current.items():
        if scope.name == "project":
            continue
        if scope.folder == folder and name.casefold()==key:
            print("Already registered",name)
            return
        if name.casefold()==key or folder.is_relative_to(scope.folder) or scope.folder.is_relative_to(folder):
            raise ValueError("Component name or folder already registered.")
    if any(folder.is_relative_to(p) or p.is_relative_to(folder) for p in current["project"].roots):
        raise ValueError("Use one decision owner for this directory.")
    file = safe(kit, REGISTRY)
    changes[file] = (file.read_bytes() if file.exists() else None,blob(sorted([*registry(kit),args.path])))
    print(name, "maintained by", data["owner"], "at", args.path)
    if args.apply:
        apply_files(root,changes)


def engine():
    folder = Path(__file__).resolve().parents[1]/"Modules/Search"
    if not (folder/"search_index.py").is_file():
        raise ValueError("Enable the search module for portable indexes.")
    sys.path.insert(0,str(folder))
    import search_index
    return search_index


def populate(db,scope,docs):
    index = engine()
    index.create(db)
    indexed = has_terms(db)
    db.execute("CREATE TABLE component (name TEXT, owner TEXT)")
    db.execute("INSERT INTO component VALUES (?,?)",(scope.name,scope.owner))
    for rel,(path,checksum) in docs.items():
        index.add(db,path,rel,checksum,False,indexed)
    db.execute("PRAGMA user_version=2")


def has_terms(db):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='terms'").fetchone())


def readonly(path):
    if linked(path) or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError(f"Expected a regular SQLite file at {path}")
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1", uri=True)
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA query_only=ON")
    return db


def matches(db,scope,docs):
    if db.execute("PRAGMA user_version").fetchone()[0] != VERSION:
        return False
    if db.execute("SELECT name,owner FROM component").fetchall() != [(scope.name,scope.owner)]:
        return False
    return db.execute("SELECT path,stamp FROM files ORDER BY path").fetchall() == [
        (rel,item[1]) for rel,item in docs.items()]


def check_rows(db, scope, docs):
    """Validate the searchable data, not only the producer's input hash claims."""
    if not matches(db,scope,docs) or db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
        return False
    with closing(sqlite3.connect(":memory:")) as expected:
        populate(expected,scope,docs)
        for table in ("files","headings","terms"):
            if table=="terms" and not has_terms(db):
                continue
            sql=f"SELECT * FROM {table} ORDER BY rowid"
            if db.execute(sql).fetchall()!=expected.execute(sql).fetchall():
                return False
    return True


def valid(scope,docs):
    if not scope.output.exists():
        return False
    try:
        with closing(readonly(scope.output)) as db:
            return check_rows(db,scope,docs)
    except sqlite3.Error:
        return False


def build(scope,docs):
    with tempfile.TemporaryDirectory(prefix="Kit-index-") as temp:
        path = Path(temp)/DB
        with closing(sqlite3.connect(path)) as db,db:
            populate(db,scope,docs)
        with closing(readonly(path)) as db:
            if not check_rows(db,scope,docs) or scope.documents()!=docs:
                raise ValueError(f"Inputs changed during indexing: {scope.name}")
        return path.read_bytes()


def checked_read(db,scope,docs):
    # Cache successful deep validation locally, keyed by both file bytes and document identity.
    # Never create a cache within an imported component.
    if not matches(db,scope,docs):
        return False
    kit = next((p/"Agent Kit" for p in scope.folder.parents if (p/"Agent Kit/Ownership.json").is_file()),None)
    if kit is None or not (kit/"Installed.json").is_file():
        return check_rows(db,scope,docs)
    key=hashlib.sha256(scope.output.read_bytes()).hexdigest()
    marker=safe(kit,".cache/verified-"+scope.name+".txt")
    if marker.is_file() and marker.read_bytes()==key.encode():
        return True
    if not check_rows(db,scope,docs):
        return False
    try:
        marker.parent.mkdir(exist_ok=True)
        ignore=safe(marker.parent,".gitignore")
        if not ignore.exists():
            with ignore.open("x") as stream:
                stream.write("*\n")
        write(marker,key.encode())
    except OSError:
        pass
    return True


def stamps(scope):
    # Fast local change detection only. Submission always revalidates contents and rows.
    def stat_key(info):
        return [info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns]
    files={}
    for directory in (scope.base,*scope.roots):
        for name,info in inventory(directory):
            files[str(Path(name).relative_to(directory))+"@"+str(directory)] = stat_key(info)
    return {"files":files,"database":stat_key(scope.output.stat()),"schema":VERSION}


def warm(scope,db):
    kit = next((p/"Agent Kit" for p in scope.folder.parents if (p/"Agent Kit/Installed.json").is_file()),None)
    if kit is None:
        return check_rows(db,scope,scope.documents())
    marker=safe(kit,".cache/context-"+scope.name+".json")
    snapshot=stamps(scope)
    if marker.is_file() and marker.stat().st_size<16*1024**2:
        try:
            if json.loads(marker.read_bytes())==snapshot:
                return True
        except (ValueError,OSError):
            pass
    if not checked_read(db,scope,scope.documents()) or stamps(scope)!=snapshot:
        return False
    try:
        write(marker,blob(snapshot))
    except OSError:
        pass
    return True


def lookup(scope, exact, words, score):
    """Open one component only. Never write to a consumer's imported documentation."""
    index = engine()
    if scope.output.exists():
        try:
            with closing(readonly(scope.output)) as db:
                if warm(scope,db):
                    return score(index.candidates(db,has_terms(db),exact,words))
        except (sqlite3.Error, OSError, ValueError):
            pass
    # Unsealed old indexes have timestamp-only stamps. Reconstruct from the shipped
    # records instead of trusting timestamps across machines or asking for an upgrade.
    with closing(sqlite3.connect(":memory:")) as db:
        populate(db,scope,scope.documents())
        return score(index.candidates(db,has_terms(db),exact,words))


def validate_links(scope,docs):
    from urllib.parse import unquote
    for path,_ in docs.values():
        text = path.read_text(encoding="utf-8-sig")
        text = re.sub(r"(?ms)^[ \t]*(```|~~~)[^\n]*\n.*?^[ \t]*\1[ \t]*$", "", text)
        for link in re.findall(r"\[[^\]\n]*\]\(([^)\n]+)\)",text):
            value=unquote(link).partition("#")[0]
            if not value or re.match(r"^https?://",value,re.I):
                continue
            if re.match(r"^(?:[a-zA-Z][\w+.-]*:|[/\\])",value):
                raise ValueError(f"Nonportable component link in {path}: {link}")
            dest=(path.parent/value).resolve()
            top=scope.folder.parent
            if top.name=="Docs":
                top=top.parent
            if not dest.is_relative_to(top) and (scope.folder/MANIFEST).is_file():
                # Explicitly named sibling guides are optional reading. Never require a peer database.
                for peer in manifest(scope.folder).get("related",[]):
                    if dest.suffix.lower()==".md" and any(dest.is_relative_to(top.parent/peer/loc)
                                                          for loc in ("AgentContext","Docs/AgentContext")):
                        break
                else:
                    raise ValueError(f"External component input in {path}: {link}")
                continue
            if not dest.is_relative_to(top) or not dest.exists():
                raise ValueError(f"Missing or external component input in {path}: {link}")


def plan(kit, selected=None, *, links=True):
    changes = {}
    for key,scope in scopes(kit).items():
        if not scope.writable or (selected is not None and key not in selected):
            continue
        docs=scope.documents()
        if links and key!="project":
            validate_links(scope,docs)
        if not valid(scope,docs):
            changes[scope.output]=(scope,docs)
    return changes


def prepare(kit,apply=False,selected=None):
    pending=plan(kit,selected)
    for path,(scope,docs) in pending.items():
        print("Refresh",path.relative_to(kit.parent),len(docs),"records")
        if apply:
            if path.exists() and path.stat().st_nlink!=1:
                raise ValueError(f"Unsafe index: {path}")
            write(path,build(scope,docs))
    if apply and plan(kit,selected):
        raise ValueError("Sources changed during refresh. Review and run again.")
    print("Prepared" if apply else "Preview",len(pending),"index(es)")


def run(kit,c,args):
    p=argparse.ArgumentParser(prog="kit.py context",description=__doc__)
    actions=p.add_subparsers(dest="action",required=True)
    for verb in ("owner","register","list","prepare","verify"):
        sub=actions.add_parser(verb,allow_abbrev=False)
        if verb=="owner":
            sub.add_argument("--workspace",type=Path,action="append",default=[])
            sub.add_argument("--target",type=Path)
        if verb=="register":
            sub.add_argument("--name",required=True)
            sub.add_argument("--path",required=True)
        if verb in ("register","prepare"):
            sub.add_argument("--apply",action="store_true")
        if verb in ("prepare","verify"):
            sub.add_argument("--change",type=int,help="Inspect an exact pending changelist")
            sub.add_argument("--staged",action="store_true",help="Use only the Git index")
    a=p.parse_args(args)
    if a.action=="owner":
        print(json.dumps(select(kit,a.workspace,a.target),indent=2))
    elif a.action=="register":
        register(kit,a)
    elif a.action=="list":
        for scope in scopes(kit).values():
            print(scope.name, scope.owner, "maintained" if scope.writable else "read-only",scope.folder)
    elif a.change is not None or a.staged:
        from delivery_context import delivery
        return delivery(kit,c,a)
    elif a.action=="prepare":
        prepare(kit,a.apply)
    else:
        for output in plan(kit):
            print("Missing or stale",output)
            return 1
        print("All owned indexes verified.")
