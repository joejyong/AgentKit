"""Optional Codex discovery entries for an installed Kit. The workflows stay in Shared."""
import argparse
import json

from deploy import digest, safe
from policy import load, mode


NAMES = ("unreal-dev", "unreal-qa")


def pointers(shared, managed=None):
    """Map two verified workflows to four exact project-local discovery files."""
    files = {}
    for name in NAMES:
        source = f"Skills/{name}"
        for rel in ("agents/openai.yaml", "SKILL.md"):
            raw = safe(shared, f"{source}/{rel}").read_bytes()
            if managed is not None and digest(raw) != managed.get(f"{source}/{rel}"):
                raise ValueError(f"Modified or unmanaged Kit skill: {name}/{rel}. Run check first.")
            if rel == "SKILL.md":
                header, sep, _ = raw.decode("utf-8-sig").replace("\r\n", "\n").partition("\n---\n")
                if not sep or not header.startswith(f"---\nname: {name}\n"):
                    raise ValueError("Unexpected skill metadata: " + name)
                raw = (
                    f"{header}\n---\n\n"
                    f"Read and follow the [project's {name} workflow]"
                    f"(../../../Agent%20Kit/Shared/{source}/SKILL.md) before acting. "
                    "Resolve the link from this file. If missing, report the missing project Kit. "
                    "Do not use another project's rules.\n"
                ).encode()
            files[f".agents/skills/{name}/{rel}"] = raw
    return files


def discovery(root, src, previous, *, enabled, requested):
    """Only migrate complete, byte-matched Kit selectors. User skills remain project-owned."""
    old = {}
    managed = previous.get("files", {})
    if all(f"Skills/{name}/SKILL.md" in managed for name in NAMES):
        old = pointers(safe(root, "Agent Kit/Shared"), managed)
    if not old and not requested:
        return {}
    complete = bool(old)
    for rel, data in old.items():
        path = safe(root, rel)
        if (not path.is_file() or path.stat().st_nlink != 1 or digest(path.read_bytes()) != digest(data)):
            complete = False
            break
    if not complete and not requested:
        return {}
    new = pointers(src) if enabled else {}
    changes = {}
    for rel in sorted(new.keys() | old.keys()):
        dst = safe(root, rel)
        want = new.get(rel)
        if dst.exists():
            if not dst.is_file() or dst.stat().st_nlink != 1:
                raise ValueError(f"Preserve existing skill: {dst}")
            actual = digest(dst.read_bytes())
            if want is not None and actual == digest(want):
                continue
            if not complete or actual != digest(old[rel]):
                raise ValueError(f"Existing skill differs: {dst}. Preserve it and resolve the conflict.")
            changes[rel] = (want, actual)
        elif want is not None:
            changes[rel] = (want, None)
    return changes


def entries(kit):
    root = kit.parent
    if mode(kit) == "source" or kit.name != "Agent Kit":
        raise ValueError("Run skills from an installed consumer Kit.")
    if load(kit / "Project.json")["rules"]["unreal"] == "off":
        print("Unreal is off. No project selectors selected.")
        return {}
    managed = json.loads((kit / "Installed.json").read_text(encoding="utf-8-sig")).get("files")
    changes = {}
    for rel, raw in pointers(kit / "Shared", managed).items():
        dst = safe(root, rel)
        if dst.exists():
            if not dst.is_file() or dst.stat().st_nlink != 1 or digest(dst.read_bytes()) != digest(raw):
                raise ValueError(f"Existing skill differs: {dst}. Preserve it and resolve the conflict.")
        else:
            changes[rel] = raw
    return changes


def run(kit, args):
    parser = argparse.ArgumentParser(description="Preview project-local Unreal skill entries.")
    parser.add_argument("--apply", action="store_true", help="Create only the previewed missing files")
    opt = parser.parse_args(args)
    changes = entries(kit)
    for rel in changes:
        print("ADD", rel)
    if not opt.apply:
        print(f"Preview only. {len(changes)} file(s). Review before using --apply.")
        return
    root = kit.parent
    created = []
    try:
        for rel, data in changes.items():
            dst = safe(root, rel)
            dst.parent.mkdir(parents=True, exist_ok=True)
            with safe(root, rel).open("xb") as f:
                created.append((rel, data))
                f.write(data)
    except Exception:
        for rel, data in reversed(created):
            dst = safe(root, rel)
            if dst.is_file() and dst.read_bytes() == data:
                dst.unlink()
        raise
    print(f"Added {len(created)} file(s).")
