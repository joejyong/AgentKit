"""Prepare only generated indexes from the candidate Git or Perforce view."""
from contextlib import contextmanager
import io
import json
import marshal
from pathlib import Path
import re
import subprocess
import tempfile

from contexts import DB, MANIFEST, REGISTRY, build, plan, registry, scopes
from deploy import safe, write
from ownership import FILE, read_owner
from providers import depot, p4


def affected(kit, paths):
    selected = {"project"}
    for key,scope in scopes(kit).items():
        if key=="project":
            continue
        folder=scope.folder.parent
        if folder.name=="Docs":
            folder=folder.parent
        prefix=folder.relative_to(kit.parent).as_posix()+"/"
        if any(name.startswith(prefix) for name in paths):
            if not scope.writable:
                raise ValueError(f"{scope.name} is read-only. Prepare an upstream proposal with Agent Kit Handover.")
            selected.add(key)
    return selected


def verify_tree(kit,paths,*,partial=False):
    pending=plan(kit,affected(kit,paths),links=not partial)
    if pending:
        names=", ".join(p.relative_to(kit.parent).as_posix() for p in pending)
        raise ValueError(f"Missing, stale or incompatible {DB}: {names}. Run context prepare for this delivery.")


def git(root,*args,data=None):
    result=subprocess.run(["git",*args],cwd=root,input=data,capture_output=True,timeout=120)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace")[:350])
    return result.stdout


def staged(root):
    raw=git(root,"diff","--cached","--name-only","--no-renames","-z")
    return [s.decode() for s in raw.split(b"\0") if s]


def git_delivery(kit,args):
    root=kit.parent
    if Path(git(root,"rev-parse","--show-toplevel").decode().strip()).resolve()!=root:
        raise ValueError("Use the repository's canonical root.")
    tree=git(root,"write-tree")
    with tempfile.TemporaryDirectory(prefix="Index review ") as temp:
        dst=Path(temp).resolve()
        git(root,"checkout-index","--all","--prefix="+dst.as_posix()+"/")
        target=safe(dst,"Agent Kit")
        if read_owner(target)!=read_owner(kit):
            raise ValueError("Stage the confirmed ownership record first.")
        paths=staged(root)
        if args.action=="verify":
            verify_tree(target,paths)
            return
        updates=[]
        for output,(scope,docs) in plan(target,affected(target,paths)).items():
            rel=output.relative_to(dst).as_posix()
            print("Regenerate and stage",rel)
            local=safe(root,rel)
            old=output.read_bytes() if output.exists() else None
            if (local.read_bytes() if local.exists() else None)!=old:
                raise ValueError(f"Review the unstaged index first: {rel}")
            updates.append((local,rel,build(scope,docs),old))
        if args.apply and updates:
            if git(root,"write-tree")!=tree:
                raise ValueError("Git index changed during preparation.")
            rows=[]
            for local,rel,data,old in updates:
                if (local.read_bytes() if local.exists() else None)!=old:
                    raise ValueError(f"Output changed during preparation: {rel}")
                sha=git(root,"hash-object","-w","--stdin",data=data).strip()
                rows.append(b"100644 "+sha+b"\t"+rel.encode()+b"\0")
                write(local,data)
            git(root,"update-index","-z","--index-info",data=b"".join(rows))
            args.action="verify"
            git_delivery(kit,args)


def prints(cwd,specs):
    """Read only explicit depot revisions, including binary files. Never execute their code."""
    for start in range(0,len(specs),40):
        chunk=specs[start:start+40]
        data=subprocess.run(["p4","-G","print",*chunk],cwd=cwd,timeout=120,capture_output=True)
        if data.returncode:
            raise ValueError("Cannot read selected depot revisions. Check access and P4CONFIG.")
        stream=io.BytesIO(data.stdout)
        results={}
        current=None
        while stream.tell()<len(data.stdout):
            row=marshal.load(stream)
            if row[b"code"]==b"stat":
                current=row[b"depotFile"].decode("utf8")
                results[current]=bytearray()
            elif row[b"code"] in (b"text",b"binary") and current:
                results[current].extend(row[b"data"])
            else:
                raise ValueError("Incomplete depot export.")
        if len(results)!=len(chunk):
            raise ValueError("Unexpected number of exported files.")
        yield from results.items()


def materialize(root,destination,prefix,changes,number=None):
    """Overlay one open change on head, excluding other clients and pending work."""
    prefix=prefix.rstrip("/")+"/"
    seen=set()

    def export(patterns,accept):
        rows=p4(root,"files","-e",*(prefix+p for p in patterns))
        revisions={}
        for row in rows:
            name=row["depotFile"]
            if not name.startswith(prefix):
                raise ValueError("Unexpected depot mapping.")
            rel=name[len(prefix):]
            if accept(rel):
                revisions[rel]="#"+str(int(row["rev"]))
        local=[]
        for rel,action in changes.items():
            if not accept(rel):
                continue
            revisions.pop(rel,None)
            if "delete" not in action:
                if number is None:
                    local.append(rel)
                else:
                    revisions[rel]="@="+str(int(number))
        def put(rel,raw):
            if rel.casefold() in seen:
                raise ValueError(f"Ambiguous delivery path: {rel}")
            seen.add(rel.casefold())
            path=safe(destination,rel)
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(raw)
        for rel in local:
            put(rel,safe(root,rel).read_bytes())
        for name,raw in prints(root,[prefix+k+v for k,v in revisions.items()]):
            put(name[len(prefix):],raw)

    control=["Agent Kit/"+name for name in (FILE,REGISTRY,"DecisionRoots.json",DB)]
    export(control,lambda path:path in control)
    kit=destination/"Agent Kit"
    read_owner(kit)
    roots=["Agent Kit/Documentation",*registry(kit)]
    extra=safe(kit,"DecisionRoots.json")
    if extra.exists():
        roots+=json.loads(extra.read_text(encoding="utf-8-sig"))
    for folder in roots:
        if not isinstance(folder,str) or re.search(r"[@#%*]|\.\.\.",folder):
            raise ValueError("Unsupported context path.")
        safe(destination,folder).mkdir(parents=True,exist_ok=True)
    def include(rel):
        return any(rel.startswith(f+"/") and
                   (rel.lower().endswith(".md") or rel in (f+"/"+DB,f+"/"+MANIFEST)) for f in roots)
    export([f+"/...md" for f in roots]+[f+"/"+a for f in registry(kit) for a in (DB,MANIFEST)],include)
    return kit


@contextmanager
def pending_view(kit,c,paths):
    with tempfile.TemporaryDirectory(prefix="Depot candidate ") as tmp:
        yield materialize(kit.parent,Path(tmp).resolve(),depot(kit.parent,c),dict(paths))


def verify_pending(kit,c,number,paths,flag):
    with pending_view(kit,c,paths) as view:
        try:
            verify_tree(view,[p for p,_ in paths],partial=True)
        except ValueError as exc:
            flag(str(exc)+f" Use --change {number}.")


def perforce(kit,c,args):
    from audit import pending
    root=kit.parent
    paths,_=pending(root,c,args.change)
    with pending_view(kit,c,paths) as view:
        names=[p for p,_ in paths]
        if args.action=="verify":
            verify_tree(view,names,partial=True)
            return
        updates=[]
        for output,(scope,docs) in plan(view,affected(view,names),links=False).items():
            rel=output.relative_to(view.parent).as_posix()
            local=safe(root,rel)
            print("Regenerate in change",args.change,rel)
            rows=p4(root,"fstat","-T","action,change,headRev,haveRev,headAction",str(local)) if output.exists() else []
            if rows and (str(rows[0].get("change",args.change))!=str(args.change)
                         or rows[0].get("haveRev")!=rows[0].get("headRev")):
                raise ValueError(f"Review pending ownership or revision for {rel}.")
            if rel not in names and (local.read_bytes() if local.exists() else None)!=(
                    output.read_bytes() if output.exists() else None):
                raise ValueError("Unrelated workspace changes at "+rel)
            if not output.exists() and local.exists():
                raise ValueError(f"Preserve untracked index {rel} and review pending ownership.")
            updates.append((local,rel,output.exists(),build(scope,docs)))
        if args.apply and updates:
            for local,rel,exists,data in updates:
                if exists and rel not in names:
                    p4(root,"edit","-c",str(args.change),str(local))
                write(local,data)
                if not exists:
                    p4(root,"add","-c",str(args.change),"-t","binary",str(local))
            args.action="verify"
            perforce(kit,c,args)


def delivery(kit,c,args):
    if args.staged and args.change is not None:
        raise ValueError("Select one delivery candidate.")
    if args.staged:
        git_delivery(kit,args)
    else:
        perforce(kit,c,args)
    print("Candidate index check complete." if args.action=="verify" or args.apply else "Preview only.")
    if getattr(args,"apply",False):
        from audit import check
        return check(kit,c,["--staged"] if args.staged else ["--change",str(args.change)])
