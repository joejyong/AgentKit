"""Portable project identity. Absolute locations are resolved for this invocation only."""
import json
from pathlib import Path
import re

from notes import linked as existing_link


def linked(path):
    return path.is_symlink() or (path.exists() and existing_link(path))

PURPOSES = ("shared", "local", "research", "coordination")
FILE = "Ownership.json"


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", value) or value.endswith("."):
        raise ValueError("Choose a stable name starting with a letter, without paths or spaces.")
    return value


def read_owner(kit, required=True):
    f = kit / FILE
    if linked(kit) or linked(f):
        raise ValueError("Refusing a linked project identity.")
    if not required and not f.exists():
        return None
    if not f.is_file():
        raise ValueError("Confirm the canonical root with setup --purpose and --project-id first.")
    data = json.loads(f.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema") != 1 or data.get("root") != "." or data.get("purpose") not in PURPOSES:
        raise ValueError("Invalid project ownership. Review Ownership.json.")
    identifier(data.get("id"))
    return data


def plan(src, kit, root, args, controls, propose):
    from deploy import safe, blob
    path = safe(kit, FILE)
    old = read_owner(kit, False)
    controls[path] = path.read_bytes() if old else None
    requested = args.purpose or args.project_id
    if old and requested and (old["id"], old["purpose"]) != (args.project_id, args.purpose):
        raise ValueError("Ownership differs. Review a deliberate project migration separately.")
    if not old and not requested and args.confirm:
        import sys
        if sys.stdin.isatty() and sys.stdout.isatty():
            print(f"Confirm this project root: {root}")
            print("shared = team, local = permanent, research = temporary, coordination = across projects")
            args.purpose = input("Project purpose (blank cancels): ").strip()
            if not args.purpose:
                raise SystemExit(3)
            args.project_id = input("Stable project ID: ").strip()
            requested = True
    if not old and not requested:
        print("Unconfirmed project root:", root, "| choose --purpose and --project-id before shared delivery.")
        return
    if not old:
        if args.purpose not in PURPOSES:
            raise ValueError("Select --purpose from " + ", ".join(PURPOSES))
        old = dict(schema=1, id=identifier(args.project_id), purpose=args.purpose, root=".")
        propose(path, blob(old))
    print(f"Canonical project: {old['id']} | {old['purpose']} | {root}")
    selector = safe(root, ".agents/skills/agent-kit-handover/SKILL.md")
    skill = "Skills/agent-kit-handover/SKILL.md"
    head, sep, _ = (src/skill).read_text(encoding="utf8").partition("\n---\n")
    if not sep:
        raise ValueError("Missing handover skill metadata.")
    content = head + sep + "\nFollow [Agent Kit Handover](../../../Agent%20Kit/Shared/" + skill + ") in this project.\n"
    propose(selector, content.encode())


def select(kit, workspaces, target):
    roots = {kit.parent.resolve()}
    for folder in workspaces:
        folder = folder.resolve(strict=True)
        for candidate in (folder, *folder.parents):
            if (candidate/"Agent Kit"/"Installed.json").exists():
                roots.add(candidate)
                break
    if target is not None:
        dest = target.resolve()
        roots = {r for r in roots if dest.is_relative_to(r)}
        if roots:
            roots = {max(roots, key=lambda r: len(r.parts))}
    if len(roots) != 1:
        raise ValueError("Ownership is ambiguous or outside the selected roots. Confirm the destination with --target.")
    root = roots.pop()
    return {**read_owner(root/"Agent Kit"), "location": str(root)}
