"""Validate project inputs in place or against a separate delivery tree."""

import json
import subprocess
import tempfile
from pathlib import Path

from deploy import safe
from policy import load, root_for
from providers import p4, query


def required_files(kit):
    manifest = safe(kit, "RequiredFiles.json")
    if not manifest.exists():
        return []
    files = json.loads(manifest.read_text(encoding="utf-8-sig"))
    if not isinstance(files, list) or not all(isinstance(item, str) for item in files):
        raise ValueError("RequiredFiles.json must list project-relative file paths.")
    return files


def check_inputs(kit, root, flag):
    for name in required_files(kit):
        if not safe(root, name).is_file():
            flag("Missing required project file: " + name)


def check_pending(kit, root, paths, edges, flag):
    actions = dict(paths)
    needed = set(required_files(kit))
    for name in ("RequiredFiles.json", "DecisionRoots.json"):
        if (kit / name).is_file():
            needed.add((kit / name).relative_to(root).as_posix())
    for page, targets in edges.items():
        action = actions.get(page.relative_to(root).as_posix())
        if not action or "delete" in action:
            continue
        for target, _ in targets:
            if target.is_relative_to(root) and target.is_file():
                needed.add(target.relative_to(root).as_posix())
    for name in sorted(needed):
        if name in actions and "delete" not in actions[name]:
            continue
        file = safe(root, name)
        if not file.is_file():
            continue
        try:
            rows = p4(root, "fstat", "-T", "depotFile,headAction,action", str(file))
        except ValueError as exc:
            flag(f"Cannot verify required Perforce input {name}: {exc}")
            continue
        if (len(rows) != 1 or not rows[0].get("depotFile") or rows[0].get("action")
                or "delete" in rows[0].get("headAction", "")):
            flag(f"Required file missing from depot or pending elsewhere: {name}")


def check_copy(kit, destination, check, *, changed=None):
    root = root_for(kit)
    copy = destination.resolve(strict=True)
    if not copy.is_dir() or copy.is_relative_to(root) or root.is_relative_to(copy):
        raise ValueError("Choose a separate project copy outside the working project.")
    target = safe(copy, "Agent Kit")
    for name in ("RequiredFiles.json", "DecisionRoots.json"):
        if (kit / name).is_file() and not safe(target, name).is_file():
            print("ERROR Missing from copy: Agent Kit/" + name)
            return 1
    for name in ("Installed.json", "Project.json", "Shared/kit.py"):
        if not safe(target, name).is_file():
            print("ERROR Missing from copy: Agent Kit/" + name)
            return 1
    if root_for(target) != copy:
        raise ValueError("Expected an installed project in the delivery copy.")
    print("Checking the delivery copy with the current Kit validator.")
    for name in ("Ownership.json", "Components.json"):
        if (kit/name).is_file() and not safe(target,name).is_file():
            print("ERROR Missing from copy: Agent Kit/"+name)
            return 1
    return check(target, load(target / "Project.json"), [], delivery=True, changed=changed)


def check_staged(kit, check):
    root = root_for(kit)
    if Path(query(root, ["git", "rev-parse", "--show-toplevel"]).strip()).resolve() != root:
        raise ValueError("For a project inside a larger repository, use --copy on its exported folder.")
    with tempfile.TemporaryDirectory(prefix="Kit-staged-") as folder:
        destination = Path(folder).resolve()
        # Export the index alone. Never stage untracked files or execute the exported Kit.
        subprocess.run(["git", "checkout-index", "--all", "--prefix=" + destination.as_posix() + "/"],
                       cwd=root, check=True)
        from delivery_context import staged
        return check_copy(kit, destination, check, changed=staged(root))
